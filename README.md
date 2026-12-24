# Agentic ATS - Advanced Applicant Tracking System

An advanced Applicant Tracking System with hybrid retrieval, multi-agent orchestration, and evidence-based ranking.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Recruiter UI                       │
│         (Jobs, Candidates, Evidence, Approvals)      │
├─────────────────────────────────────────────────────┤
│                  FastAPI REST API                     │
│        (Auth, Jobs, Resumes, Ranking, Models)        │
├─────────────────────────────────────────────────────┤
│              Agent Orchestrator                       │
│    ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│    │ Planner  │ │Extractor │ │Retriever │          │
│    └──────────┘ └──────────┘ └──────────┘          │
│    ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│    │ Ranker   │ │  Critic  │ │Compliance│          │
│    └──────────┘ └──────────┘ └──────────┘          │
├─────────────────────────────────────────────────────┤
│           Hybrid Retrieval Engine                    │
│    ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│    │  BM25    │ │  Dense   │ │   RRF    │          │
│    │ (sparse) │ │(vectors) │ │ (fusion) │          │
│    └──────────┘ └──────────┘ └──────────┘          │
├─────────────────────────────────────────────────────┤
│    Resume Parser │ Reranker │ Evaluation │ Security │
└─────────────────────────────────────────────────────┘
```

## Features

### Core Pipeline
- **Resume Parsing**: Layout-aware PDF/DOCX parsing with section detection, skill extraction, confidence scoring, and provenance tracking
- **Hybrid Retrieval**: BM25 sparse retrieval + dense vector embeddings combined via Reciprocal Rank Fusion (RRF)
- **Cross-Encoder Reranking**: LLM-based reranker with decomposed subscores (skills, experience, education, domain, quality)
- **Evidence-Based Explanations**: Every score links to resume spans, every item names its model IDs

### Agent Orchestration
Six specialized agents with an explicit state machine:
1. **Planner** - Decomposes the ranking request into steps
2. **Extractor** - Structures job requirements into search criteria
3. **Retriever** - Executes hybrid retrieval (BM25 + dense + RRF)
4. **Ranker** - Scores candidates with decomposed rubric
5. **Critic** - Validates rankings and checks must-have requirements
6. **Compliance** - Flags sensitive attributes and bias concerns

Features: checkpoints, iteration caps, full traces, model tracking

### Model Registry
Every model is registered at `GET /api/v1/models` with version, task, cost, latency, licence, known limits, and owner.

### Human-in-the-Loop
- Rejection, offer, and advancement require authenticated approval
- Nothing adverse is automatic
- Full audit trail for every action

### Security & Compliance
- JWT authentication with role-based access
- Audit logging for all operations
- PII erasure on resume deletion
- Bias detection and fairness metrics
- Prompt injection test suite

### Evaluation Framework
- Pooled relevance judgements (qrels)
- nDCG@10, MRR, Recall@50 with confidence intervals
- Four ablations: BM25, dense, hybrid, hybrid+rerank
- Paired t-test significance testing
- Fairness slice metrics and adverse impact ratios

## Quick Start

### Install
```bash
pip install -e ".[dev]"
```

### Seed Data
```bash
python data/seed/seed_data.py
```

### Run
```bash
uvicorn ats.api.app:app --host 0.0.0.0 --port 8000 --reload
```

### Demo Credentials
- **Admin**: admin@ats.local / admin123
- **Recruiter**: recruiter@ats.local / recruiter123
- **Hiring Manager**: manager@ats.local / manager123

### Run Tests
```bash
pytest tests/ -v
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/auth/register | Register new user |
| POST | /api/v1/auth/login | Login and get JWT token |
| GET | /api/v1/auth/me | Get current user |
| POST | /api/v1/jobs/ | Create job posting |
| GET | /api/v1/jobs/ | List all jobs |
| GET | /api/v1/jobs/{id} | Get job details |
| POST | /api/v1/resumes/upload | Upload resume (PDF/DOCX/TXT) |
| GET | /api/v1/resumes/ | List resumes |
| DELETE | /api/v1/resumes/{id} | Delete resume (with PII erasure) |
| POST | /api/v1/ranking/run | Start ranking pipeline |
| GET | /api/v1/ranking/candidates/{job_id} | Get ranked candidates |
| GET | /api/v1/ranking/candidate/{id} | Get candidate with evidence |
| GET | /api/v1/ranking/trace/{run_id} | Get agent execution trace |
| POST | /api/v1/approvals/{candidate_id} | Request approval |
| POST | /api/v1/approvals/{id}/approve | Approve action |
| POST | /api/v1/approvals/{id}/deny | Deny action |
| GET | /api/v1/approvals/pending | List pending approvals |
| GET | /api/v1/models/ | Model registry |
| GET | /api/v1/audit/logs | Audit trail |
| GET | /health | Health check |

## Project Structure

```
src/ats/
├── api/                  # FastAPI application
│   ├── app.py           # App factory
│   └── routers/         # API endpoints
├── agents/              # Multi-agent orchestration
│   ├── state_machine.py # Explicit state machine
│   ├── agents.py        # 6 specialized agents
│   └── orchestrator.py  # Pipeline runner
├── parsing/             # Resume parsing
│   └── resume_parser.py # Layout-aware parser
├── retrieval/           # Hybrid retrieval
│   ├── bm25.py         # BM25 sparse retrieval
│   ├── dense.py        # Dense vector retrieval
│   └── hybrid.py       # RRF fusion
├── ranking/             # Reranking engine
│   └── reranker.py     # Cross-encoder with subscores
├── evaluation/          # IR evaluation
│   ├── metrics.py      # nDCG, MRR, ablations
│   └── fairness.py     # Bias and injection tests
├── security/            # Auth and audit
│   ├── auth.py         # JWT authentication
│   └── audit.py        # Audit logging
├── models/              # Data models
│   ├── db.py           # SQLAlchemy ORM
│   └── schemas.py      # Pydantic schemas
├── config.py            # Configuration
└── database.py          # Database setup
```

## Technology Stack

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy, Pydantic
- **Retrieval**: Custom BM25, dense embeddings (OpenAI/fallback), RRF
- **Reranking**: LLM-based cross-encoder (GPT-4.1-mini/fallback)
- **Database**: SQLite (async via aiosqlite)
- **Auth**: JWT with bcrypt password hashing
- **Frontend**: Vanilla JS, CSS (no framework dependency)
- **Testing**: pytest, httpx
