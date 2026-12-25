"""Page-aware chunking and vector retrieval with explicit backend selection."""
from dataclasses import dataclass
from io import BytesIO
from typing import Protocol

import numpy as np
from pypdf import PdfReader
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


@dataclass(frozen=True)
class Passage:
    page: int
    text: str


class Encoder(Protocol):
    name: str
    def fit_transform(self, texts: list[str]) -> np.ndarray: ...
    def transform(self, texts: list[str]) -> np.ndarray: ...


class LSAEncoder:
    """Corpus-trained dense embeddings using TF-IDF + truncated SVD."""
    name = 'Latent semantic analysis (local corpus-trained embeddings)'

    def __init__(self):
        self.vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2), sublinear_tf=True)
        self.svd = None

    def fit_transform(self, texts):
        x = self.vectorizer.fit_transform(texts)
        k = min(128, x.shape[0] - 1, x.shape[1] - 1)
        if k >= 2:
            self.svd = TruncatedSVD(n_components=k, random_state=42)
            return normalize(self.svd.fit_transform(x))
        # A very short document cannot support reliable dimensionality reduction.
        self.name = 'TF-IDF cosine retrieval (document too small for LSA)'
        return normalize(x.toarray())

    def transform(self, texts):
        x = self.vectorizer.transform(texts)
        return normalize(self.svd.transform(x) if self.svd is not None else x.toarray())


class MiniLMEncoder:
    """Optional pretrained model; caller explicitly opts in to loading it."""
    name = 'Sentence Transformers: all-MiniLM-L6-v2'

    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')

    def fit_transform(self, texts):
        return self.transform(texts)

    def transform(self, texts):
        return np.asarray(self.model.encode(texts, normalize_embeddings=True))


def pdf_passages(data: bytes, size: int = 110, overlap: int = 25) -> list[Passage]:
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise ValueError('Encrypted PDFs are not supported.')
    if len(reader.pages) > 100:
        raise ValueError('PDF must contain at most 100 pages.')
    passages = []
    for page_number, page in enumerate(reader.pages, 1):
        words = (page.extract_text() or '').split()
        for start in range(0, len(words), size - overlap):
            passages.append(Passage(page_number, ' '.join(words[start:start+size])))
            if start + size >= len(words):
                break
    if not passages:
        raise ValueError('No extractable text found. Scanned images require OCR.')
    if len(passages) > 1600:
        raise ValueError('Document has too much text. Split it into smaller PDFs.')
    return passages


class Index:
    def __init__(self, passages: list[Passage], encoder: Encoder):
        self.passages = passages
        self.encoder = encoder
        self.vectors = encoder.fit_transform([p.text for p in passages])

    def search(self, question: str, limit: int = 5) -> list[dict]:
        q = self.encoder.transform([question])[0]
        if not np.any(q):
            return []
        scores = self.vectors @ q
        selected = np.argsort(-scores)[:limit]
        return [{'page': self.passages[i].page, 'text': self.passages[i].text,
                 'similarity': round(float(scores[i]), 4)}
                for i in selected if scores[i] > 1e-6]
