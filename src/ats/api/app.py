"""FastAPI application factory."""

import sys
from contextlib import asynccontextmanager
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse

from ats.config import settings
from ats.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await _seed_demo_user()
    yield


async def _seed_demo_user():
    from sqlalchemy import select
    from ats.database import async_session
    from ats.models.db import User
    from ats.security.auth import hash_password

    async with async_session() as db:
        result = await db.execute(select(User).where(User.email == "admin@ats.local"))
        if not result.scalar_one_or_none():
            user = User(
                email="admin@ats.local",
                hashed_password=hash_password("admin123"),
                full_name="Demo Admin",
                role="admin",
            )
            db.add(user)
            await db.commit()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Advanced Agentic Applicant Tracking System with hybrid retrieval, "
                    "multi-agent orchestration, and evidence-based ranking",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from ats.api.routers import auth, jobs, resumes, ranking, approvals, models_registry, audit
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(jobs.router, prefix="/api/v1")
    app.include_router(resumes.router, prefix="/api/v1")
    app.include_router(ranking.router, prefix="/api/v1")
    app.include_router(approvals.router, prefix="/api/v1")
    app.include_router(models_registry.router, prefix="/api/v1")
    app.include_router(audit.router, prefix="/api/v1")

    static_dir = PROJECT_ROOT / "frontend" / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def root():
        template = PROJECT_ROOT / "frontend" / "templates" / "index.html"
        if template.exists():
            return template.read_text(encoding="utf-8")
        return "<h1>Agentic ATS</h1><p>API docs at <a href='/docs'>/docs</a></p>"

    @app.get("/health")
    async def health():
        return {"status": "healthy", "version": settings.app_version}

    return app


app = create_app()
