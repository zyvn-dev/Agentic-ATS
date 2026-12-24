"""Resume upload and management endpoints."""

import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ats.config import settings
from ats.database import get_db
from ats.models.db import Resume, User
from ats.models.schemas import ResumeResponse
from ats.parsing.resume_parser import parse_resume, normalize_skill
from ats.security.auth import get_current_user
from ats.security.audit import log_action

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("/upload", response_model=ResumeResponse, status_code=201)
async def upload_resume(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(400, "No filename provided")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in (".pdf", ".docx", ".doc", ".txt"):
        raise HTTPException(400, f"Unsupported file type: {suffix}")

    upload_dir = settings.upload_dir
    upload_dir.mkdir(parents=True, exist_ok=True)

    import uuid
    file_id = str(uuid.uuid4())
    file_path = upload_dir / f"{file_id}{suffix}"

    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    try:
        parsed = parse_resume(file_path)
    except Exception as e:
        file_path.unlink(missing_ok=True)
        raise HTTPException(422, f"Failed to parse resume: {str(e)}")

    normalized_skills = [normalize_skill(s) for s in parsed.skills]

    resume = Resume(
        filename=file.filename,
        file_path=str(file_path),
        file_type=suffix.lstrip("."),
        raw_text=parsed.raw_text,
        parsed_data=parsed.model_dump(),
        parse_confidence=parsed.parse_confidence,
        skills=normalized_skills,
        experience_years=parsed.experience_years,
        education=parsed.education,
        contact_info=parsed.contact_info,
        sections=[s.model_dump() for s in parsed.sections],
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)
    await log_action(db, "upload_resume", "resume", resume.id, user.id)
    return resume


@router.get("/", response_model=list[ResumeResponse])
async def list_resumes(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Resume).where(Resume.is_deleted == False).order_by(Resume.uploaded_at.desc())
    )
    return result.scalars().all()


@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(Resume).where(Resume.id == resume_id, Resume.is_deleted == False))
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "Resume not found")
    return resume


@router.delete("/{resume_id}", status_code=204)
async def delete_resume(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from datetime import datetime, timezone
    result = await db.execute(select(Resume).where(Resume.id == resume_id))
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "Resume not found")

    resume.is_deleted = True
    resume.deleted_at = datetime.now(timezone.utc)
    resume.raw_text = None
    resume.parsed_data = None
    resume.contact_info = None

    file_path = Path(resume.file_path)
    if file_path.exists():
        file_path.unlink()

    await db.commit()
    await log_action(db, "delete_resume", "resume", resume_id, user.id,
                     {"erasure": "PII and file removed"})
