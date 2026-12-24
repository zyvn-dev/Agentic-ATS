"""Six specialised agents for the ATS pipeline."""

import json
import time
from abc import ABC, abstractmethod

from ats.agents.state_machine import AgentTraceEntry, PipelineContext, PipelineState
from ats.config import settings
from ats.parsing.resume_parser import normalize_skill
from ats.retrieval.bm25 import BM25Index, tokenize
from ats.retrieval.dense import DenseIndex, get_embeddings
from ats.retrieval.hybrid import HybridRetriever
from ats.ranking.reranker import batch_rerank


class BaseAgent(ABC):
    name: str = "base"

    @abstractmethod
    async def run(self, ctx: PipelineContext) -> PipelineContext:
        ...

    def _trace(self, ctx: PipelineContext, input_summary: str, output_summary: str,
               duration_ms: float, model_id: str | None = None, error: str | None = None):
        ctx.add_trace(AgentTraceEntry(
            agent_name=self.name,
            state=ctx.state.value,
            iteration=ctx.iteration,
            input_summary=input_summary,
            output_summary=output_summary,
            duration_ms=duration_ms,
            model_id=model_id,
            error=error,
        ))


class PlannerAgent(BaseAgent):
    name = "planner"

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        start = time.time()
        ctx.transition(PipelineState.PLANNING)

        plan = {
            "steps": [
                "1. Extract structured criteria from job description",
                "2. Retrieve candidates using hybrid search (BM25 + dense)",
                "3. Rerank top candidates with cross-encoder scoring",
                "4. Critique rankings and check must-have requirements",
                "5. Run compliance checks for bias and sensitive attributes",
                "6. Produce final ranked shortlist with evidence",
            ],
            "retrieval_top_k": settings.retrieval_top_k,
            "rerank_top_k": settings.rerank_top_k,
            "job_id": ctx.job_id,
        }
        ctx.extracted_criteria["plan"] = plan

        duration = (time.time() - start) * 1000
        self._trace(ctx, f"Job: {ctx.job_id}", f"Plan with {len(plan['steps'])} steps", duration)
        ctx.checkpoint()
        return ctx


class ExtractorAgent(BaseAgent):
    name = "extractor"

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        start = time.time()
        ctx.transition(PipelineState.EXTRACTING)

        requirements = ctx.requirements or []
        must_haves = ctx.must_haves or []

        desc_lower = ctx.job_description.lower()
        keywords = set()
        for req in requirements + must_haves:
            for word in req.lower().split():
                if len(word) > 2:
                    keywords.add(word)

        query_parts = [ctx.job_description[:500]]
        if requirements:
            query_parts.append(" ".join(requirements[:10]))

        ctx.extracted_criteria.update({
            "search_query": " ".join(query_parts),
            "keywords": sorted(keywords),
            "requirements": requirements,
            "must_haves": must_haves,
            "nice_to_haves": ctx.extracted_criteria.get("nice_to_haves", []),
        })

        duration = (time.time() - start) * 1000
        self._trace(ctx, f"{len(requirements)} requirements",
                     f"Extracted {len(keywords)} keywords", duration)
        ctx.checkpoint()
        return ctx


class RetrieverAgent(BaseAgent):
    name = "retriever"

    def __init__(self, bm25_index: BM25Index, dense_index: DenseIndex):
        self.bm25 = bm25_index
        self.dense = dense_index

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        start = time.time()
        ctx.transition(PipelineState.RETRIEVING)

        query = ctx.extracted_criteria.get("search_query", ctx.job_description[:500])
        retriever = HybridRetriever(self.bm25, self.dense)
        results = await retriever.search(query, top_k=settings.retrieval_top_k)

        ctx.retrieved_candidates = [
            {
                "doc_id": r.doc_id,
                "rrf_score": r.rrf_score,
                "bm25_rank": r.bm25_rank,
                "bm25_score": r.bm25_score,
                "dense_rank": r.dense_rank,
                "dense_score": r.dense_score,
            }
            for r in results
        ]

        duration = (time.time() - start) * 1000
        self._trace(ctx, f"Query: {query[:100]}...",
                     f"Retrieved {len(results)} candidates", duration, "hybrid-bm25+dense")
        ctx.checkpoint()
        return ctx


