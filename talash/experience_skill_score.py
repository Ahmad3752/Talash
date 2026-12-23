"""Module 3.8 (professional experience) and module 3.9 (skill alignment) scoring."""

import json
import logging
import re
from datetime import date, datetime

from pydantic import BaseModel, Field

from .db_models import ProfessionalExperienceScore, SkillAlignmentScore
from .llm_client import litellm_chat, parse_json_object
from .score_storage import replace_scores

logger = logging.getLogger(__name__)

#  Scoring weights 
# Module 3.8  Professional Experience            60 pts
#    Timeline Consistency                      20 pts
#        gap_detection          8
#        overlap_analysis       6
#        gap_justification      6
#    Career Progression                        25 pts
#        role_seniority        10
#        tenure_consistency     8
#        domain_continuity      7
#    Data Quality Bonus                        15 pts
#
# Module 3.9  Skill Alignment                    40 pts
#    Skill-to-Experience                       18 pts
#    Skill-to-Publication                      12 pts
#    Skill Consistency                         10 pts
#
# NOTE: Module 3.9 is skipped when ALL skills are inferred.
#       In that case the 3.8 raw score is rescaled to /100.
# 

WEIGHTS = {
    # 3.8 Timeline
    "gap_detection":      8,
    "overlap_analysis":   6,
    "gap_justification":  6,
    # 3.8 Career
    "role_seniority":    10,
    "tenure_consistency": 8,
    "domain_continuity":  7,
    # 3.8 Data bonus
    "data_quality":      15,
    # 3.9 Skill
    "skill_experience":  18,
    "skill_publication": 12,
    "skill_consistency": 10,
}

MAX_38 = 60
MAX_39 = 40

SENIORITY_MAP = {
    # intern / student
    "intern": 1, "trainee": 1, "student": 1,
    # junior
    "junior": 2, "jr": 2, "entry": 2, "graduate": 2,
    # mid-level
    "engineer": 3, "developer": 3, "programmer": 3, "analyst": 3,
    "officer": 3, "coordinator": 3, "lecturer": 3,
    "support": 3, "executive": 3, "specialist": 3,
    # senior
    "senior": 4, "sr": 4, "lead": 4, "principal": 4,
    "head": 4, "assistant professor": 4,
    # management
    "manager": 5, "director": 5, "associate professor": 5,
    "program": 5, "superintendent": 5,
    # executive
    "professor": 6, "vp": 6, "vice president": 6,
    "cto": 6, "ceo": 6, "chief": 6, "partner": 6,
}

# Short keywords that also occur inside unrelated words, such as "cto" in "instructor".
_WHOLE_WORD_KEYWORDS = {
    "intern":  re.compile(r"\bintern(?:ship|ee)?s?\b"),
    "program": re.compile(r"\bprogram(?:me)?s?\b"),
    "jr":      re.compile(r"\bjr\b"),
    "sr":      re.compile(r"\bsr\b"),
    "vp":      re.compile(r"\b[se]?vp\b"),
    "cto":     re.compile(r"\bcto\b"),
    "ceo":     re.compile(r"\bceo\b"),
}

ACADEMIC_KEYWORDS = {
    "engineering", "computer", "electrical", "software", "technology",
    "science", "it", "information", "networks", "systems", "data",
    "ai", "ml", "research",
}

# ============================================================
# UTILITIES
# ============================================================

def _today() -> date:
    return date.today()


def _to_date(val):
    """Normalize a date string or date/datetime to a date object. Missing means today."""
    if val is None:
        return _today()
    if isinstance(val, date):
        return val if not isinstance(val, datetime) else val.date()
    if isinstance(val, str):
        val = val.strip()
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                return datetime.strptime(val, fmt).date()
            except ValueError:
                continue
    return _today()


def _months(start, end):
    """Positive month difference between two date objects."""
    d1 = _to_date(start)
    d2 = _to_date(end)
    diff = (d2.year - d1.year) * 12 + (d2.month - d1.month)
    return max(0, diff)


# ============================================================
# Timeline Analysis  (Module 3.8  sub-component i)
# ============================================================

def _overlaps(s1, e1, s2, e2):
    """Return overlap in months between two date ranges, or 0."""
    a = max(_to_date(s1), _to_date(s2))
    b = min(_to_date(e1), _to_date(e2))
    return max(0, _months(a, b))


