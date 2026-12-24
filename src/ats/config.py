"""Application configuration."""

import os
from pathlib import Path
from pydantic_settings import BaseSettings

_IS_VERCEL = bool(os.environ.get("VERCEL"))


class Settings(BaseSettings):
    app_name: str = "Agentic ATS"
    app_version: str = "1.0.0"
    debug: bool = False

    database_url: str = (
        "sqlite+aiosqlite:////tmp/ats.db" if _IS_VERCEL else "sqlite+aiosqlite:///./data/ats.db"
    )
    secret_key: str = "change-me-in-production-use-a-real-secret-key"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    openai_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    reranker_model: str = "gpt-4.1-mini"
    judge_model: str = "gpt-4.1-mini"

    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    retrieval_top_k: int = 50
    rerank_top_k: int = 20
    rrf_k: int = 60

    max_agents_iterations: int = 10
    agent_timeout_seconds: int = 120

    upload_dir: Path = Path("/tmp/ats/uploads") if _IS_VERCEL else Path("data/uploads")
    index_dir: Path = Path("/tmp/ats/indices") if _IS_VERCEL else Path("data/indices")

    model_config = {"env_prefix": "ATS_", "env_file": ".env"}


settings = Settings()
