"""FAISS retriever for the GB Tourism AI Guide.

Loads the committed index.faiss + metadata.json, embeds the user query
with BAAI/bge-m3 (normalized) and returns the most similar chunks.
"""

from __future__ import annotations

import json
from pathlib import Path

import faiss
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).parent
EMBEDDING_MODEL = "BAAI/bge-m3"


class Retriever:
    def __init__(self, top_k: int = 5):
        self.top_k = top_k
        self.index = faiss.read_index(str(BASE_DIR / "index.faiss"))
        metadata = json.loads(
            (BASE_DIR / "metadata.json").read_text(encoding="utf-8"))
        self.chunks = metadata["chunks"]
        if self.index.ntotal != len(self.chunks):
            raise ValueError(
                f"Index/metadata mismatch: {self.index.ntotal} vectors vs "
                f"{len(self.chunks)} chunks. Re-run build_index.py.")
        self.model = SentenceTransformer(EMBEDDING_MODEL)

    def search(self, query: str, top_k: int | None = None) -> list[dict]:
        k = top_k or self.top_k
        vector = self.model.encode(
            [query], normalize_embeddings=True).astype("float32")
        scores, indices = self.index.search(vector, k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            chunk = dict(self.chunks[idx])
            chunk["score"] = float(score)
            results.append(chunk)
        return results
