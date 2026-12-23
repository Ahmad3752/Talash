"""Module 3.1: education score out of 100."""

import json
from datetime import date
from functools import lru_cache

from .db_models import EducationScore
from .llm_client import openrouter_model
from .qs_ranker import InstitutionQualityScorer
from .score_storage import replace_scores


def _ask_llm(system_prompt: str, user_prompt: str) -> str:
    return openrouter_model().invoke([("system", system_prompt), ("human", user_prompt)]).content


@lru_cache
def get_scorer() -> InstitutionQualityScorer:
    return InstitutionQualityScorer(llm_caller=_ask_llm)


def score_degree_level(education: list) -> dict:
    """
    Finds the highest degree_level the candidate holds.
    doctorate=25, postgrad=20, undergrad=15, school=0
    """
    level_points = {
        "doctorate": 25,
        "postgrad":  20,
        "undergrad": 15,
        "school":     0,
    }

    best_score = 0
    best_degree = "None"
    best_institution = "Unknown"

    for e in education:
        lvl = (e.get("degree_level") or "").lower().strip()
        pts = level_points.get(lvl, 0)
        if pts > best_score:
            best_score = pts
            best_degree = e.get("degree") or lvl
            best_institution = e.get("institution") or "Unknown"

    reason = f"{best_degree} from {best_institution}" if best_score > 0 else "No recognized degree found"

    return {
        "score": best_score,
        "max": 25,
        "reason": reason
    }



def score_overall_gpa(education: list) -> dict:
    """
    Weighted average of normalized_percentage across undergrad/postgrad/doctorate.
    Weights: doctorate=3, postgrad=2, undergrad=1
    """
    weight_map = {"doctorate": 3, "postgrad": 2, "undergrad": 1}

    total_weight = 0
    weighted_sum = 0.0
    details = []

    for e in education:
        lvl = (e.get("degree_level") or "").lower().strip()
        if lvl not in weight_map:
            continue  # skip school-level

        pct = e.get("normalized_percentage")
        if pct is None:
            continue

        w = weight_map[lvl]
        weighted_sum += pct * w
        total_weight += w
        details.append(f"{e.get('degree','?')}={pct:.1f}% (w={w})")

    if total_weight == 0:
        return {"score": 0, "max": 30, "reason": "No GPA/percentage data available", "weighted_avg": 0.0}

    weighted_avg = weighted_sum / total_weight

    # Map to score
    if   weighted_avg >= 90: pts = 30
    elif weighted_avg >= 85: pts = 27
    elif weighted_avg >= 80: pts = 24
    elif weighted_avg >= 75: pts = 20
    elif weighted_avg >= 70: pts = 16
    elif weighted_avg >= 65: pts = 12
    elif weighted_avg >= 60: pts = 8
    else:                    pts = 4

    reason = f"Weighted avg: {weighted_avg:.1f}% | {' | '.join(details)}"

    return {
        "score": pts,
        "max": 30,
        "reason": reason,
        "weighted_avg": round(weighted_avg, 2)
    }

def score_institution_quality(education: list) -> dict:
    """
    Scores the institution of the highest degree.
    """
    # Priority: doctorate first, then postgrad, then undergrad
    priority = ["doctorate", "postgrad", "undergrad"]

    sorted_edu = sorted(
        [e for e in education if e.get("degree_level") in priority],
        key=lambda e: priority.index(e.get("degree_level", "undergrad"))
    )

    if not sorted_edu:
        return {
            "score": 0, "max": 20,
            "reason": "No higher education institution found",
            "tier": 3, "method": "none", "institution": "Unknown"
        }

    target = sorted_edu[0]
    institution_name = target.get("institution") or "Unknown"

    result = get_scorer().score_full(institution_name)

    return {
        "score": min(result.score, 20),
        "max": 20,
        "reason": f"{result.reason} | Institution: {institution_name}",
        "tier": result.tier,
        "method": result.method,
        "institution": institution_name
    }