def _job_label(job: dict) -> str:
    return f"{job.get('role') or '?'} @ {job.get('company') or '?'}"


def _education_period(edu: dict) -> tuple[date, date] | None:
    """Start and end of a degree, assuming 4 years if one end is missing."""
    start, end = edu.get("start_year"), edu.get("end_year")
    if not start and not end:
        return None
    start = start or end - 4
    end = end or start + 4
    return date(start, 1, 1), date(end, 12, 31)


def analyse_timeline(experience: list, education: list) -> dict:
    exp_sorted = sorted(
        experience,
        key=lambda x: _to_date(x.get("start_date")),
    )

    gaps = []
    job_overlaps = []
    edu_overlaps = []
    flags = []

    dated_education = [(edu, period) for edu in education if (period := _education_period(edu))]

    #  Gap detection: from the latest end so far, so a job that started earlier
    #  but ran longer still covers the time between two shorter ones.
    cur = exp_sorted[0] if exp_sorted else None
    for nxt in exp_sorted[1:]:
        end   = _to_date(cur.get("end_date"))
        start = _to_date(nxt.get("start_date"))
        gap_m = _months(end, start)
        if gap_m >= 2:
            justified = any(
                _overlaps(end, start, edu_s, edu_e) > 0 for _, (edu_s, edu_e) in dated_education
            )
            gaps.append({
                "period":      f"{end.strftime('%Y-%m')}  {start.strftime('%Y-%m')}",
                "months":      gap_m,
                "preceded_by": _job_label(cur),
                "followed_by": _job_label(nxt),
                "justified":   justified,
            })
            if not justified and gap_m > 12:
                flags.append(
                    f"MAJOR GAP ({gap_m}m): {end.strftime('%Y-%m')}  "
                    f"{start.strftime('%Y-%m')}  unexplained"
                )
            elif not justified and gap_m > 6:
                flags.append(
                    f"SIGNIFICANT GAP ({gap_m}m): {end.strftime('%Y-%m')}  "
                    f"{start.strftime('%Y-%m')}"
                )
        if _to_date(nxt.get("end_date")) >= end:
            cur = nxt

    #  Job-to-job overlap detection 
    for i in range(len(exp_sorted)):
        for j in range(i + 1, len(exp_sorted)):
            a = exp_sorted[i]
            b = exp_sorted[j]
            ov = _overlaps(
                a.get("start_date"), a.get("end_date"),
                b.get("start_date"), b.get("end_date"),
            )
            if ov > 0:
                et_a = (a.get("employment_type") or "").lower()
                et_b = (b.get("employment_type") or "").lower()
                part_time = any(k in et_a + et_b for k in
                                ["part", "consult", "freelance", "contract", "visiting"])
                concern = "reasonable" if (ov <= 2 or part_time) else "review_needed"
                if ov > 6 and not part_time:
                    concern = "concerning"
                job_overlaps.append({
                    "job_a":         _job_label(a),
                    "job_b":         _job_label(b),
                    "months":        ov,
                    "concern_level": concern,
                })
                if concern == "concerning":
                    flags.append(
                        f"JOB OVERLAP ({ov}m): '{a.get('role') or '?'}' and '{b.get('role') or '?'}'  full-time?"
                    )

    #  Education vs Employment overlap 
    for edu, (edu_s, edu_e) in dated_education:
        for job in exp_sorted:
            ov = _overlaps(
                job.get("start_date"), job.get("end_date"),
                edu_s, edu_e,
            )
            if ov > 0:
                et = (job.get("employment_type") or "").lower()
                academic_role = any(k in (job.get("role") or "").lower()
                                    for k in ["research", "assistant", "lecturer",
                                              "teach", "tutor", "professor"])
                part_time = any(k in et for k in ["part", "research", "teaching"])
                concern = "reasonable" if (part_time or academic_role) else "review_needed"
                edu_overlaps.append({
                    "edu":   f"{edu.get('degree') or '?'} @ {edu.get('institution') or '?'} (end {edu_e.year})",
                    "job":   _job_label(job),
                    "months": ov,
                    "concern_level": concern,
                })

    return {
        "gaps":         gaps,
        "job_overlaps": job_overlaps,
        "edu_overlaps": edu_overlaps,
        "flags":        flags,
    }


# ============================================================
# Career Progression  (Module 3.8  sub-component ii)
# ============================================================

