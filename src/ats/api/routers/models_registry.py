"""Model registry API listing every model used."""

from fastapi import APIRouter

from ats.config import settings
from ats.models.schemas import ModelInfo, ModelRegistryResponse

router = APIRouter(prefix="/models", tags=["models"])

MODEL_REGISTRY: list[ModelInfo] = [
    ModelInfo(
        id="bm25-custom",
        task="sparse_retrieval",
        version="1.0",
        description="Custom BM25 implementation with configurable k1 and b parameters",
        p95_latency_ms=5,
        licence="MIT",
        training_data_summary="N/A (statistical model)",
        known_limits=["No semantic understanding", "Exact term matching only"],
        owner="agentic-ats",
    ),
    ModelInfo(
        id="text-embedding-3-small",
        task="embedding",
        version="2024-01",
        description="OpenAI text embedding model for dense retrieval",
        dimensions=1536,
        p95_latency_ms=50,
        cost_per_1k_tokens=0.00002,
        licence="OpenAI API Terms",
        training_data_summary="Large-scale web and curated text data",
        known_limits=["Max 8191 tokens", "English-centric training"],
        owner="OpenAI",
    ),
    ModelInfo(
        id="gpt-4.1-mini",
        task="reranker",
        version="2025-04",
        description="LLM-based cross-encoder reranker for candidate scoring",
        p95_latency_ms=2100,
        cost_per_1k_tokens=0.0004,
        licence="OpenAI API Terms",
        training_data_summary="Large-scale web, books, and curated instruction data",
        known_limits=[
            "May hallucinate evidence spans",
            "Sensitive to prompt phrasing",
            "Cost increases linearly with candidate count",
        ],
        owner="OpenAI",
        fallback="fallback-keyword-scorer",
    ),
    ModelInfo(
        id="gpt-4.1-mini",
        task="rubric_judge",
        version="2025-04",
        description="LLM judge for decomposed scoring against job rubric",
        p95_latency_ms=2100,
        cost_per_1k_tokens=0.0004,
        licence="OpenAI API Terms",
        training_data_summary="Large-scale web, books, and curated instruction data",
        known_limits=[
            "Scoring inconsistency across runs",
            "Position bias in ranking",
        ],
        owner="OpenAI",
        fallback="fallback-keyword-scorer",
    ),
    ModelInfo(
        id="fallback-keyword-scorer",
        task="reranker_fallback",
        version="1.0",
        description="Keyword matching fallback when LLM reranker is unavailable",
        p95_latency_ms=10,
        licence="MIT",
        training_data_summary="N/A (rule-based)",
        known_limits=["No semantic understanding", "Basic keyword overlap only"],
        owner="agentic-ats",
    ),
    ModelInfo(
        id="rrf-combiner",
        task="fusion",
        version="1.0",
        description="Reciprocal Rank Fusion combiner for merging ranked lists",
        p95_latency_ms=2,
        licence="MIT",
        training_data_summary="N/A (algorithmic)",
        known_limits=["Assumes independent ranked lists"],
        owner="agentic-ats",
    ),
    ModelInfo(
        id="resume-parser-v1",
        task="parsing",
        version="1.0",
        description="Layout-aware resume parser with section detection and skill extraction",
        p95_latency_ms=100,
        licence="MIT",
        training_data_summary="N/A (rule-based with regex patterns)",
        known_limits=[
            "Limited OCR fallback",
            "English language patterns only",
            "May miss non-standard section headings",
        ],
        owner="agentic-ats",
    ),
]


@router.get("/", response_model=ModelRegistryResponse)
async def list_models():
    return ModelRegistryResponse(models=MODEL_REGISTRY)


@router.get("/{model_id}")
async def get_model(model_id: str):
    for model in MODEL_REGISTRY:
        if model.id == model_id:
            return model
    from fastapi import HTTPException
    raise HTTPException(404, f"Model '{model_id}' not found")
