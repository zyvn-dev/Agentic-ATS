"""Pipeline orchestrator that runs agents through the state machine."""

import time
from datetime import datetime, timezone

from ats.agents.agents import (
    BaseAgent,
    ComplianceAgent,
    CriticAgent,
    ExtractorAgent,
    PlannerAgent,
    RankerAgent,
    RetrieverAgent,
)
from ats.agents.state_machine import PipelineContext, PipelineState
from ats.config import settings
from ats.retrieval.bm25 import BM25Index
from ats.retrieval.dense import DenseIndex


class PipelineOrchestrator:
    def __init__(
        self,
        bm25_index: BM25Index,
        dense_index: DenseIndex,
        resume_texts: dict[str, str],
    ):
        self.agents: dict[PipelineState, BaseAgent] = {
            PipelineState.PLANNING: PlannerAgent(),
            PipelineState.EXTRACTING: ExtractorAgent(),
            PipelineState.RETRIEVING: RetrieverAgent(bm25_index, dense_index),
            PipelineState.RANKING: RankerAgent(resume_texts),
            PipelineState.CRITIQUING: CriticAgent(),
            PipelineState.COMPLIANCE_CHECK: ComplianceAgent(),
        }

    async def run(
        self,
        job_id: str,
        job_description: str,
        requirements: list[str],
        must_haves: list[str],
    ) -> PipelineContext:
        ctx = PipelineContext(
            job_id=job_id,
            job_description=job_description,
            requirements=requirements,
            must_haves=must_haves,
            max_iterations=settings.max_agents_iterations,
        )

        pipeline_order = [
            PipelineState.PLANNING,
            PipelineState.EXTRACTING,
            PipelineState.RETRIEVING,
            PipelineState.RANKING,
            PipelineState.CRITIQUING,
            PipelineState.COMPLIANCE_CHECK,
        ]

        for target_state in pipeline_order:
            if ctx.is_over_limit():
                ctx.errors.append(f"Iteration cap ({ctx.max_iterations}) reached at {ctx.state.value}")
                ctx.state = PipelineState.FAILED
                break

            agent = self.agents.get(target_state)
            if not agent:
                ctx.errors.append(f"No agent for state {target_state.value}")
                ctx.state = PipelineState.FAILED
                break

            try:
                ctx = await agent.run(ctx)
            except Exception as e:
                ctx.errors.append(f"Agent {agent.name} failed: {str(e)}")
                ctx.state = PipelineState.FAILED
                break

            if ctx.critique_results.get("needs_rerank") and target_state == PipelineState.CRITIQUING:
                ctx.critique_results["needs_rerank"] = False
                try:
                    ranker = self.agents[PipelineState.RANKING]
                    ctx = await ranker.run(ctx)
                except Exception as e:
                    ctx.errors.append(f"Re-ranking failed: {str(e)}")

        if ctx.state not in (PipelineState.COMPLETED, PipelineState.FAILED):
            ctx.state = PipelineState.COMPLETED

        return ctx