def _job_seniority(role: str) -> int:
    """Map a job title to a 1-6 seniority integer."""
    if not role:
        return 2
    r = role.lower()
    for key, lvl in sorted(SENIORITY_MAP.items(), key=lambda x: -len(x[0])):
        pattern = _WHOLE_WORD_KEYWORDS.get(key)
        if pattern.search(r) if pattern else key in r:
            return lvl
    return 2  # default: mid-level unknown


def analyse_career(experience: list) -> dict:
    if not experience:
        return {
            "seniority_trajectory": [],
            "seniority_trend": "flat",
            "avg_tenure_months": 0,
            "domain_continuity": "weak",
            "total_experience_months": 0,
            "notes": ["No experience records found."],
        }

    exp_sorted = sorted(experience, key=lambda x: _to_date(x.get("start_date")))
    trajectory = []
    domains    = []
    tenures    = []
    notes      = []

    for job in exp_sorted:
        start   = _to_date(job.get("start_date"))
        end     = _to_date(job.get("end_date"))
        tenure  = _months(start, end)
        tenures.append(tenure)
        seniority = _job_seniority(job.get("role", ""))
        trajectory.append({
            "role":            job.get("role") or "?",
            "company":         job.get("company") or "?",
            "seniority_level": seniority,
            "months":          tenure,
        })
        role_words = set((job.get("role") or "").lower().split())
        comp_words = set((job.get("company") or "").lower().split())
        combined   = role_words | comp_words
        if combined & ACADEMIC_KEYWORDS:
            domains.append("academic_tech")
        else:
            domains.append("other")

    #  Seniority trend 
    levels = [t["seniority_level"] for t in trajectory]
    if len(levels) >= 2:
        delta = levels[-1] - levels[0]
        if delta >= 2:
            trend = "rising"
        elif delta >= 0:
            trend = "flat"
        else:
            trend = "declining"
            notes.append("Seniority appears to decline  verify role titles.")
    else:
        trend = "flat"

    #  Tenure note 
    avg_tenure = sum(tenures) / len(tenures) if tenures else 0
    if avg_tenure < 12:
        notes.append(f"Short average tenure ({avg_tenure:.0f}m)  possible job-hopping.")
    elif avg_tenure >= 48:
        notes.append(f"Long average tenure ({avg_tenure:.0f}m)  good stability.")

    #  Domain continuity 
    unique_domains = set(domains)
    if len(unique_domains) == 1:
        domain_cont = "strong"
    elif len(unique_domains) <= 2:
        domain_cont = "moderate"
    else:
        domain_cont = "weak"

    total_months = sum(tenures)

    return {
        "seniority_trajectory":    trajectory,
        "seniority_trend":         trend,
        "avg_tenure_months":       round(avg_tenure, 1),
        "domain_continuity":       domain_cont,
        "total_experience_months": total_months,
        "notes":                   notes,
    }


# ============================================================
# Skill Alignment  (Module 3.9)  LLM-Powered
# ============================================================

#  Pydantic Structured Output Schema 

class SkillDetail(BaseModel):
    skill: str = Field(
        description="The skill name exactly as listed by the candidate"
    )
    evidence_strength: str = Field(
        description="One of: STRONG, PARTIAL, WEAK, UNSUPPORTED"
    )
    exp_evidence: str = Field(
        description="What experience evidence was found, or 'None found'"
    )
    pub_evidence: str = Field(
        description="What publication evidence was found, or 'None found'"
    )
    exp_match_count: int = Field(
        description="Number of experience entries that support this skill (0 if none)"
    )
    pub_match_count: int = Field(
        description="Number of publications that support this skill (0 if none)"
    )
    source_diversity: int = Field(
        description="Score 0-3: 0=no evidence, 1=publications only, 2=experience only, 3=both sources"
    )
    reasoning: str = Field(
        description="1-2 sentence explanation of the evidence strength assigned"
    )


class SkillScores(BaseModel):
    skill_experience: float = Field(
        description="Score 0-18: how well skills are backed by experience entries"
    )
    skill_publication: float = Field(
        description="Score 0-12: how well skills are backed by publications"
    )
    skill_consistency: float = Field(
        description="Score 0-10: consistency and diversity of evidence across all skills"
    )


