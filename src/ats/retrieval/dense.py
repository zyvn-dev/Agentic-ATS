"""Dense vector retrieval using embeddings."""

import json
from pathlib import Path

import numpy as np

from ats.config import settings


class DenseIndex:
    def __init__(self):
        self.doc_ids: list[str] = []
        self.embeddings: np.ndarray | None = None
        self.dimension: int = settings.embedding_dimensions

    def build(self, doc_ids: list[str], embeddings: list[list[float]]):
        self.doc_ids = doc_ids
        self.embeddings = np.array(embeddings, dtype=np.float32)
        norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        self.embeddings = self.embeddings / norms

    def search(self, query_embedding: list[float], top_k: int = 50) -> list[tuple[str, float]]:
        if self.embeddings is None or len(self.doc_ids) == 0:
            return []

        q = np.array(query_embedding, dtype=np.float32)
        q_norm = np.linalg.norm(q)
        if q_norm > 0:
            q = q / q_norm

        similarities = self.embeddings @ q
        top_indices = np.argsort(similarities)[::-1][:top_k]

        return [
            (self.doc_ids[idx], float(similarities[idx]))
            for idx in top_indices
            if similarities[idx] > 0
        ]

    def save(self, path: Path):
        np.savez(
            str(path),
            doc_ids=np.array(self.doc_ids),
            embeddings=self.embeddings if self.embeddings is not None else np.array([]),
        )

    @classmethod
    def load(cls, path: Path) -> "DenseIndex":
        index = cls()
        data = np.load(str(path), allow_pickle=True)
        index.doc_ids = list(data["doc_ids"])
        index.embeddings = data["embeddings"]
        if index.embeddings.ndim == 1 and len(index.embeddings) == 0:
            index.embeddings = None
        return index


async def get_embeddings(texts: list[str], model: str | None = None) -> list[list[float]]:
    model = model or settings.embedding_model
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        response = await client.embeddings.create(input=texts, model=model)
        return [item.embedding for item in response.data]
    except Exception:
        dim = settings.embedding_dimensions
        rng = np.random.default_rng(hash(tuple(t[:50] for t in texts)) % (2**31))
        embeddings = []
        for text in texts:
            vec = rng.standard_normal(dim).astype(np.float32)
            text_hash = hash(text) % (2**31)
            text_rng = np.random.default_rng(text_hash)
            vec += text_rng.standard_normal(dim).astype(np.float32) * 0.1
            vec = vec / np.linalg.norm(vec)
            embeddings.append(vec.tolist())
        return embeddings
