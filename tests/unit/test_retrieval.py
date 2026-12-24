"""Tests for retrieval system."""

import pytest

from ats.retrieval.bm25 import BM25Index, tokenize
from ats.retrieval.dense import DenseIndex
from ats.retrieval.hybrid import reciprocal_rank_fusion


DOCS = [
    ("doc1", "python developer with fastapi experience and rest api design"),
    ("doc2", "java developer with spring boot and microservices"),
    ("doc3", "python machine learning engineer with pytorch and nlp experience"),
    ("doc4", "frontend react developer with typescript and node.js"),
    ("doc5", "python data scientist with sql and statistics background"),
]


def test_tokenize():
    tokens = tokenize("Python Developer with REST API experience")
    assert "python" in tokens
    assert "developer" in tokens
    assert "rest" in tokens
    assert "with" not in tokens  # stopword


def test_bm25_build_and_search():
    index = BM25Index()
    index.build(DOCS)
    assert index.n_docs == 5

    results = index.search("python developer fastapi")
    assert len(results) > 0
    assert results[0][0] == "doc1"


def test_bm25_relevance_order():
    index = BM25Index()
    index.build(DOCS)

    results = index.search("machine learning pytorch nlp")
    doc_ids = [r[0] for r in results]
    assert "doc3" in doc_ids[:2]


def test_bm25_save_load(tmp_path):
    index = BM25Index()
    index.build(DOCS)

    path = tmp_path / "bm25.json"
    index.save(path)

    loaded = BM25Index.load(path)
    assert loaded.n_docs == 5
    results = loaded.search("python developer")
    assert len(results) > 0


def test_dense_index():
    import numpy as np
    rng = np.random.default_rng(42)

    doc_ids = [d[0] for d in DOCS]
    embeddings = [rng.standard_normal(128).tolist() for _ in DOCS]

    index = DenseIndex()
    index.dimension = 128
    index.build(doc_ids, embeddings)

    query = rng.standard_normal(128).tolist()
    results = index.search(query, top_k=3)
    assert len(results) <= 3
    assert all(isinstance(r[0], str) for r in results)


def test_rrf():
    list1 = [("doc1", 10.0), ("doc3", 8.0), ("doc5", 6.0)]
    list2 = [("doc3", 0.95), ("doc1", 0.85), ("doc2", 0.75)]

    results = reciprocal_rank_fusion([list1, list2], k=60)
    assert len(results) >= 3

    doc_ids = [r.doc_id for r in results]
    assert "doc1" in doc_ids
    assert "doc3" in doc_ids

    top2 = set(doc_ids[:2])
    assert "doc1" in top2 or "doc3" in top2