class SkillScoreReasons(BaseModel):
    skill_experience: str = Field(
        description="1-2 sentence reason explaining the skill_experience score given"
    )
    skill_publication: str = Field(
        description="1-2 sentence reason explaining the skill_publication score given"
    )
    skill_consistency: str = Field(
        description="1-2 sentence reason explaining the skill_consistency score given"
    )


class SkillAlignmentResult(BaseModel):
    skill_details: list[SkillDetail] = Field(
        description="One entry per explicit skill  ALL skills evaluated in a single pass"
    )
    scores: SkillScores
    score_reasons: SkillScoreReasons


def _skills_not_scored(reason: str) -> dict:
    return {
        "applicable": False,
        "reason": reason,
        "skill_details": [],
        "strong_count": 0, "partial_count": 0,
        "weak_count": 0, "unsupported_count": 0,
    }


def analyse_skills(
    skills: list,
    experience: list,
    publications: list,
) -> dict:
    """
    LLM-powered skill alignment (Module 3.9).
    One structured LLM call evaluates ALL explicit skills at once.

    Returns
    -------
    {
      "applicable": bool,
      "failed":     True,   # only when the LLM call failed
      "reason":     str,
      "skill_details": [ { skill, evidence_strength, exp_match_count,
                           pub_match_count, source_diversity, reasoning,
                           exp_evidence, pub_evidence } ],
      "strong_count":      int,
      "partial_count":     int,
      "weak_count":        int,
      "unsupported_count": int,
      "llm_scores":        { skill_experience, skill_publication, skill_consistency },
      "llm_score_reasons": { skill_experience, skill_publication, skill_consistency },
    }
    """
    #  Guard: no skills 
    if not skills:
        return _skills_not_scored("No skills listed in CV.")

    #  Guard: all inferred  skip module 
    all_inferred = all(s.get("inferred", False) for s in skills)
    if all_inferred:
        return _skills_not_scored(
            "All skills are LLM-inferred (inferred=True). "
            "Module 3.9 not scored  explicit skill claims required."
        )

    explicit_skills = [s for s in skills if not s.get("inferred", False)]

    #  Build prompt 
    skills_list = "\n".join(f"- {s['skill_name']}" for s in explicit_skills)

    exp_text = ""
    for i, job in enumerate(experience, 1):
        exp_text += (
            f"\n[EXP {i}]"
            f" Role: {job.get('role', 'N/A')} |"
            f" Company: {job.get('company', 'N/A')}\n"
            f"  Description: {job.get('description') or 'No description provided.'}\n"
        )

    pub_text = ""
    for i, pub in enumerate(publications, 1):
        venue = (
            pub.get("journal_name")
            or pub.get("conference_name")
            or pub.get("venue")
            or "N/A"
        )
        pub_text += (
            f"\n[PUB {i}]"
            f" Title: {pub.get('title', 'N/A')} |"
            f" Venue: {venue}\n"
        )

    prompt = f"""You are an expert CV evaluator assessing skill evidence for a job application.

Evaluate how well each listed skill is supported by the candidate's experience
and publications. Be SEMANTIC  do not just match keywords literally.

Examples of semantic matching:
   "PyTorch"     also supported by "neural network training", "deep learning framework", "model implementation"
   "Docker"      also supported by "containerization", "deployment pipeline", "DevOps"
   "FastAPI"     also supported by "REST API", "backend service", "Python web framework"
   "LangChain"   also supported by "LLM orchestration", "AI pipeline", "RAG system"
   "spaCy"       also supported by "NLP pipeline", "named entity recognition", "text processing"


SKILLS TO EVALUATE  (evaluate ALL of them  one entry per skill)

{skills_list}


EXPERIENCE RECORDS

{exp_text if exp_text.strip() else "No experience records provided."}


PUBLICATIONS

{pub_text if pub_text.strip() else "No publications provided."}


EVIDENCE STRENGTH RULES

STRONG       skill evidenced in 2+ experience entries AND at least 1 publication
PARTIAL      skill evidenced in experience entries OR in publications with reasonable depth
WEAK         single indirect mention or loosely related context found
UNSUPPORTED  no meaningful link found in any experience or publication

FIELD RULES
  exp_match_count  : count of [EXP N] entries that support this skill
  pub_match_count  : count of [PUB N] entries that support this skill
  source_diversity : 0 = no evidence | 1 = publications only | 2 = experience only | 3 = both


SCORING RULES  (assign holistically across ALL skills)

  skill_experience  018 : proportion + quality of skills backed by experience
  skill_publication 012 : proportion + quality of skills backed by publications
  skill_consistency 010 : average source diversity and consistency across all skills

REQUIRED JSON OUTPUT (return ONLY valid JSON, no markdown, no preamble):
{{
  "skill_details": [
    {{
      "skill": "skill name",
      "evidence_strength": "STRONG|PARTIAL|WEAK|UNSUPPORTED",
      "exp_match_count": <int>,
      "pub_match_count": <int>,
      "source_diversity": <0-3>,
      "exp_evidence": "description or 'None found'",
      "pub_evidence": "description or 'None found'",
      "reasoning": "explanation"
    }}
  ],
  "scores": {{
    "skill_experience": <0-18>,
    "skill_publication": <0-12>,
    "skill_consistency": <0-10>
  }},
  "score_reasons": {{
    "skill_experience": "reason",
    "skill_publication": "reason",
    "skill_consistency": "reason"
  }}
}}

Return {len(explicit_skills)} entries  one per skill above."""

    #  Single LLM call 
    try:
        reply = litellm_chat(prompt).content
        result = SkillAlignmentResult.model_validate(parse_json_object(reply))
    except (RuntimeError, ValueError) as exc:
        logger.warning("Skill evaluation failed: %s", type(exc).__name__)
        return {**_skills_not_scored("LLM evaluation failed, skills were not scored."), "failed": True}

    #  Convert Pydantic  plain dict for rest of pipeline 
    skill_details_dict = []
    counts = {"STRONG": 0, "PARTIAL": 0, "WEAK": 0, "UNSUPPORTED": 0}

    for d in result.skill_details:
        strength = d.evidence_strength.upper().strip()
        if strength not in counts:
            strength = "UNSUPPORTED"
        counts[strength] += 1
        skill_details_dict.append({
            "skill":             d.skill,
            "inferred":          False,
            "exp_match_count":   d.exp_match_count,
            "pub_match_count":   d.pub_match_count,
            "source_diversity":  d.source_diversity,
            "evidence_strength": strength,
            "exp_roles":         [d.exp_evidence],
            "pub_titles":        [d.pub_evidence],
            "reasoning":         d.reasoning,
        })

    return {
        "applicable":        True,
        "reason":            f"{len(explicit_skills)} explicit skill(s) evaluated by LLM.",
        "skill_details":     skill_details_dict,
        "strong_count":      counts["STRONG"],
        "partial_count":     counts["PARTIAL"],
        "weak_count":        counts["WEAK"],
        "unsupported_count": counts["UNSUPPORTED"],
        #  LLM-assigned scores & reasons (consumed by score_39) 
        "llm_scores": {
            "skill_experience":  result.scores.skill_experience,
            "skill_publication": result.scores.skill_publication,
            "skill_consistency": result.scores.skill_consistency,
        },
        "llm_score_reasons": {
            "skill_experience":  result.score_reasons.skill_experience,
            "skill_publication": result.score_reasons.skill_publication,
            "skill_consistency": result.score_reasons.skill_consistency,
        },
    }


