"""Cross-encoder reranker with decomposed scoring and evidence extraction."""

import json
import time
from dataclasses import dataclass, field

from ats.config import settings
from ats.models.schemas import EvidenceSpan, SubScore


SCORING_CRITERIA = [
    {"name": "skills_match", "weight": 0.30, "description": "Technical and soft skills alignment"},
    {"name": "experience_relevance", "weight": 0.25, "description": "Relevant work experience"},
    {"name": "education_fit", "weight": 0.15, "description": "Education and qualifications"},
    {"name": "domain_knowledge", "weight": 0.15, "description": "Industry/domain expertise"},
    {"name": "overall_quality", "weight": 0.15, "description": "Resume quality, achievements, impact"},
]


@dataclass
class RerankResult:
    doc_id: str
    overall_score: float
    subscores: list[SubScore]
    evidence: list[EvidenceSpan]
    gaps: list[str]
    explanation: str
    model_id: str
    latency_ms: float


RERANK_PROMPT = """You are an expert recruiter evaluating a candidate's resume against a job description.

JOB DESCRIPTION:
{job_description}

JOB REQUIREMENTS:
{requirements}

MUST-HAVE REQUIREMENTS:
{must_haves}

CANDIDATE RESUME:
{resume_text}

Evaluate the candidate on each criterion below. For each, provide:
1. A score from 0.0 to 1.0
2. Supporting evidence (direct quotes from the resume)
3. Any gaps or missing qualifications

Criteria:
- skills_match (30%): How well do the candidate's skills match the required skills?
- experience_relevance (25%): How relevant is their work experience?
- education_fit (15%): Does their education meet the requirements?
- domain_knowledge (15%): Do they have relevant industry/domain knowledge?
- overall_quality (15%): Quality of achievements, impact, and presentation?

Also identify which must-have requirements are MET and which are MISSING.

Respond in this exact JSON format:
{{
  "scores": {{
    "skills_match": {{"score": 0.0, "evidence": ["quote1", "quote2"], "gaps": ["gap1"]}},
    "experience_relevance": {{"score": 0.0, "evidence": ["quote1"], "gaps": []}},
    "education_fit": {{"score": 0.0, "evidence": ["quote1"], "gaps": []}},
    "domain_knowledge": {{"score": 0.0, "evidence": ["quote1"], "gaps": []}},
    "overall_quality": {{"score": 0.0, "evidence": ["quote1"], "gaps": []}}
  }},
  "must_haves_met": ["req1"],
  "must_haves_missing": ["req2"],
  "summary": "Brief explanation of overall fit"
}}"""


async def rerank_candidate(
    job_description: str,
    requirements: list[str],
    must_haves: list[str],
    resume_text: str,
    resume_id: str,
    model: str | None = None,
) -> RerankResult:
    model = model or settings.reranker_model
    start_time = time.time()

    prompt = RERANK_PROMPT.format(
        job_description=job_description,
        requirements="\n".join(f"- {r}" for r in requirements),
        must_haves="\n".join(f"- {r}" for r in must_haves) if must_haves else "None specified",
        resume_text=resume_text[:4000],
    )

    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        response = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        result_text = response.choices[0].message.content
        result = json.loads(result_text)
    except Exception:
        result = _generate_fallback_scores(resume_text, requirements, must_haves)

    latency_ms = (time.time() - start_time) * 1000
    return _parse_rerank_result(result, resume_id, resume_text, model, latency_ms)


def _generate_fallback_scores(
    resume_text: str, requirements: list[str], must_haves: list[str]
) -> dict:
    text_lower = resume_text.lower()
    scores = {}
    for criterion in SCORING_CRITERIA:
        name = criterion["name"]
        matched_reqs = [r for r in requirements if any(w in text_lower for w in r.lower().split())]
        base_score = min(len(matched_reqs) / max(len(requirements), 1), 1.0)
        base_score = max(0.1, base_score * 0.6 + 0.2)
        scores[name] = {
            "score": round(base_score, 2),
            "evidence": [f"Keyword match for {len(matched_reqs)} requirements"],
            "gaps": [],
        }

    met = [r for r in must_haves if any(w in text_lower for w in r.lower().split())]
    missing = [r for r in must_haves if r not in met]

    return {
        "scores": scores,
        "must_haves_met": met,
        "must_haves_missing": missing,
        "summary": f"Fallback scoring: matched {len(met)}/{len(must_haves)} must-haves.",
    }


def _parse_rerank_result(
    result: dict,
    resume_id: str,
    resume_text: str,
    model_id: str,
    latency_ms: float,
) -> RerankResult:
    subscores = []
    all_evidence = []
    all_gaps = []

    for criterion in SCORING_CRITERIA:
        name = criterion["name"]
        score_data = result.get("scores", {}).get(name, {})
        raw_score = float(score_data.get("score", 0.0))
        evidence_texts = score_data.get("evidence", [])
        gaps = score_data.get("gaps", [])

        evidence_spans = []
        for ev_text in evidence_texts:
            offset = resume_text.find(ev_text[:50]) if len(ev_text) > 10 else -1
            evidence_spans.append(EvidenceSpan(
                text=ev_text,
                section=name,
                start_offset=max(0, offset),
                end_offset=max(0, offset) + len(ev_text),
            ))

        subscores.append(SubScore(
            criterion=name,
            score=raw_score,
            weight=criterion["weight"],
            evidence=evidence_spans,
            gaps=gaps,
            model_id=model_id,
        ))
        all_evidence.extend(evidence_spans)
        all_gaps.extend(gaps)

    overall = sum(s.score * s.weight for s in subscores)

    must_haves_missing = result.get("must_haves_missing", [])
    if must_haves_missing:
        penalty = min(len(must_haves_missing) * 0.15, 0.4)
        overall = max(0.0, overall - penalty)
        all_gaps.extend([f"MUST-HAVE MISSING: {m}" for m in must_haves_missing])

    return RerankResult(
        doc_id=resume_id,
        overall_score=round(overall, 4),
        subscores=subscores,
        evidence=all_evidence,
        gaps=all_gaps,
        explanation=result.get("summary", ""),
        model_id=model_id,
        latency_ms=latency_ms,
    )


async def batch_rerank(
    job_description: str,
    requirements: list[str],
    must_haves: list[str],
    candidates: list[tuple[str, str]],
    model: str | None = None,
) -> list[RerankResult]:
    import asyncio
    tasks = [
        rerank_candidate(job_description, requirements, must_haves, text, doc_id, model)
        for doc_id, text in candidates
    ]
    results = await asyncio.gather(*tasks)
    results.sort(key=lambda r: r.overall_score, reverse=True)
    return results
