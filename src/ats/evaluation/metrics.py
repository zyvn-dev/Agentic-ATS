"""IR evaluation metrics: nDCG, MRR, Recall, with confidence intervals and significance tests."""

import math
import random
from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass
class EvalResult:
    metric: str
    value: float
    ci_lower: float
    ci_upper: float
    n_queries: int


@dataclass
class AblationResult:
    variant: str
    ndcg_at_10: EvalResult
    mrr: EvalResult
    recall_at_50: EvalResult


@dataclass
class SignificanceTest:
    variant_a: str
    variant_b: str
    metric: str
    p_value: float
    significant: bool
    effect_size: float


def dcg_at_k(relevances: list[float], k: int) -> float:
    result = 0.0
    for i, rel in enumerate(relevances[:k]):
        result += rel / math.log2(i + 2)
    return result


def ndcg_at_k(relevances: list[float], k: int) -> float:
    actual_dcg = dcg_at_k(relevances, k)
    ideal_dcg = dcg_at_k(sorted(relevances, reverse=True), k)
    if ideal_dcg == 0:
        return 0.0
    return actual_dcg / ideal_dcg


def mrr(ranked_relevances: list[float]) -> float:
    for i, rel in enumerate(ranked_relevances):
        if rel > 0:
            return 1.0 / (i + 1)
    return 0.0


def recall_at_k(ranked_doc_ids: list[str], relevant_ids: set[str], k: int) -> float:
    if not relevant_ids:
        return 0.0
    retrieved_relevant = sum(1 for doc_id in ranked_doc_ids[:k] if doc_id in relevant_ids)
    return retrieved_relevant / len(relevant_ids)


def bootstrap_ci(values: list[float], n_bootstrap: int = 1000, alpha: float = 0.05) -> tuple[float, float]:
    if len(values) < 2:
        v = values[0] if values else 0.0
        return v, v

    rng = np.random.default_rng(42)
    boot_means = []
    arr = np.array(values)
    for _ in range(n_bootstrap):
        sample = rng.choice(arr, size=len(arr), replace=True)
        boot_means.append(float(np.mean(sample)))

    boot_means.sort()
    lower_idx = int(n_bootstrap * alpha / 2)
    upper_idx = int(n_bootstrap * (1 - alpha / 2))
    return boot_means[lower_idx], boot_means[min(upper_idx, len(boot_means) - 1)]


def paired_t_test(scores_a: list[float], scores_b: list[float]) -> tuple[float, float]:
    if len(scores_a) != len(scores_b) or len(scores_a) < 2:
        return 1.0, 0.0
    t_stat, p_value = stats.ttest_rel(scores_a, scores_b)
    effect_size = float(np.mean(np.array(scores_b) - np.array(scores_a)) /
                        max(np.std(np.array(scores_b) - np.array(scores_a)), 1e-10))
    return float(p_value), float(effect_size)


@dataclass
class QueryRelevance:
    query_id: str
    query_text: str
    relevant_docs: dict[str, int]  # doc_id -> relevance grade (0-3)


def evaluate_ranking(
    qrels: list[QueryRelevance],
    system_results: dict[str, list[str]],  # query_id -> ranked doc_ids
    k_ndcg: int = 10,
    k_recall: int = 50,
) -> dict[str, EvalResult]:
    ndcg_scores = []
    mrr_scores = []
    recall_scores = []

    for qrel in qrels:
        ranked_ids = system_results.get(qrel.query_id, [])
        if not ranked_ids:
            continue

        relevances = [qrel.relevant_docs.get(doc_id, 0) for doc_id in ranked_ids]
        ndcg_scores.append(ndcg_at_k(relevances, k_ndcg))
        mrr_scores.append(mrr(relevances))

        relevant_set = {doc_id for doc_id, grade in qrel.relevant_docs.items() if grade > 0}
        recall_scores.append(recall_at_k(ranked_ids, relevant_set, k_recall))

    results = {}
    for name, scores in [
        (f"nDCG@{k_ndcg}", ndcg_scores),
        ("MRR", mrr_scores),
        (f"Recall@{k_recall}", recall_scores),
    ]:
        if scores:
            mean_val = float(np.mean(scores))
            ci_low, ci_high = bootstrap_ci(scores)
            results[name] = EvalResult(
                metric=name, value=mean_val,
                ci_lower=ci_low, ci_upper=ci_high, n_queries=len(scores),
            )

    return results


def run_ablation(
    qrels: list[QueryRelevance],
    variant_results: dict[str, dict[str, list[str]]],  # variant_name -> {query_id: ranked_docs}
) -> list[AblationResult]:
    ablation_results = []

    for variant_name, results in variant_results.items():
        metrics = evaluate_ranking(qrels, results)
        ablation_results.append(AblationResult(
            variant=variant_name,
            ndcg_at_10=metrics.get("nDCG@10", EvalResult("nDCG@10", 0, 0, 0, 0)),
            mrr=metrics.get("MRR", EvalResult("MRR", 0, 0, 0, 0)),
            recall_at_50=metrics.get("Recall@50", EvalResult("Recall@50", 0, 0, 0, 0)),
        ))

    return ablation_results


def run_significance_tests(
    qrels: list[QueryRelevance],
    baseline_results: dict[str, list[str]],
    variant_results: dict[str, dict[str, list[str]]],
    baseline_name: str = "bm25",
) -> list[SignificanceTest]:
    tests = []

    baseline_ndcg = []
    for qrel in qrels:
        ranked = baseline_results.get(qrel.query_id, [])
        rels = [qrel.relevant_docs.get(d, 0) for d in ranked]
        baseline_ndcg.append(ndcg_at_k(rels, 10))

    for variant_name, results in variant_results.items():
        if variant_name == baseline_name:
            continue

        variant_ndcg = []
        for qrel in qrels:
            ranked = results.get(qrel.query_id, [])
            rels = [qrel.relevant_docs.get(d, 0) for d in ranked]
            variant_ndcg.append(ndcg_at_k(rels, 10))

        if len(baseline_ndcg) == len(variant_ndcg) and len(baseline_ndcg) >= 2:
            p_value, effect_size = paired_t_test(baseline_ndcg, variant_ndcg)
            tests.append(SignificanceTest(
                variant_a=baseline_name,
                variant_b=variant_name,
                metric="nDCG@10",
                p_value=p_value,
                significant=p_value < 0.05,
                effect_size=effect_size,
            ))

    return tests