# ============================================================
# Scoring Engine
# ============================================================

def _grade(score: float) -> str:
    """Grade for a score out of 100."""
    if score >= 85: return "STRONG"
    if score >= 70: return "GOOD"
    if score >= 55: return "SATISFACTORY"
    return "WEAK"


def score_38(timeline: dict, career: dict, experience: list, education: list) -> dict:
    """Compute Module 3.8 raw score (out of 60) with per-component breakdown."""
    reasons = {}
    W = WEIGHTS

    #  (A) Gap Detection  8 pts 
    gaps    = timeline["gaps"]
    major   = sum(1 for g in gaps if g["months"] > 12 and not g["justified"])
    signif  = sum(1 for g in gaps if 6 < g["months"] <= 12 and not g["justified"])
    minor   = sum(1 for g in gaps if 2 < g["months"] <= 6  and not g["justified"])

    gap_score  = W["gap_detection"]
    gap_score -= major  * 4
    gap_score -= signif * 2
    gap_score -= minor  * 0.5
    gap_score  = max(0.0, gap_score)

    reasons["gap_detection"] = (
        f"{len(gaps)} gap(s) found: "
        f"{major} major, {signif} significant, {minor} minor | "
        f"score {gap_score:.1f}/{W['gap_detection']}"
    )

    #  (B) Overlap Analysis  6 pts 
    concerning = sum(1 for o in timeline["job_overlaps"] if o["concern_level"] == "concerning")
    review     = sum(1 for o in timeline["job_overlaps"] if o["concern_level"] == "review_needed")

    overlap_score  = W["overlap_analysis"]
    overlap_score -= concerning * 3
    overlap_score -= review     * 1
    overlap_score  = max(0.0, overlap_score)

    reasons["overlap_analysis"] = (
        f"{len(timeline['job_overlaps'])} job overlap(s): "
        f"{concerning} concerning, {review} review-needed | "
        f"score {overlap_score:.1f}/{W['overlap_analysis']}"
    )

    #  (C) Gap Justification  6 pts 
    unjustified    = [g for g in gaps if not g["justified"]]
    gap_just_score = W["gap_justification"]
    if unjustified:
        gap_just_score -= min(len(unjustified) * 1.5, W["gap_justification"])
    gap_just_score = max(0.0, gap_just_score)

    reasons["gap_justification"] = (
        f"{len(unjustified)} unjustified gap(s) | "
        f"score {gap_just_score:.1f}/{W['gap_justification']}"
    )

    #  (D) Role Seniority / Progression  10 pts 
    traj  = career["seniority_trajectory"]
    trend = career["seniority_trend"]

    seniority_score = 0.0
    if trend == "rising":
        seniority_score = W["role_seniority"]
    elif trend == "flat":
        if traj:
            max_level = max(t["seniority_level"] for t in traj)
            seniority_score = min(W["role_seniority"], max_level * 1.5)
        else:
            seniority_score = 0
    else:  # declining
        seniority_score = W["role_seniority"] * 0.3

    reasons["role_seniority"] = (
        f"Trend: {trend} | max level reached: "
        f"{max((t['seniority_level'] for t in traj), default=0)} | "
        f"score {seniority_score:.1f}/{W['role_seniority']}"
    )

    #  (E) Tenure Consistency  8 pts 
    avg_t = career["avg_tenure_months"]
    if avg_t >= 36:
        tenure_score = W["tenure_consistency"]
    elif avg_t >= 24:
        tenure_score = W["tenure_consistency"] * 0.8
    elif avg_t >= 12:
        tenure_score = W["tenure_consistency"] * 0.5
    else:
        tenure_score = W["tenure_consistency"] * 0.2

    reasons["tenure_consistency"] = (
        f"Avg tenure: {avg_t:.0f}m | "
        f"score {tenure_score:.1f}/{W['tenure_consistency']}"
    )

    #  (F) Domain Continuity  7 pts 
    dc_map       = {"strong": 7.0, "moderate": 4.5, "weak": 2.0}
    domain_score = dc_map.get(career["domain_continuity"], 2.0)

    reasons["domain_continuity"] = (
        f"Domain continuity: {career['domain_continuity']} | "
        f"score {domain_score:.1f}/{W['domain_continuity']}"
    )

    #  (G) Data Quality Bonus  15 pts 
    dq = W["data_quality"]
    missing_type      = sum(1 for e in experience if not e.get("employment_type"))
    missing_desc      = sum(1 for e in experience if not e.get("description"))
    missing_edu_start = sum(1 for e in education  if not e.get("start_year"))

    dq -= missing_type      * 1.5
    dq -= missing_desc      * 1.0
    dq -= missing_edu_start * 0.5
    dq  = max(0.0, dq)

    reasons["data_quality"] = (
        f"Missing emp_type: {missing_type} | "
        f"missing description: {missing_desc} | "
        f"missing edu start_year: {missing_edu_start} | "
        f"score {dq:.1f}/{W['data_quality']}"
    )

    raw = (
        gap_score + overlap_score + gap_just_score
        + seniority_score + tenure_score + domain_score
        + dq
    )
    raw = min(raw, MAX_38)

    return {
        "scores": {
            "gap_detection":     round(gap_score, 1),
            "overlap_analysis":  round(overlap_score, 1),
            "gap_justification": round(gap_just_score, 1),
            "role_seniority":    round(seniority_score, 1),
            "tenure_consistency":round(tenure_score, 1),
            "domain_continuity": round(domain_score, 1),
            "data_quality":      round(dq, 1),
        },
        "reasons": reasons,
        "raw":     round(raw, 1),
        "max":     MAX_38,
    }


