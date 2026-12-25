"""FastAPI server, with bounded in-memory document sessions."""
import os
import threading
from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .retrieval import Index, LSAEncoder, MiniLMEncoder, pdf_passages

MAX_BYTES = 10 * 1024 * 1024
MAX_DOCUMENTS = 8
root = Path(__file__).resolve().parent
app = FastAPI(title='PaperLens | PDF Semantic Q&A', version='1.0.0')
app.mount('/static', StaticFiles(directory=root / 'static'), name='static')
store = OrderedDict()
lock = threading.Lock()


class Query(BaseModel):
    document_id: str
    question: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=10)


@app.get('/')
def home():
    return FileResponse(root / 'static' / 'index.html')


@app.get('/health')
def health():
    return {'status': 'ok', 'backend': os.getenv('EMBEDDING_BACKEND', 'lsa')}


@app.post('/api/document')
def upload(file: UploadFile = File(...)):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, 'PDF exceeds the 10 MB upload limit.')
    if not data.startswith(b'%PDF-'):
        raise HTTPException(400, 'Only PDF documents are accepted.')
    try:
        passages = pdf_passages(data)
    except Exception as exc:
        raise HTTPException(422, str(exc) if isinstance(exc, ValueError) else 'Cannot read this PDF.') from exc
    backend = os.getenv('EMBEDDING_BACKEND', 'lsa')
    if backend not in {'lsa', 'minilm'}:
        raise HTTPException(503, 'Unknown embedding backend.')
    try:
        index = Index(passages, MiniLMEncoder() if backend == 'minilm' else LSAEncoder())
    except ImportError as exc:
        raise HTTPException(503, 'Install requirements-semantic.txt to use the MiniLM backend.') from exc
    except ValueError as exc:
        raise HTTPException(422, 'PDF text has too few indexable terms.') from exc
    except Exception as exc:
        raise HTTPException(503, 'Embedding backend failed. Check the server and model installation.') from exc
    document_id = uuid4().hex
    with lock:
        store[document_id] = index
        while len(store) > MAX_DOCUMENTS:
            store.popitem(last=False)
    return {'document_id': document_id, 'filename': Path(file.filename or 'document.pdf').name,
            'passages': len(passages), 'backend': index.encoder.name}


@app.post('/api/ask')
def ask(query: Query):
    with lock:
        index = store.get(query.document_id)
        if index is None:
            raise HTTPException(404, 'Document session expired. Upload your PDF again.')
        store.move_to_end(query.document_id)
    sources = index.search(query.question, query.top_k)
    return {'answer': sources[0]['text'] if sources else None,
            'answer_page': sources[0]['page'] if sources else None,
            'sources': sources, 'backend': index.encoder.name,
            'note': 'Extracted passage, not a generated answer. Similarity is not confidence.'}


@app.delete('/api/document/{document_id}')
def remove(document_id: str):
    with lock:
        store.pop(document_id, None)
    return {'deleted': True}
