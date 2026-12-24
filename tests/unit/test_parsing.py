"""Tests for resume parsing module."""

import tempfile
from pathlib import Path

import pytest

from ats.parsing.resume_parser import (
    detect_sections,
    extract_contact_info,
    extract_skills,
    estimate_experience_years,
    normalize_skill,
    parse_resume,
    PageInfo,
)


SAMPLE_RESUME = """John Doe
john.doe@email.com | (555) 123-4567 | linkedin.com/in/johndoe

SUMMARY
Experienced Python developer with 5 years of experience in web development
and REST API design. Strong background in cloud infrastructure.

EXPERIENCE
Senior Developer | TechCo | 2020 - Present
- Built microservices with FastAPI
- Managed PostgreSQL databases
- Deployed on AWS with Docker

Developer | StartupABC | 2018 - 2020
- Created REST APIs with Django
- Wrote unit tests with pytest

EDUCATION
B.S. Computer Science | MIT | 2018

SKILLS
Python, FastAPI, Django, PostgreSQL, AWS, Docker, Git, REST APIs
"""


def test_extract_contact_info():
    info = extract_contact_info(SAMPLE_RESUME)
    assert info["email"] == "john.doe@email.com"
    assert "555" in info.get("phone", "")
    assert "name" in info


def test_extract_skills():
    skills = extract_skills(SAMPLE_RESUME)
    assert "python" in skills
    assert "fastapi" in skills
    assert "django" in skills
    assert "postgresql" in skills
    assert "aws" in skills
    assert "docker" in skills


def test_estimate_experience_years():
    years = estimate_experience_years(SAMPLE_RESUME)
    assert years is not None
    assert years >= 4.0


def test_normalize_skill():
    assert normalize_skill("JS") == "javascript"
    assert normalize_skill("TS") == "typescript"
    assert normalize_skill("k8s") == "kubernetes"
    assert normalize_skill("Python") == "python"
    assert normalize_skill("postgres") == "postgresql"


def test_detect_sections():
    pages = [PageInfo(page_num=1, text=SAMPLE_RESUME, start_offset=0)]
    sections = detect_sections(SAMPLE_RESUME, pages)
    section_names = [s.name for s in sections]
    assert "experience" in section_names
    assert "education" in section_names


def test_parse_resume_txt():
    with tempfile.NamedTemporaryFile(suffix=".txt", mode="w", delete=False) as f:
        f.write(SAMPLE_RESUME)
        f.flush()
        result = parse_resume(Path(f.name))

    assert result.raw_text
    assert len(result.sections) >= 3
    assert len(result.skills) >= 4
    assert result.parse_confidence > 0.5
    assert result.provenance["parser_version"] == "1.0.0"
    assert result.contact_info.get("email") == "john.doe@email.com"