def score_39(skill_analysis: dict) -> dict:
    """
    Module 3.9 score (out of 40).
    Uses LLM-assigned scores directly  no recomputation.
    Returns applicable=False when all skills are inferred.
    """
    if not skill_analysis or not skill_analysis.get("applicable"):
        return {
            "applicable": False,
            "reason": (skill_analysis or {}).get("reason", "Skill module not applicable."),
            "scores": {
                "skill_experience":  0,
                "skill_publication": 0,
                "skill_consistency": 0,
            },
            "reasons": {},
            "raw": 0,
            "max": MAX_39,
        }

    #  Read LLM scores directly 
    llm_scores  = skill_analysis["llm_scores"]
    llm_reasons = skill_analysis["llm_score_reasons"]

    # Clamp to valid weight ranges (safety net)
    skill_exp_score   = round(min(max(llm_scores["skill_experience"],  0), WEIGHTS["skill_experience"]),  1)
    skill_pub_score   = round(min(max(llm_scores["skill_publication"], 0), WEIGHTS["skill_publication"]), 1)
    consistency_score = round(min(max(llm_scores["skill_consistency"], 0), WEIGHTS["skill_consistency"]), 1)

    raw = min(skill_exp_score + skill_pub_score + consistency_score, MAX_39)

    reasons = {
        "skill_experience":  (
            f"score {skill_exp_score}/{WEIGHTS['skill_experience']} | "
            f"{llm_reasons['skill_experience']}"
        ),
        "skill_publication": (
            f"score {skill_pub_score}/{WEIGHTS['skill_publication']} | "
            f"{llm_reasons['skill_publication']}"
        ),
        "skill_consistency": (
            f"score {consistency_score}/{WEIGHTS['skill_consistency']} | "
            f"{llm_reasons['skill_consistency']}"
        ),
    }

    return {
        "applicable": True,
        "reason":     skill_analysis["reason"],
        "scores": {
            "skill_experience":  skill_exp_score,
            "skill_publication": skill_pub_score,
            "skill_consistency": consistency_score,
        },
        "reasons": reasons,
        "raw":     round(raw, 1),
        "max":     MAX_39,
    }


