"""Tests for evaluation metrics."""

import pytest

from ats.evaluation.metrics import (
    dcg_at_k,
    ndcg_at_k,
    mrr,
    recall_at_k,
    bootstrap_ci,
    QueryRelevance,
    evaluate_ranking,
)


def test_dcg_at_k():
    relevances = [3, 2, 3, 0, 1, 2]
    result = dcg_at_k(relevances, 6)
    assert result > 0
    assert dcg_at_k([3], 1) == 3.0 / 1.0


def test_ndcg_perfect():
    relevances = [3, 2, 1, 0]
    assert ndcg_at_k(relevances, 4) == 1.0


def test_ndcg_zero():
    relevances = [0, 0, 0]
    assert ndcg_at_k(relevances, 3) == 0.0


def test_mrr():
    assert mrr([0, 0, 1, 0]) == 1 / 3
    assert mrr([1, 0, 0]) == 1.0
    assert mrr([0, 0, 0]) == 0.0


def test_recall_at_k():
    ranked = ["d1", "d2", "d3", "d4", "d5"]
    relevant = {"d2", "d4", "d6"}
    assert recall_at_k(ranked, relevant, 5) == pytest.approx(2 / 3)
    assert recall_at_k(ranked, relevant, 2) == pytest.approx(1 / 3)


def test_bootstrap_ci():
    values = [0.5, 0.6, 0.7, 0.55, 0.65, 0.72, 0.58, 0.63]
    ci_low, ci_high = bootstrap_ci(values)
    assert ci_low < ci_high
    mean_val = sum(values) / len(values)
    assert ci_low <= mean_val <= ci_high


def test_evaluate_ranking():
    qrels = [
        QueryRelevance("q1", "python developer", {"d1": 3, "d2": 2, "d3": 1}),
        QueryRelevance("q2", "ml engineer", {"d2": 3, "d4": 2}),
    ]
    results = {
        "q1": ["d1", "d3", "d2", "d5"],
        "q2": ["d4", "d2", "d1"],
    }
    metrics = evaluate_ranking(qrels, results)
    assert "nDCG@10" in metrics
    assert "MRR" in metrics
    assert "Recall@50" in metrics
    assert metrics["nDCG@10"].value > 0
    assert metrics["MRR"].value > 0
