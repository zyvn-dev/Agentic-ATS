"""Hybrid retrieval with Reciprocal Rank Fusion (RRF)."""

from dataclasses import dataclass

from ats.config import settings
from ats.retrieval.bm25 import BM25Index
from ats.retrieval.dense import DenseIndex, get_embeddings


@dataclass
class RetrievalResult:
    doc_id: str
    rrf_score: float
    bm25_rank: int | None
    bm25_score: float | None
    dense_rank: int | None
    dense_score: float | None


def reciprocal_rank_fusion(
    ranked_lists: list[list[tuple[str, float]]],
    k: int = 60,
) -> list[RetrievalResult]:
    scores: dict[str, float] = {}
    ranks: dict[str, dict[str, tuple[int, float]]] = {}

    for list_idx, ranked_list in enumerate(ranked_lists):
        list_name = f"list_{list_idx}"
        for rank, (doc_id, score) in enumerate(ranked_list, 1):
            rrf_score = 1.0 / (k + rank)
            scores[doc_id] = scores.get(doc_id, 0.0) + rrf_score
            if doc_id not in ranks:
                ranks[doc_id] = {}
            ranks[doc_id][list_name] = (rank, score)

    sorted_docs = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    results = []
    for doc_id, rrf_score in sorted_docs:
        doc_ranks = ranks.get(doc_id, {})
        bm25_info = doc_ranks.get("list_0")
        dense_info = doc_ranks.get("list_1")
        results.append(RetrievalResult(
            doc_id=doc_id,
            rrf_score=rrf_score,
            bm25_rank=bm25_info[0] if bm25_info else None,
            bm25_score=bm25_info[1] if bm25_info else None,
            dense_rank=dense_info[0] if dense_info else None,
            dense_score=dense_info[1] if dense_info else None,
        ))

    return results


class HybridRetriever:
    def __init__(self, bm25_index: BM25Index, dense_index: DenseIndex):
        self.bm25 = bm25_index
        self.dense = dense_index

    async def search(
        self,
        query: str,
        top_k: int | None = None,
        rrf_k: int | None = None,
    ) -> list[RetrievalResult]:
        top_k = top_k or settings.retrieval_top_k
        rrf_k = rrf_k or settings.rrf_k

        bm25_results = self.bm25.search(query, top_k=top_k)
        query_embedding = await get_embeddings([query])
        dense_results = self.dense.search(query_embedding[0], top_k=top_k)
        fused = reciprocal_rank_fusion([bm25_results, dense_results], k=rrf_k)

        return fused[:top_k]
