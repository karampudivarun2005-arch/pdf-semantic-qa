# PaperLens | PDF Semantic Q&A

A small, runnable document intelligence portfolio project: upload a text-based PDF, search its contents with vector similarity, and browse relevant passages and their **original PDF page numbers**.

This is an **extractive document search / Q&A system**, not a generative RAG chatbot. It shows text from the document itself rather than pretending an LLM has produced a factual answer.

## Run the app

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Select the included [sample PDF](examples/sample.pdf), click **Build search index**, and ask:

- What are payments reconciled against? (page 2)
- Who approves holiday requests? (page 3)
- What protects sensitive information? (page 1)

### Optional pretrained semantic embeddings

By default PaperLens creates LSA vectors from the uploaded document with TF-IDF + truncated SVD. It needs no pretrained model, API key or external LLM.

For a pretrained sentence-level model:

```bash
pip install -r requirements-semantic.txt
EMBEDDING_BACKEND=minilm uvicorn app.main:app --host 127.0.0.1 --port 8000
# Windows PowerShell: $env:EMBEDDING_BACKEND='minilm'; uvicorn app.main:app
```

This downloads the open-source `sentence-transformers/all-MiniLM-L6-v2` model on first use; subsequent local caching depends on the library. It can match paraphrases beyond an exact topic phrase. The MiniLM integration is optional and **has not been executed in the development environment**, which lacked sentence-transformers and Torch. The LSA implementation is the tested default.

## Architecture

```mermaid
flowchart LR
    A[Uploaded PDF] --> B[pypdf: page text]
    B --> C[110-word chunks with 25-word overlap]
    C --> D[Encoder: LSA or optional MiniLM]
    D --> E[Normalized in-memory vectors]
    F[Question] --> G[Same encoder]
    G --> H[Cosine similarity ranking]
    E --> H
    H --> I[Best extract and page citations]
```

| Component | Implementation |
| --- | --- |
| API | FastAPI, typed request validation |
| PDF processing | pypdf with per-page chunking |
| Retrieval | TF-IDF + SVD dense embeddings; NumPy cosine scoring |
| Semantic model option | sentence-transformers MiniLM |
| Interface | Responsive HTML, CSS, vanilla JavaScript |
| Validation | 4 integration tests using FastAPI TestClient |

The default encoder learns a smaller vector space from term co-occurrence in the document. It can sometimes surface related passages, but has no general-world language understanding. Very short documents explicitly fall back to TF-IDF cosine retrieval; a status label names the backend actually used.

## API

Interactive Swagger documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

- `POST /api/document`: multipart field `file`; returns a document ID, passage count and backend.
- `POST /api/ask`: JSON document ID, question, optional top_k (1–10); returns best extract, page number and ranked source passages.
- `DELETE /api/document/{document_id}`: removes its index.
- `GET /health`: server health and selected backend.

## Tests

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Four tests exercise rendering/health, document upload plus ranked citations and deletion, no-match behavior, and unsupported file rejection. They use an original synthetic sample PDF rather than private user documents.

## Limitations and responsible deployment

- No OCR; scanned PDFs need text extraction first.
- The nearest passage may not answer the question. Similarity is a ranking score, not a confidence probability.
- Entire index lives in RAM with up to eight recent document sessions; restart clears all data.
- This is a **local single-user demo**, not a multi-tenant production app. No login or persistent storage. Do not expose it publicly or upload private documents on shared deployments without adding authentication, authorization, isolation, rate limiting and secure storage.
- Size and page limits: 10 MB, 100 pages, 1600 chunks.
- This is a prototype, not a verified benchmark. No invented accuracy, speed or user metrics.

## Learning goals

Designed to practice Python backend development, modular APIs, numerical vector retrieval, page provenance, frontend integration and end-to-end testing. The implementation was developed with AI assistance; a learner should review and understand the code before presenting or modifying it in an interview.