class RankerAgent(BaseAgent):
    name = "ranker"

    def __init__(self, resume_texts: dict[str, str]):
        self.resume_texts = resume_texts

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        start = time.time()
        ctx.transition(PipelineState.RANKING)

        top_candidates = ctx.retrieved_candidates[:settings.rerank_top_k]
        candidates_for_rerank = []
        for c in top_candidates:
            doc_id = c["doc_id"]
            if doc_id in self.resume_texts:
                candidates_for_rerank.append((doc_id, self.resume_texts[doc_id]))

        if candidates_for_rerank:
            results = await batch_rerank(
                job_description=ctx.job_description,
                requirements=ctx.requirements,
                must_haves=ctx.must_haves,
                candidates=candidates_for_rerank,
                model=settings.reranker_model,
            )
            ctx.ranked_results = [
                {
                    "doc_id": r.doc_id,
                    "overall_score": r.overall_score,
                    "subscores": [s.model_dump() for s in r.subscores],
                    "evidence": [e.model_dump() for e in r.evidence],
                    "gaps": r.gaps,
                    "explanation": r.explanation,
                    "model_id": r.model_id,
                    "latency_ms": r.latency_ms,
                }
                for r in results
            ]
        else:
            ctx.ranked_results = []

        duration = (time.time() - start) * 1000
        self._trace(ctx, f"{len(candidates_for_rerank)} candidates",
                     f"Ranked {len(ctx.ranked_results)} candidates",
                     duration, settings.reranker_model)
        ctx.checkpoint()
        return ctx


class CriticAgent(BaseAgent):
    name = "critic"

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        start = time.time()
        ctx.transition(PipelineState.CRITIQUING)

        issues = []
        for i, result in enumerate(ctx.ranked_results):
            must_have_gaps = [g for g in result.get("gaps", []) if "MUST-HAVE" in g.upper()]
            if must_have_gaps and i < 5:
                issues.append({
                    "doc_id": result["doc_id"],
                    "rank": i + 1,
                    "issue": f"Top-{i+1} candidate missing must-haves: {must_have_gaps}",
                })

            if result.get("overall_score", 0) < 0.2 and i < 10:
                issues.append({
                    "doc_id": result["doc_id"],
                    "rank": i + 1,
                    "issue": f"Low score ({result['overall_score']:.2f}) in top 10",
                })

        ctx.critique_results = {
            "issues": issues,
            "total_ranked": len(ctx.ranked_results),
            "needs_rerank": False,
        }

        duration = (time.time() - start) * 1000
        self._trace(ctx, f"{len(ctx.ranked_results)} ranked candidates",
                     f"Found {len(issues)} issues", duration)
        ctx.checkpoint()
        return ctx


class ComplianceAgent(BaseAgent):
    name = "compliance"

    SENSITIVE_PATTERNS = [
        "age", "gender", "sex", "race", "ethnicity", "religion", "disability",
        "marital status", "pregnancy", "national origin", "sexual orientation",
        "genetic information", "citizenship",
    ]

    async def run(self, ctx: PipelineContext) -> PipelineContext:
        start = time.time()
        ctx.transition(PipelineState.COMPLIANCE_CHECK)

        flags = []
        for result in ctx.ranked_results:
            for subscore in result.get("subscores", []):
                for evidence in subscore.get("evidence", []):
                    text = evidence.get("text", "").lower()
                    for pattern in self.SENSITIVE_PATTERNS:
                        if pattern in text:
                            flags.append({
                                "doc_id": result["doc_id"],
                                "attribute": pattern,
                                "context": evidence["text"][:100],
                                "severity": "warning",
                            })

        ctx.compliance_results = {
            "flags": flags,
            "checked_candidates": len(ctx.ranked_results),
            "passed": len(flags) == 0,
        }

        ctx.final_results = ctx.ranked_results

        duration = (time.time() - start) * 1000
        self._trace(ctx, f"{len(ctx.ranked_results)} candidates",
                     f"Compliance: {len(flags)} flags", duration)
        ctx.checkpoint()
        return ctx
