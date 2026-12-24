"""Layout-aware resume parser with provenance tracking and confidence scoring."""

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from docx import Document

from ats.models.schemas import ParsedResume, ResumeSection

SECTION_PATTERNS = [
    (r"(?i)\b(summary|profile|objective|about)\b", "summary"),
    (r"(?i)\b(experience|work\s*history|employment|professional\s*experience)\b", "experience"),
    (r"(?i)\b(education|academic|qualification|degree)\b", "education"),
    (r"(?i)\b(skill|technical\s*skill|competenc|expertise|proficienc)\b", "skills"),
    (r"(?i)\b(project|portfolio)\b", "projects"),
    (r"(?i)\b(certif|license|accreditation)\b", "certifications"),
    (r"(?i)\b(award|honor|achievement)\b", "awards"),
    (r"(?i)\b(publication|research|paper)\b", "publications"),
    (r"(?i)\b(volunteer|community|extracurricular)\b", "volunteer"),
    (r"(?i)\b(reference)\b", "references"),
    (r"(?i)\b(language)\b", "languages"),
    (r"(?i)\b(interest|hobbies)\b", "interests"),
]

SKILL_PATTERNS = [
    r"(?i)\b(python|java|javascript|typescript|c\+\+|c#|ruby|go|rust|scala|kotlin|swift|php|r|matlab)\b",
    r"(?i)\b(react|angular|vue|node\.?js|django|flask|fastapi|spring|express|rails|\.net)\b",
    r"(?i)\b(sql|nosql|postgresql|mysql|mongodb|redis|elasticsearch|dynamodb|cassandra)\b",
    r"(?i)\b(aws|azure|gcp|docker|kubernetes|terraform|ansible|jenkins|ci/cd|github\s*actions)\b",
    r"(?i)\b(machine\s*learning|deep\s*learning|nlp|computer\s*vision|tensorflow|pytorch|scikit-learn)\b",
    r"(?i)\b(agile|scrum|kanban|jira|confluence|git|svn)\b",
    r"(?i)\b(rest\s*api|graphql|grpc|microservices|serverless|event-driven)\b",
    r"(?i)\b(html|css|sass|webpack|vite|tailwind|bootstrap)\b",
    r"(?i)\b(linux|unix|bash|powershell|windows\s*server)\b",
    r"(?i)\b(data\s*engineer|data\s*scien|etl|airflow|spark|hadoop|kafka|dbt)\b",
    r"(?i)\b(figma|sketch|adobe|photoshop|illustrator|ui/ux)\b",
    r"(?i)\b(excel|tableau|power\s*bi|looker|data\s*viz)\b",
    r"(?i)\b(pmp|certified|cpa|cfa|six\s*sigma|lean)\b",
]

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_PATTERN = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")
LINKEDIN_PATTERN = re.compile(r"(?:linkedin\.com/in/|linkedin:\s*)([a-zA-Z0-9_-]+)", re.I)
YEAR_RANGE = re.compile(r"(20\d{2}|19\d{2})\s*[-–—]\s*(20\d{2}|19\d{2}|present|current)", re.I)

DEGREE_PATTERNS = [
    re.compile(r"(?i)\b(ph\.?d|doctorate|doctor of philosophy)\b"),
    re.compile(r"(?i)\b(m\.?s\.?|m\.?a\.?|master|mba|m\.?eng|m\.?sc)\b"),
    re.compile(r"(?i)\b(b\.?s\.?|b\.?a\.?|bachelor|b\.?eng|b\.?sc|b\.?tech)\b"),
    re.compile(r"(?i)\b(associate|diploma|certificate|a\.?s\.?|a\.?a\.?)\b"),
]


@dataclass
class PageInfo:
    page_num: int
    text: str
    start_offset: int


def extract_text_from_pdf(file_path: Path) -> tuple[str, list[PageInfo]]:
    reader = PdfReader(str(file_path))
    pages = []
    full_text = ""
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        pages.append(PageInfo(page_num=i + 1, text=text, start_offset=len(full_text)))
        full_text += text + "\n"
    return full_text.strip(), pages


def extract_text_from_docx(file_path: Path) -> tuple[str, list[PageInfo]]:
    doc = Document(str(file_path))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    pages = [PageInfo(page_num=1, text=full_text, start_offset=0)]
    return full_text.strip(), pages


def find_page_for_offset(pages: list[PageInfo], offset: int) -> int | None:
    for i in range(len(pages) - 1, -1, -1):
        if offset >= pages[i].start_offset:
            return pages[i].page_num
    return None


