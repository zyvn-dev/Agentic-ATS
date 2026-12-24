"""Ranking and candidate management endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ats.config import settings
from ats.database import get_db
from ats.models.db import Candidate, Job, RankingRun, Resume, User
from ats.models.schemas import (
    ApprovalRequest,
    ApprovalResponse,
    CandidateResponse,
    RankingRequest,
    RankingRunResponse,
)
from ats.security.auth import get_current_user
from ats.security.audit import log_action
from ats.retrieval.bm25 import BM25Index
from ats.retrieval.dense import DenseIndex, get_embeddings
from ats.agents.orchestrator import PipelineOrchestrator

router = APIRouter(prefix="/ranking", tags=["ranking"])


@router.post("/run", response_model=RankingRunResponse, status_code=201)
async def start_ranking_run(
    request: RankingRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(Job).where(Job.id == request.job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(404, "Job not found")

    result = await db.execute(select(Resume).where(Resume.is_deleted == False))
    resumes = result.scalars().all()
    if not resumes:
        raise HTTPException(400, "No resumes in the system")

    run = RankingRun(
        job_id=job.id,
        status="running",
        config=request.config or {},
        started_at=datetime.now(timezone.utc),
        total_candidates=len(resumes),
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    try:
        resume_texts = {r.id: r.raw_text for r in resumes if r.raw_text}
        documents = [(r.id, r.raw_text) for r in resumes if r.raw_text]

        bm25 = BM25Index(k1=settings.bm25_k1, b=settings.bm25_b)
        bm25.build(documents)

        doc_ids = [doc_id for doc_id, _ in documents]
        texts = [text for _, text in documents]
        embeddings = await get_embeddings(texts)

        dense = DenseIndex()
        dense.build(doc_ids, embeddings)

        orchestrator = PipelineOrchestrator(bm25, dense, resume_texts)
        ctx = await orchestrator.run(
            job_id=job.id,
            job_description=job.description,
            requirements=job.requirements or [],
            must_haves=job.must_haves or [],
        )

        for rank_idx, ranked in enumerate(ctx.final_results):
            candidate = Candidate(
                job_id=job.id,
                resume_id=ranked["doc_id"],
                overall_score=ranked.get("overall_score"),
                subscores=ranked.get("subscores"),
                evidence=ranked.get("evidence"),
                gaps=ranked.get("gaps"),
                explanation=ranked.get("explanation"),
                model_ids_used=[ranked.get("model_id", "unknown")],
                rank=rank_idx + 1,
                status="shortlisted" if rank_idx < settings.rerank_top_k else "new",
            )
            db.add(candidate)

        run.status = "completed"
        run.results = ctx.to_trace_dict()
        run.metrics = {
            "total_retrieved": len(ctx.retrieved_candidates),
            "total_reranked": len(ctx.ranked_results),
            "compliance_flags": len(ctx.compliance_results.get("flags", [])),
            "critique_issues": len(ctx.critique_results.get("issues", [])),
        }
        run.agent_trace = ctx.to_trace_dict()
        run.models_used = ctx.models_used
        run.retrieval_count = len(ctx.retrieved_candidates)
        run.reranked_count = len(ctx.ranked_results)
        run.completed_at = datetime.now(timezone.utc)

    except Exception as e:
        run.status = "failed"
        run.error_message = str(e)
        run.completed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(run)
    await log_action(db, "ranking_run", "ranking_run", run.id, user.id,
                     {"status": run.status, "job_id": job.id})
    return run


@router.get("/runs/{job_id}", response_model=list[RankingRunResponse])
async def list_ranking_runs(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(RankingRun).where(RankingRun.job_id == job_id).order_by(RankingRun.created_at.desc())
    )
    return result.scalars().all()


@router.get("/candidates/{job_id}", response_model=list[CandidateResponse])
async def list_candidates(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Candidate)
        .where(Candidate.job_id == job_id)
        .order_by(Candidate.rank)
    )
    candidates = result.scalars().all()

    responses = []
    for c in candidates:
        resume_result = await db.execute(select(Resume).where(Resume.id == c.resume_id))
        resume = resume_result.scalar_one_or_none()
        resp = CandidateResponse.model_validate(c)
        if resume:
            resp.resume = ResumeResponse.model_validate(resume) if hasattr(ResumeResponse, 'model_validate') else None
        responses.append(resp)

    return responses


@router.get("/candidate/{candidate_id}", response_model=CandidateResponse)
async def get_candidate(
    candidate_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(Candidate).where(Candidate.id == candidate_id))
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(404, "Candidate not found")
    return candidate


@router.get("/trace/{run_id}")
async def get_agent_trace(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(RankingRun).where(RankingRun.id == run_id))
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(404, "Ranking run not found")
    return run.agent_trace or {}
