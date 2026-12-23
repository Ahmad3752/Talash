"""LLM extraction of structured candidate data from CV text."""

import json
import logging
import re
from functools import lru_cache
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, BeforeValidator, Field

from .llm_client import litellm_chat, openrouter_model, strip_code_fences

logger = logging.getLogger(__name__)

_NULL_STRINGS = {
    "n/a", "na", "none", "null", "not mentioned", "not available",
    "not applicable", "", "-", "present", "current",
}
_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


# ============================================================================
# Extraction schema
# ============================================================================

def _is_null(value, *extra: str) -> bool:
    return value is None or str(value).strip().lower() in {"n/a", "na", "none", "null", "", *extra}


def _parse_year(value) -> int | None:
    if _is_null(value):
        return None
    match = re.search(r"\b(19|20)\d{2}\b", str(value))
    return int(match.group()) if match else None


def _parse_number(value) -> float | None:
    """'3.5/4.0' -> 3.5, '81%' -> 81.0."""
    if _is_null(value):
        return None
    try:
        return float(str(value).split("/")[0].replace("%", "").strip())
    except ValueError:
        return None


def _parse_date(v) -> str | None:
    """Normalize to YYYY-MM, or YYYY when there is no month. Ongoing means None."""
    if _is_null(v, "present", "current", "till date", "to date"):
        return None
    v = str(v).strip()
    if re.match(r"^\d{4}-\d{1,2}$", v):
        parts = v.split("-")
        return f"{parts[0]}-{int(parts[1]):02d}"
    match = re.search(
        r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s,.\-]+(\d{4})",
        v.lower()
    )
    if match:
        return f"{match.group(2)}-{_MONTHS[match.group(1)[:3]]:02d}"
    match = re.search(
        r"(\d{4})[\s,.\-]+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*",
        v.lower()
    )
    if match:
        return f"{match.group(1)}-{_MONTHS[match.group(2)[:3]]:02d}"
    match = re.search(r"\b(19|20)\d{2}\b", v)
    if match:
        return match.group()
    return None


Year = Annotated[Optional[int], BeforeValidator(_parse_year)]
Number = Annotated[Optional[float], BeforeValidator(_parse_number)]
MonthDate = Annotated[Optional[str], BeforeValidator(_parse_date)]


class PersonalInfo(BaseModel):
    name:  Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None


class DegreeRecord(BaseModel):
    degree:      Optional[str] = None
    field:       Optional[str] = None
    institution: Optional[str] = None
    start_year:  Year          = None
    end_year:    Year          = None
    cgpa:        Number        = None
    cgpa_scale:  Number        = None
    percentage:  Number        = None
    board:       Optional[str] = None


class ExperienceRecord(BaseModel):
    company:         Optional[str] = None
    role:            Optional[str] = None
    employment_type: Optional[str] = None
    start_date:      MonthDate     = None
    end_date:        MonthDate     = None
    description:     Optional[str] = None


class Publication(BaseModel):
    type:            Literal["journal","conference"] = "journal"
    title:           Optional[str]   = None
    venue:           Optional[str]   = None
    issn:            Optional[str]   = None
    year:            Year            = None
    authors:         List[str]       = Field(default_factory=list)
    authorship_role: Optional[Literal[
        "first","corresponding","first_and_corresponding","co_author"
    ]] = None
    wos_indexed:     Optional[bool]  = None
    scopus_indexed:  Optional[bool]  = None
    quartile:        Optional[Literal["Q1","Q2","Q3","Q4"]] = None
    impact_factor:   Optional[float] = None
    core_rank:       Optional[str]   = None
    indexed_in:      Optional[str]   = None


class Book(BaseModel):
    title:           Optional[str] = None
    authors:         List[str]     = Field(default_factory=list)
    isbn:            Optional[str] = None
    publisher:       Optional[str] = None
    year:            Year          = None
    url:             Optional[str] = None
    authorship_role: Optional[Literal["sole","lead","co_author","contributing"]] = None


class Patent(BaseModel):
    patent_number:    Optional[str] = None
    title:            Optional[str] = None
    year:             Year          = None
    inventors:        List[str]     = Field(default_factory=list)
    country:          Optional[str] = None
    verification_url: Optional[str] = None


class SupervisionRecord(BaseModel):
    student_name:    Optional[str] = None
    level:           Optional[Literal["MS","PhD"]] = None
    role:            Optional[Literal["main","co_supervisor"]] = None
    graduation_year: Year          = None


class CVExtraction(BaseModel):
    personal_info:       PersonalInfo            = Field(default_factory=PersonalInfo)
    education:           List[DegreeRecord]      = Field(default_factory=list)
    experience:          List[ExperienceRecord]  = Field(default_factory=list)
    skills:              List[str]               = Field(default_factory=list)
    publications:        List[Publication]       = Field(default_factory=list)
    books:               List[Book]              = Field(default_factory=list)
    patents:             List[Patent]            = Field(default_factory=list)
    supervised_students: List[SupervisionRecord] = Field(default_factory=list)


# ============================================================================
# Prompts
# ============================================================================