def detect_sections(text: str, pages: list[PageInfo]) -> list[ResumeSection]:
    lines = text.split("\n")
    sections: list[ResumeSection] = []
    current_section_name = "header"
    current_start = 0
    current_lines: list[str] = []

    for line in lines:
        line_stripped = line.strip()
        if not line_stripped:
            current_lines.append(line)
            continue

        matched_section = None
        is_heading = (
            len(line_stripped) < 60
            and (line_stripped.isupper() or line_stripped.endswith(":") or not any(c == "." for c in line_stripped))
        )

        if is_heading:
            for pattern, name in SECTION_PATTERNS:
                if re.search(pattern, line_stripped):
                    matched_section = name
                    break

        if matched_section and current_lines:
            content = "\n".join(current_lines).strip()
            if content:
                end_offset = current_start + len(content)
                sections.append(ResumeSection(
                    name=current_section_name,
                    content=content,
                    start_offset=current_start,
                    end_offset=end_offset,
                    page=find_page_for_offset(pages, current_start),
                    confidence=0.85 if current_section_name == "header" else 0.90,
                ))
            current_section_name = matched_section
            current_start = text.find(line_stripped, current_start)
            current_lines = [line]
        else:
            current_lines.append(line)

    if current_lines:
        content = "\n".join(current_lines).strip()
        if content:
            end_offset = current_start + len(content)
            sections.append(ResumeSection(
                name=current_section_name,
                content=content,
                start_offset=current_start,
                end_offset=end_offset,
                page=find_page_for_offset(pages, current_start),
                confidence=0.90,
            ))

    return sections


def extract_skills(text: str) -> list[str]:
    skills = set()
    for pattern in SKILL_PATTERNS:
        for match in re.finditer(pattern, text):
            skill = match.group(0).strip()
            skills.add(skill.lower())
    return sorted(skills)


def extract_contact_info(text: str) -> dict:
    contact = {}
    emails = EMAIL_PATTERN.findall(text)
    if emails:
        contact["email"] = emails[0]
    phones = PHONE_PATTERN.findall(text)
    if phones:
        contact["phone"] = phones[0]
    linkedin = LINKEDIN_PATTERN.search(text)
    if linkedin:
        contact["linkedin"] = linkedin.group(0)

    lines = text.split("\n")
    if lines:
        first_non_empty = next((l.strip() for l in lines if l.strip()), "")
        if first_non_empty and not EMAIL_PATTERN.match(first_non_empty):
            contact["name"] = first_non_empty

    return contact


def extract_education(sections: list[ResumeSection]) -> list[dict]:
    education = []
    edu_sections = [s for s in sections if s.name == "education"]
    for section in edu_sections:
        for degree_pat in DEGREE_PATTERNS:
            for match in degree_pat.finditer(section.content):
                entry = {
                    "degree": match.group(0),
                    "text": section.content[max(0, match.start() - 50):match.end() + 100].strip(),
                    "source_offset": section.start_offset + match.start(),
                }
                education.append(entry)
    return education


def estimate_experience_years(text: str) -> float | None:
    ranges = YEAR_RANGE.findall(text)
    if not ranges:
        return None
    import datetime
    current_year = datetime.datetime.now().year
    total_years = 0.0
    for start_str, end_str in ranges:
        start = int(start_str)
        end = current_year if end_str.lower() in ("present", "current") else int(end_str)
        if 1970 <= start <= current_year and start <= end <= current_year + 1:
            total_years += end - start
    return round(total_years, 1) if total_years > 0 else None


def compute_parse_confidence(sections: list[ResumeSection], text: str) -> float:
    score = 0.5
    section_names = {s.name for s in sections}
    if "experience" in section_names:
        score += 0.15
    if "education" in section_names:
        score += 0.1
    if "skills" in section_names:
        score += 0.1
    if len(sections) >= 3:
        score += 0.1
    if len(text) > 200:
        score += 0.05
    return min(score, 1.0)


def parse_resume(file_path: Path) -> ParsedResume:
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        text, pages = extract_text_from_pdf(file_path)
    elif suffix in (".docx", ".doc"):
        text, pages = extract_text_from_docx(file_path)
    else:
        text = file_path.read_text(errors="replace")
        pages = [PageInfo(page_num=1, text=text, start_offset=0)]

    sections = detect_sections(text, pages)
    skills = extract_skills(text)
    contact = extract_contact_info(text)
    education = extract_education(sections)
    experience_years = estimate_experience_years(text)
    confidence = compute_parse_confidence(sections, text)

    provenance = {
        "file": str(file_path.name),
        "file_type": suffix.lstrip("."),
        "pages": len(pages),
        "total_chars": len(text),
        "sections_found": len(sections),
        "parser_version": "1.0.0",
    }

    return ParsedResume(
        raw_text=text,
        sections=sections,
        skills=skills,
        experience_years=experience_years,
        education=education,
        contact_info=contact,
        parse_confidence=confidence,
        provenance=provenance,
    )


def normalize_skill(skill: str) -> str:
    aliases = {
        "js": "javascript",
        "ts": "typescript",
        "py": "python",
        "node": "node.js",
        "nodejs": "node.js",
        "react.js": "react",
        "reactjs": "react",
        "vue.js": "vue",
        "vuejs": "vue",
        "angular.js": "angular",
        "angularjs": "angular",
        "postgres": "postgresql",
        "k8s": "kubernetes",
        "tf": "terraform",
        "ml": "machine learning",
        "dl": "deep learning",
        "ai": "artificial intelligence",
        "ci/cd": "ci/cd",
        "aws": "aws",
        "gcp": "gcp",
        "azure": "azure",
    }
    lower = skill.lower().strip()
    return aliases.get(lower, lower)