def score_consistency(education: list) -> dict:
    """
    Two sub-scores:
    1. GPA trend (5 pts): improving / stable / declining
    2. Field alignment (5 pts): same broad field across degrees
    """

    # ── 1. GPA Trend ─────────────────────────────────────────────
    relevant_levels = {"undergrad", "postgrad", "doctorate"}
    edu_sorted = sorted(
        [e for e in education
         if (e.get("degree_level") or "").lower() in relevant_levels
         and e.get("normalized_percentage") is not None
         and e.get("end_year") is not None],
        key=lambda e: e["end_year"]
    )

    if len(edu_sorted) <= 1:
        gpa_trend_score = 3
        gpa_reason = "Only one degree — neutral score"
    else:
        drops = []
        improvements = []
        for i in range(1, len(edu_sorted)):
            diff = edu_sorted[i]["normalized_percentage"] - edu_sorted[i-1]["normalized_percentage"]
            if diff > 0:
                improvements.append(diff)
            elif diff < 0:
                drops.append(abs(diff))

        max_drop = max(drops) if drops else 0

        if max_drop == 0:
            gpa_trend_score = 5
            gpa_reason = "GPA improving across all degrees"
        elif max_drop < 5:
            gpa_trend_score = 4
            gpa_reason = f"GPA stable (max drop {max_drop:.1f}% < 5%)"
        elif max_drop <= 15:
            gpa_trend_score = 3
            gpa_reason = f"GPA slight decline (max drop {max_drop:.1f}%)"
        else:
            gpa_trend_score = 1
            gpa_reason = f"GPA sharp decline (max drop {max_drop:.1f}% > 15%)"

    # ── 2. Field Alignment ────────────────────────────────────────
    FIELD_KEYWORDS = [
        "electrical", "electronics", "computer", "software", "mechanical",
        "civil", "chemical", "physics", "math", "biology", "medicine",
        "management", "business", "telecom", "communication", "network"
    ]

    def extract_field_keyword(field_str: str) -> str:
        if not field_str:
            return "unknown"
        f = field_str.lower()
        for kw in FIELD_KEYWORDS:
            if kw in f:
                return kw
        return f.split()[0] if f.split() else "unknown"

    higher_edu = [
        e for e in education
        if (e.get("degree_level") or "").lower() in relevant_levels
        and e.get("field")
    ]

    if len(higher_edu) <= 1:
        field_score = 5
        field_reason = "Single field — full alignment"
    else:
        keywords = [extract_field_keyword(e["field"]) for e in higher_edu]
        most_common = max(keywords, key=keywords.count)
        match_count = keywords.count(most_common)
        total = len(keywords)

        if match_count == total:
            field_score = 5
            field_reason = f"All degrees in same field ({most_common})"
        elif match_count >= total - 1:
            field_score = 3
            field_reason = f"Mostly same field ({match_count}/{total} match '{most_common}')"
        else:
            field_score = 1
            field_reason = f"Diverse fields — {keywords}"

    total_score = gpa_trend_score + field_score
    reason = f"GPA trend: {gpa_reason} | Field: {field_reason}"

    return {
        "score": total_score,
        "max": 10,
        "reason": reason,
        "gpa_trend_score": gpa_trend_score,
        "field_alignment_score": field_score
    }

def score_data_completeness(candidate_data: dict) -> dict:
    """
    Bonus points (0-5) for completeness of candidate profile.
    """
    pts = 0
    checks = []

    # +1: at least one education entry
    if candidate_data.get("education"):
        pts += 1
        checks.append("Education records: present")
    else:
        checks.append("Education records: MISSING")

    # +1: CGPA or percentage present in highest degree
    # Find highest-level degree
    level_order = {"doctorate": 3, "postgrad": 2, "undergrad": 1, "school": 0}
    edu = candidate_data.get("education", [])
    if edu:
        top_degree = max(edu, key=lambda e: level_order.get(
            (e.get("degree_level") or "").lower(), 0))
        has_grade = (
            top_degree.get("cgpa") is not None or
            top_degree.get("percentage") is not None or
            top_degree.get("normalized_percentage") is not None
        )
        if has_grade:
            pts += 1
            checks.append("GPA/percentage in top degree: present")
        else:
            checks.append("GPA/percentage in top degree: MISSING")

    # +1: at least one experience entry
    if candidate_data.get("experience"):
        pts += 1
        checks.append("Experience records: present")
    else:
        checks.append("Experience records: MISSING")

    # +1: email present
    if candidate_data.get("email"):
        pts += 1
        checks.append("Email: present")
    else:
        checks.append("Email: MISSING")

    # +1: phone present
    if candidate_data.get("phone"):
        pts += 1
        checks.append("Phone: present")
    else:
        checks.append("Phone: MISSING")

    reason = " | ".join(checks)

    return {
        "score": pts,
        "max": 5,
        "reason": reason
    }

