"""BM25 sparse retrieval engine."""

import json
import math
import re
from collections import Counter
from pathlib import Path

from ats.config import settings


def tokenize(text: str) -> list[str]:
    text = text.lower()
    tokens = re.findall(r"\b[a-z0-9+#.]+\b", text)
    stopwords = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "do", "does", "did", "will", "would",
        "could", "should", "may", "might", "shall", "can", "it", "its", "this",
        "that", "these", "those", "i", "we", "you", "he", "she", "they", "me",
        "us", "him", "her", "them", "my", "our", "your", "his", "their",
        "not", "no", "nor", "so", "as", "if", "then", "than", "too", "very",
    }
    return [t for t in tokens if t not in stopwords and len(t) > 1]


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_ids: list[str] = []
        self.doc_lengths: list[int] = []
        self.doc_freqs: dict[str, int] = {}
        self.term_freqs: dict[str, dict[int, int]] = {}
        self.avg_dl: float = 0.0
        self.n_docs: int = 0

    def build(self, documents: list[tuple[str, str]]):
        self.doc_ids = []
        self.doc_lengths = []
        self.doc_freqs = {}
        self.term_freqs = {}

        for doc_id, text in documents:
            tokens = tokenize(text)
            idx = len(self.doc_ids)
            self.doc_ids.append(doc_id)
            self.doc_lengths.append(len(tokens))

            tf = Counter(tokens)
            seen_terms = set()
            for term, freq in tf.items():
                if term not in self.term_freqs:
                    self.term_freqs[term] = {}
                self.term_freqs[term][idx] = freq
                if term not in seen_terms:
                    self.doc_freqs[term] = self.doc_freqs.get(term, 0) + 1
                    seen_terms.add(term)

        self.n_docs = len(self.doc_ids)
        self.avg_dl = sum(self.doc_lengths) / max(self.n_docs, 1)

    def search(self, query: str, top_k: int = 50) -> list[tuple[str, float]]:
        query_tokens = tokenize(query)
        scores: dict[int, float] = {}

        for token in query_tokens:
            if token not in self.term_freqs:
                continue
            df = self.doc_freqs.get(token, 0)
            idf = math.log((self.n_docs - df + 0.5) / (df + 0.5) + 1)

            for doc_idx, tf in self.term_freqs[token].items():
                dl = self.doc_lengths[doc_idx]
                numerator = tf * (self.k1 + 1)
                denominator = tf + self.k1 * (1 - self.b + self.b * dl / max(self.avg_dl, 1))
                score = idf * numerator / denominator
                scores[doc_idx] = scores.get(doc_idx, 0) + score

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        return [(self.doc_ids[idx], score) for idx, score in ranked]

    def save(self, path: Path):
        data = {
            "k1": self.k1,
            "b": self.b,
            "doc_ids": self.doc_ids,
            "doc_lengths": self.doc_lengths,
            "doc_freqs": self.doc_freqs,
            "term_freqs": {
                term: {str(k): v for k, v in postings.items()}
                for term, postings in self.term_freqs.items()
            },
        }
        path.write_text(json.dumps(data))

    @classmethod
    def load(cls, path: Path) -> "BM25Index":
        data = json.loads(path.read_text())
        index = cls(k1=data["k1"], b=data["b"])
        index.doc_ids = data["doc_ids"]
        index.doc_lengths = data["doc_lengths"]
        index.doc_freqs = data["doc_freqs"]
        index.term_freqs = {
            term: {int(k): v for k, v in postings.items()}
            for term, postings in data["term_freqs"].items()
        }
        index.n_docs = len(index.doc_ids)
        index.avg_dl = sum(index.doc_lengths) / max(index.n_docs, 1)
        return index