def combine_scores(s38: dict, s39: dict) -> dict:
    """
    If 3.9 is not applicable, rescale 3.8 to 100.
    Otherwise sum both modules.
    """
    if not s39.get("applicable"):
        rescaled = round(s38["raw"] / MAX_38 * 100, 1)
        return {
            "module_38_raw": s38["raw"],
            "module_39_raw": None,
            "final_score":   rescaled,
            "note": "Module 3.9 not applicable (inferred skills). Score rescaled from 3.8 only.",
            "grade": _grade(rescaled),
        }
    total = s38["raw"] + s39["raw"]
    return {
        "module_38_raw": s38["raw"],
        "module_39_raw": s39["raw"],
        "final_score":   round(total, 1),
        "note": "Both modules scored.",
        "grade": _grade(total),
    }


# ============================================================
# Inquiry Email
# ============================================================

def generate_inquiry_email(
    name: str,
    email: str | None,
    timeline: dict,
    career: dict,
    skill_analysis: dict | None,
) -> str | None:
    """
    Returns a draft email if there are issues needing clarification,
    or None if no inquiry is needed.
    """
    questions = []

    # Gap questions
    for gap in timeline["gaps"]:
        if not gap["justified"] and gap["months"] > 3:
            questions.append(
                f"   We noticed a gap of approximately {gap['months']} months "
                f"({gap['period']}) between your roles at "
                f"'{gap['preceded_by'].split('@')[-1].strip()}' and "
                f"'{gap['followed_by'].split('@')[-1].strip()}'. "
                f"Could you describe what you were doing during this period?"
            )

    # Overlap questions
    for ov in timeline["job_overlaps"]:
        if ov["concern_level"] in ("concerning", "review_needed"):
            questions.append(
                f"   Your CV indicates you held '{ov['job_a']}' and "
                f"'{ov['job_b']}' concurrently for {ov['months']} month(s). "
                f"Could you clarify the nature and hours of each role?"
            )

    # Career notes
    for note in career.get("notes", []):
        if "job-hopping" in note:
            questions.append(
                "   Your average tenure per role is relatively short. "
                "Could you briefly explain the reasons for the transitions?"
            )

    # Skill questions  use LLM-identified UNSUPPORTED skills
    if skill_analysis and skill_analysis.get("applicable"):
        unsupported = [
            d["skill"] for d in skill_analysis["skill_details"]
            if d["evidence_strength"] == "UNSUPPORTED"
        ]
        if unsupported:
            skills_str = ", ".join(f'"{s}"' for s in unsupported)
            questions.append(
                f"   You have listed the following skill(s) for which we could not "
                f"find supporting evidence in your job descriptions or publications: "
                f"{skills_str}. Could you provide context on where and how you "
                f"developed these skills?"
            )

    if not questions:
        return None

    body = f"""Subject: Request for Additional Information  CV Review ({name})

Dear {name},

Thank you for submitting your CV for our review. As part of our structured
evaluation process, we analyse employment history, career progression, and
skill evidence in detail. We have identified a few areas where further
clarification would help us complete a fair and accurate assessment.

QUESTIONS FOR YOUR CLARIFICATION

{chr(10).join(questions)}

Please reply within 5 business days. Your responses will be treated
confidentially and used solely for the purposes of this evaluation.

We appreciate your time and look forward to hearing from you.

Warm regards,
CV Assessment Team
"""
    return body