def score_continuity(education: list, experience: list) -> dict:
    """
    Detects gaps between consecutive degrees and applies penalties.
    Recovers 1 pt per gap if covered by experience/publications.
    """

    relevant_levels = {"undergrad", "postgrad", "doctorate"}

    # Sort by end_year, filter out school and missing years
    edu_sorted = sorted(
        [e for e in education
         if (e.get("degree_level") or "").lower() in relevant_levels
         and e.get("end_year") is not None],
        key=lambda e: e["end_year"]
    )

    if len(edu_sorted) < 2:
        return {
            "score": 10, "max": 10,
            "reason": "Only one degree — no gaps to measure",
            "gaps_found": []
        }

    # Build experience year coverage set
    exp_years = set()
    for ex in experience:
        try:
            s = int(ex["start_date"][:4]) if ex.get("start_date") else None
            e_yr = int(ex["end_date"][:4]) if ex.get("end_date") else date.today().year
            if s:
                exp_years.update(range(s, e_yr + 1))
        except (ValueError, TypeError):
            pass

    score = 10
    gaps_found = []

    # Check gap between each consecutive pair
    for i in range(1, len(edu_sorted)):
        prev_end = edu_sorted[i-1]["end_year"]
        curr_end = edu_sorted[i]["end_year"]
        gap = curr_end - prev_end

        if gap <= 1:
            continue  # normal, no penalty

        # Determine penalty
        if gap <= 3:
            penalty = 1
            size_label = "minor"
        elif gap <= 7:
            penalty = 2
            size_label = "moderate"
        else:
            penalty = 3
            size_label = "large"

        # Check if gap years are covered by experience
        gap_years = set(range(prev_end, curr_end))
        coverage = len(gap_years & exp_years)
        coverage_pct = coverage / len(gap_years) if gap_years else 0
        justified = coverage_pct >= 0.7

        if justified:
            penalty = max(0, penalty - 1)  # recover 1 pt

        score -= penalty

        gap_desc = (
            f"{gap} yrs ({prev_end}→{curr_end}) [{size_label}]"
            f"{' — justified by work' if justified else ' — unexplained'}"
        )
        gaps_found.append(gap_desc)

    score = max(0, score)

    reason = (
        f"{len(gaps_found)} gap(s) found: {'; '.join(gaps_found)}"
        if gaps_found else "No significant gaps detected"
    )

    return {
        "score": score,
        "max": 10,
        "reason": reason,
        "gaps_found": gaps_found
    }


def score_education(candidate_data: dict) -> dict:
    """
    Main function. Runs all 6 components and combines into final score.
    """
    education   = candidate_data.get("education", [])
    experience  = candidate_data.get("experience", [])

    # Run all components
    degree_result      = score_degree_level(education)
    gpa_result         = score_overall_gpa(education)
    institution_result = score_institution_quality(education)
    consistency_result = score_consistency(education)
    continuity_result  = score_continuity(education, experience)
    completeness_result = score_data_completeness(candidate_data)

    # Totals
    base_total = (
        degree_result["score"] +
        gpa_result["score"] +
        institution_result["score"] +
        consistency_result["score"] +
        continuity_result["score"]
    )
    bonus       = completeness_result["score"]
    final_total = base_total + bonus

    # Label based on final_total (including bonus)
    if   final_total >= 90: label = "EXCELLENT"
    elif final_total >= 75: label = "GOOD"
    elif final_total >= 60: label = "AVERAGE"
    else:                  label = "WEAK"

    return {
        "candidate_id": candidate_data.get("candidate_id", ""),
        "name":         candidate_data.get("name", "Unknown"),
        "components": {
            "degree_level":       degree_result,
            "overall_gpa":        gpa_result,
            "institution_quality": institution_result,
            "consistency":        consistency_result,
            "continuity":         continuity_result,
            "data_completeness":  completeness_result,
        },
        "base_total":  base_total,
        "bonus":       bonus,
        "final_total": final_total,
        "label":       label
    }


def save_education_score(candidate_id: int, result: dict) -> None:
    """Replace the candidate's stored education score with this result."""
    components = result["components"]
    replace_scores(candidate_id, EducationScore(
        candidate_id=candidate_id,
        degree_level_score=float(components["degree_level"]["score"]),
        overall_gpa_score=float(components["overall_gpa"]["score"]),
        institution_quality_score=float(components["institution_quality"]["score"]),
        consistency_score=float(components["consistency"]["score"]),
        continuity_score=float(components["continuity"]["score"]),
        data_completeness_bonus=float(result["bonus"]),
        raw_score=float(result["final_total"]),
        grade=result["label"],
        reasons=json.dumps({f"{name}_reason": part["reason"] for name, part in components.items()}),
    ))
