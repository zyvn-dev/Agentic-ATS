"""SQLAlchemy ORM models."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    JSON,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def utcnow():
    return datetime.now(timezone.utc)


def new_id():
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=new_id)
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, default="recruiter")  # admin, recruiter, hiring_manager
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    jobs = relationship("Job", back_populates="created_by_user")
    audit_logs = relationship("AuditLog", back_populates="user")
    approvals = relationship("Approval", back_populates="approver")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True, default=new_id)
    title = Column(String, nullable=False)
    department = Column(String)
    description = Column(Text, nullable=False)
    requirements = Column(JSON, default=list)
    must_haves = Column(JSON, default=list)
    nice_to_haves = Column(JSON, default=list)
    location = Column(String)
    salary_range = Column(String)
    status = Column(String, default="open")  # open, closed, draft
    created_by = Column(String, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    created_by_user = relationship("User", back_populates="jobs")
    candidates = relationship("Candidate", back_populates="job")
    ranking_runs = relationship("RankingRun", back_populates="job")


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(String, primary_key=True, default=new_id)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_type = Column(String, nullable=False)  # pdf, docx
    raw_text = Column(Text)
    parsed_data = Column(JSON)
    parse_confidence = Column(Float)
    skills = Column(JSON, default=list)
    experience_years = Column(Float)
    education = Column(JSON, default=list)
    contact_info = Column(JSON)
    sections = Column(JSON, default=list)
    uploaded_at = Column(DateTime, default=utcnow)
    is_deleted = Column(Boolean, default=False)
    deleted_at = Column(DateTime, nullable=True)

    candidates = relationship("Candidate", back_populates="resume")


class Candidate(Base):
    __tablename__ = "candidates"

    id = Column(String, primary_key=True, default=new_id)
    job_id = Column(String, ForeignKey("jobs.id"), nullable=False)
    resume_id = Column(String, ForeignKey("resumes.id"), nullable=False)
    status = Column(String, default="new")  # new, shortlisted, reviewed, rejected, offered
    overall_score = Column(Float)
    subscores = Column(JSON)
    evidence = Column(JSON)
    gaps = Column(JSON)
    explanation = Column(Text)
    model_ids_used = Column(JSON, default=list)
    rank = Column(Integer)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    job = relationship("Job", back_populates="candidates")
    resume = relationship("Resume", back_populates="candidates")
    approvals = relationship("Approval", back_populates="candidate")


class RankingRun(Base):
    __tablename__ = "ranking_runs"

    id = Column(String, primary_key=True, default=new_id)
    job_id = Column(String, ForeignKey("jobs.id"), nullable=False)
    status = Column(String, default="pending")  # pending, running, completed, failed
    config = Column(JSON)
    results = Column(JSON)
    metrics = Column(JSON)
    agent_trace = Column(JSON)
    models_used = Column(JSON, default=list)
    total_candidates = Column(Integer, default=0)
    retrieval_count = Column(Integer, default=0)
    reranked_count = Column(Integer, default=0)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    created_at = Column(DateTime, default=utcnow)
    error_message = Column(Text)

    job = relationship("Job", back_populates="ranking_runs")


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(String, primary_key=True, default=new_id)
    candidate_id = Column(String, ForeignKey("candidates.id"), nullable=False)
    action = Column(String, nullable=False)  # reject, offer, advance
    status = Column(String, default="pending")  # pending, approved, denied
    reason = Column(Text)
    approver_id = Column(String, ForeignKey("users.id"))
    approved_at = Column(DateTime)
    created_at = Column(DateTime, default=utcnow)

    candidate = relationship("Candidate", back_populates="approvals")
    approver = relationship("User", back_populates="approvals")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    action = Column(String, nullable=False)
    resource_type = Column(String, nullable=False)
    resource_id = Column(String)
    details = Column(JSON)
    ip_address = Column(String)
    timestamp = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="audit_logs")