EXTRACTION_PROMPT = """
You are a CV data extraction assistant. Extract structured information from the CV text below.
Return a JSON object that EXACTLY matches this schema. Use these EXACT field names.

SCHEMA:
{{
  "personal_info": {{
    "name": string or null,
    "email": string or null,
    "phone": string or null
  }},
  "education": [
    {{
      "degree": string or null,
      "field": string or null,
      "institution": string or null,
      "start_year": integer or null,
      "end_year": integer or null,
      "cgpa": float or null,
      "cgpa_scale": float or null,
      "percentage": float or null,
      "board": string or null
    }}
  ],
  "experience": [
    {{
      "company": string or null,
      "role": string or null,
      "employment_type": string or null,
      "start_date": string or null,
      "end_date": string or null,
      "description": string or null
    }}
  ],
  "skills": [string],
  "publications": [
    {{
      "type": "journal" or "conference",
      "title": string or null,
      "venue": string or null,
      "issn": string or null,
      "year": integer or null,
      "authors": [string],
      "authorship_role": "first" or "corresponding" or "first_and_corresponding" or "co_author" or null,
      "wos_indexed": boolean or null,
      "scopus_indexed": boolean or null,
      "quartile": "Q1" or "Q2" or "Q3" or "Q4" or null,
      "impact_factor": float or null,
      "core_rank": string or null,
      "indexed_in": string or null
    }}
  ],
  "books": [
    {{
      "title": string or null,
      "authors": [string],
      "isbn": string or null,
      "publisher": string or null,
      "year": integer or null,
      "url": string or null,
      "authorship_role": "sole" or "lead" or "co_author" or "contributing" or null
    }}
  ],
  "patents": [
    {{
      "patent_number": string or null,
      "title": string or null,
      "year": integer or null,
      "inventors": [string],
      "country": string or null,
      "verification_url": string or null
    }}
  ],
  "supervised_students": [
    {{
      "student_name": string or null,
      "level": "MS" or "PhD" or null,
      "role": "main" or "co_supervisor" or null,
      "graduation_year": integer or null
    }}
  ]
}}

STRICT RULES:
- Use null for every missing/unknown field — NEVER use "N/A", "Present", ""
- SSC and HSSC go inside "education" with degree="SSC" or degree="HSSC"
- ALL publications (journals + conferences) go in the single "publications" list
- Dates MUST be "YYYY-MM": convert "Sep-2017" → "2017-09"
- If end_date is "Present" or "current" use null
- Years must be integers, CGPA must be floats
- Extract ALL entries, never truncate

CV TEXT:
{cv_text}
"""


SKILL_INFERENCE_PROMPT = """
Based ONLY on the job titles and publication titles below, list the most likely
technical and professional skills this person has.

Return ONLY a valid JSON array of strings. No explanation. No markdown. No preamble.
Maximum 12 skills.

Example: ["Python", "Machine Learning", "Research", "Teaching"]

Job titles: {roles}
Publication titles: {pub_titles}
"""


# ============================================================================
# Post-processing
# ============================================================================

def clean_nulls(obj):
    """Turn placeholder strings such as "N/A" into None, and drop them from lists."""
    if isinstance(obj, dict):
        return {k: clean_nulls(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [item for item in map(clean_nulls, obj) if item is not None]
    if isinstance(obj, str) and obj.strip().lower() in _NULL_STRINGS:
        return None
    return obj


def _guess_cgpa_scale(cgpa: float) -> float | None:
    return next((scale for scale in (4.0, 5.0, 10.0, 100.0) if cgpa <= scale), None)


def normalize_education(education_list: list) -> list:
    """Add normalized_percentage to each degree, from its percentage or CGPA."""
    for edu in education_list:
        cgpa  = edu.get("cgpa")
        scale = edu.get("cgpa_scale")
        pct   = edu.get("percentage")
        edu["normalized_percentage"] = None
        if pct is not None:
            edu["normalized_percentage"] = round(float(pct), 2)
        elif cgpa is not None:
            if not scale or scale < cgpa:  # missing or impossible
                scale = edu["cgpa_scale"] = _guess_cgpa_scale(cgpa)
            if scale:
                edu["normalized_percentage"] = round(float(cgpa) / float(scale) * 100, 2)
    return education_list


def _infer_skills(extracted: dict) -> list[str]:
    """Guess skills from job and publication titles when the CV lists none."""
    roles = [e["role"] for e in extracted["experience"] if e.get("role")]
    pub_titles = [p["title"] for p in extracted["publications"] if p.get("title")][:8]
    if not roles and not pub_titles:
        return []

    prompt = SKILL_INFERENCE_PROMPT.format(roles=", ".join(roles), pub_titles="; ".join(pub_titles))
    try:
        inferred = json.loads(strip_code_fences(litellm_chat(prompt).content))
    except (RuntimeError, ValueError) as exc:
        logger.warning("Skill inference failed: %s", type(exc).__name__)
        return []
    return [skill for skill in inferred if isinstance(skill, str)] if isinstance(inferred, list) else []


@lru_cache
def _extraction_model():
    return openrouter_model(max_tokens=7000).with_structured_output(CVExtraction)


def extract_cv(cv_text: str) -> dict:
    """Extract one CV. The result matches CVExtraction, plus `skills_inferred`."""
    result = _extraction_model().invoke(EXTRACTION_PROMPT.format(cv_text=cv_text))
    if result is None:
        raise ValueError("The model returned no structured data")

    extracted = clean_nulls(result.model_dump())
    extracted["education"] = normalize_education(extracted["education"])
    extracted["skills_inferred"] = not extracted["skills"]
    if extracted["skills_inferred"]:
        extracted["skills"] = _infer_skills(extracted)
    return extracted
