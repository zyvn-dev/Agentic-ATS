"""Human approval endpoints for consequential actions."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ats.database import get_db
from ats.models.db import Approval, Candidate, User
from ats.models.schemas import ApprovalRequest, ApprovalResponse
from ats.security.auth import get_current_user
from ats.security.audit import log_action

router = APIRouter(prefix="/approvals", tags=["approvals"])

CONSEQUENTIAL_ACTIONS = {"reject", "offer", "advance"}


@router.post("/{candidate_id}", response_model=ApprovalResponse, status_code=201)
async def request_approval(
    candidate_id: str,
    request: ApprovalRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if request.action not in CONSEQUENTIAL_ACTIONS:
        raise HTTPException(400, f"Action must be one of: {CONSEQUENTIAL_ACTIONS}")

    result = await db.execute(select(Candidate).where(Candidate.id == candidate_id))
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(404, "Candidate not found")

    approval = Approval(
        candidate_id=candidate_id,
        action=request.action,
        status="pending",
        reason=request.reason,
    )
    db.add(approval)
    await db.commit()
    await db.refresh(approval)
    await log_action(db, "approval_requested", "approval", approval.id, user.id,
                     {"action": request.action, "candidate_id": candidate_id})
    return approval


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve_action(
    approval_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(Approval).where(Approval.id == approval_id))
    approval = result.scalar_one_or_none()
    if not approval:
        raise HTTPException(404, "Approval not found")
    if approval.status != "pending":
        raise HTTPException(400, f"Approval already {approval.status}")

    approval.status = "approved"
    approval.approver_id = user.id
    approval.approved_at = datetime.now(timezone.utc)

    result = await db.execute(select(Candidate).where(Candidate.id == approval.candidate_id))
    candidate = result.scalar_one_or_none()
    if candidate:
        status_map = {"reject": "rejected", "offer": "offered", "advance": "reviewed"}
        candidate.status = status_map.get(approval.action, candidate.status)

    await db.commit()
    await db.refresh(approval)
    await log_action(db, "approval_approved", "approval", approval.id, user.id,
                     {"action": approval.action})
    return approval


@router.post("/{approval_id}/deny", response_model=ApprovalResponse)
async def deny_action(
    approval_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(Approval).where(Approval.id == approval_id))
    approval = result.scalar_one_or_none()
    if not approval:
        raise HTTPException(404, "Approval not found")
    if approval.status != "pending":
        raise HTTPException(400, f"Approval already {approval.status}")

    approval.status = "denied"
    approval.approver_id = user.id
    approval.approved_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(approval)
    await log_action(db, "approval_denied", "approval", approval.id, user.id)
    return approval


@router.get("/pending", response_model=list[ApprovalResponse])
async def list_pending_approvals(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Approval).where(Approval.status == "pending").order_by(Approval.created_at.desc())
    )
    return result.scalars().all()