# ============================================================
# Main Runner
# ============================================================

def score_experience_and_skills(candidate: dict) -> dict:
    """Analyse and score one candidate loaded by cv_storage.load_candidate."""
    experience = candidate["experience"]
    education  = candidate["education"]

    timeline       = analyse_timeline(experience, education)
    career         = analyse_career(experience)
    skill_analysis = analyse_skills(candidate["skills"], experience, candidate["publications"])

    s38 = score_38(timeline, career, experience, education)
    s39 = score_39(skill_analysis)

    return {
        "timeline":       timeline,
        "career":         career,
        "skill_analysis": skill_analysis,
        "score_38":       s38,
        "score_39":       s39,
        "combined":       combine_scores(s38, s39),
        "email_draft":    generate_inquiry_email(
            candidate["name"] or "Candidate", candidate["email"], timeline, career, skill_analysis
        ),
    }


def save_experience_and_skill_scores(candidate_id: int, result: dict) -> None:
    """Replace the candidate's stored module 3.8 and 3.9 scores with this result."""
    timeline, career, skills = result["timeline"], result["career"], result["skill_analysis"]
    s38, s39 = result["score_38"], result["score_39"]

    replace_scores(
        candidate_id,
        ProfessionalExperienceScore(
            candidate_id=candidate_id,
            gap_detection_score=s38["scores"]["gap_detection"],
            overlap_analysis_score=s38["scores"]["overlap_analysis"],
            gap_justification_score=s38["scores"]["gap_justification"],
            role_seniority_score=s38["scores"]["role_seniority"],
            tenure_consistency_score=s38["scores"]["tenure_consistency"],
            domain_continuity_score=s38["scores"]["domain_continuity"],
            data_quality_bonus=s38["scores"]["data_quality"],
            raw_score=s38["raw"],
            grade=_grade(s38["raw"] / MAX_38 * 100),
            gaps=json.dumps(timeline["gaps"]),
            job_overlaps=json.dumps(timeline["job_overlaps"]),
            edu_overlaps=json.dumps(timeline["edu_overlaps"]),
            flags=json.dumps(timeline["flags"]),
            seniority_trajectory=json.dumps(career["seniority_trajectory"]),
            seniority_trend=career["seniority_trend"],
            avg_tenure_months=career["avg_tenure_months"],
            total_experience_months=career["total_experience_months"],
            domain_continuity=career["domain_continuity"],
            career_notes=json.dumps(career["notes"]),
        ),
        SkillAlignmentScore(
            candidate_id=candidate_id,
            applicable=s39["applicable"],
            applicability_reason=s39["reason"],
            skill_experience_score=s39["scores"]["skill_experience"],
            skill_publication_score=s39["scores"]["skill_publication"],
            skill_consistency_score=s39["scores"]["skill_consistency"],
            raw_score=s39["raw"],
            grade=_grade(s39["raw"] / MAX_39 * 100),
            skill_details=json.dumps(skills["skill_details"]),
            total_skills_evaluated=len(skills["skill_details"]),
            strong_count=skills["strong_count"],
            partial_count=skills["partial_count"],
            weak_count=skills["weak_count"],
            unsupported_count=skills["unsupported_count"],
        ),
    )
