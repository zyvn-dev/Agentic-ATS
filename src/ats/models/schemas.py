"""Pydantic schemas for API request/response models."""

from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: str
    password: str
    full_name: str
    role: str = "recruiter"


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class JobCreate(BaseModel):
    title: str
    department: str | None = None
    description: str
    requirements: list[str] = []
    must_haves: list[str] = []
    nice_to_haves: list[str] = []
    location: str | None = None
    salary_range: str | None = None


class JobResponse(BaseModel):
    id: str
    title: str
    department: str | None
    description: str
    requirements: list
    must_haves: list
    nice_to_haves: list
    location: str | None
    salary_range: str | None
    status: str
    created_by: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ResumeSection(BaseModel):
    name: str
    content: str
    start_offset: int
    end_offset: int
    confidence: float = 1.0
    page: int | None = None


class ParsedResume(BaseModel):
    raw_text: str
    sections: list[ResumeSection]
    skills: list[str]
    experience_years: float | None = None
    education: list[dict]
    contact_info: dict
    parse_confidence: float
    provenance: dict = Field(default_factory=dict)


class ResumeResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    skills: list | None
    experience_years: float | None
    education: list | None
    parse_confidence: float | None
    uploaded_at: datetime

    model_config = {"from_attributes": True}


class EvidenceSpan(BaseModel):
    text: str
    section: str
    start_offset: int
    end_offset: int
    page: int | None = None


class SubScore(BaseModel):
    criterion: str
    score: float
    weight: float
    evidence: list[EvidenceSpan] = []
    gaps: list[str] = []
    model_id: str | None = None


class CandidateResponse(BaseModel):
    id: str
    job_id: str
    resume_id: str
    status: str
    overall_score: float | None
    subscores: list[SubScore] | None = None
    evidence: list[dict] | None = None
    gaps: list[str] | None = None
    explanation: str | None = None
    model_ids_used: list[str] | None = None
    rank: int | None = None
    resume: ResumeResponse | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RankingRunResponse(BaseModel):
    id: str
    job_id: str
    status: str
    total_candidates: int
    retrieval_count: int
    reranked_count: int
    models_used: list[str] | None
    metrics: dict | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    error_message: str | None = None

    model_config = {"from_attributes": True}


class ApprovalRequest(BaseModel):
    action: str  # reject, offer, advance
    reason: str | None = None


class ApprovalResponse(BaseModel):
    id: str
    candidate_id: str
    action: str
    status: str
    reason: str | None
    approver_id: str | None
    approved_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ModelInfo(BaseModel):
    id: str
    task: str
    version: str
    description: str | None = None
    dimensions: int | None = None
    p95_latency_ms: float | None = None
    cost_per_1k_tokens: float | None = None
    licence: str | None = None
    training_data_summary: str | None = None
    known_limits: list[str] | None = None
    owner: str | None = None
    fallback: str | None = None


class ModelRegistryResponse(BaseModel):
    models: list[ModelInfo]


class AgentTrace(BaseModel):
    agent_name: str
    state: str
    iteration: int
    input_summary: str
    output_summary: str
    duration_ms: float
    model_id: str | None = None
    timestamp: datetime


class RankingRequest(BaseModel):
    job_id: str
    config: dict | None = None
