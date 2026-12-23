"""Module 3.6 (topic variability) and module 3.7 (co-author collaboration) analysis."""

import json
import logging
import re

from pydantic import BaseModel, Field

from .db_models import CoauthorAnalysisScore, TopicVariabilityScore
from .llm_client import litellm_chat, parse_json_object
from .score_storage import replace_scores

logger = logging.getLogger(__name__)


# ============================================================
# MODULE 3.6: Topic Variability Analysis (LLM-Based)
# ============================================================

class ThemeEntry(BaseModel):
    theme_name: str = Field(
        description="Short label for this research theme (3-5 words max)"
    )
    description: str = Field(
        description="One sentence summarizing what papers in this theme cover"
    )
    paper_count: int = Field(
        description="Number of papers assigned to this theme"
    )
    percentage: float = Field(
        description="Percentage of all publications falling in this theme (0-100)"
    )
    paper_ids: list[int] = Field(
        description="List of publication IDs assigned to this theme"
    )


class TopicTrendResult(BaseModel):
    trend: str = Field(
        description="One of: 'stable', 'shifting', 'expanding', 'insufficient_data'"
    )
    explanation: str = Field(
        description="One sentence explaining the trend"
    )


class TopicVariabilityResult(BaseModel):
    themes: list[ThemeEntry] = Field(
        description="Between 1 and 5 distinct research theme clusters"
    )
    dominant_theme: str = Field(
        description="The theme_name with the highest paper_count"
    )
    diversity_score: float = Field(
        description="Score from 0.0 to 10.0 for research breadth"
    )
    focus_type: str = Field(
        description="One of: 'deep_specialist' | 'broad_specialist' | 'generalist' | 'interdisciplinary'"
    )
    topic_trend: TopicTrendResult
    overall_interpretation: str = Field(
        description="2-3 sentences for evaluator summarizing research breadth"
    )


def _topics_not_scored(reason: str) -> dict:
    return {
        "applicable": False,
        "reason": reason,
        "themes": [],
        "dominant_theme": None,
        "diversity_score": None,
        "focus_type": None,
        "topic_trend": None,
        "trend_explanation": None,
        "overall_interpretation": None,
    }


def analyse_topic_variability(publications: list) -> dict:
    """
    Module 3.6  Topic Variability Analysis.
    
    Clusters publications into semantic research themes and computes
    diversity scores using LLM clustering.
    """
    
    #  Guard: no publications 
    if not publications:
        return _topics_not_scored("No publications found — topic variability cannot be assessed.")

    #  Guard: only 1 publication 
    if len(publications) == 1:
        return {
            "applicable": True,
            "reason": "Only 1 publication — diversity analysis has limited value.",
            "themes": [],
            "dominant_theme": None,
            "diversity_score": 0.0,
            "focus_type": "deep_specialist",
            "topic_trend": "insufficient_data",
            "trend_explanation": "A single publication cannot indicate trend direction.",
            "overall_interpretation": (
                "With only one publication, no meaningful topic variability "
                "analysis can be performed. Future publications will determine "
                "whether the candidate is a specialist or generalist."
            ),
            "_meta": {"total_publications": 1},
        }

    #  Build prompt 
    pub_lines = ""
    for pub in publications:
        venue = (
            pub.get("journal_name")
            or pub.get("conference_name")
            or pub.get("venue")
            or "Unknown venue"
        )
        pub_lines += (
            f"\n[PUB {pub['id']}]"
            f"  Year: {pub.get('year', '?')} |"
            f"  Type: {pub.get('pub_type', '?')} |"
            f"  Venue: {venue}\n"
            f"  Title: {pub.get('title', 'No title')}\n"
        )

    prompt = f"""You are an expert research analyst evaluating a candidate's publication portfolio.

Your task is to:
1. Read ALL {len(publications)} publications listed below.
2. Group them into DISTINCT research themes (max 5 themes, fewer is better).
3. Compute a topic diversity score (0-10).
4. Identify the topic trend over time.
5. Write a 2-3 sentence overall interpretation for an evaluator.

CRITICAL OUTPUT RULES:
- Return ONLY a valid JSON object. No markdown. No prose. No headers. No explanation.
- Do NOT start with "**", "Research Themes", or any other text.
- Your ENTIRE response must start with {{ and end with }}.
- Every single [PUB N] must be assigned to exactly ONE theme.
- Use the PUB ID numbers exactly as shown (e.g., if you see [PUB 10], use 10).
- Merge closely related topics — do NOT create a theme per paper.
- The paper_ids list in each theme must contain the actual integer IDs shown.
- percentages across all themes must sum to exactly 100.

DIVERSITY SCORE GUIDE:
  0-2   All papers in one narrow subfield
  3-5   One main area with minor excursions
  6-8   Two or three strong, clearly different research areas
  9-10  Four or more unrelated areas — true generalist/interdisciplinary

TOPIC TREND GUIDE (look at years of each paper per theme):
  stable        Same area across all years
  shifting      Early papers in area A, later papers in area B
  expanding     Core area stable but new subfields added in later years
  insufficient  Too few papers or all published in the same year

REQUIRED JSON STRUCTURE:
{{
  "themes": [
    {{
      "theme_name": "...",
      "description": "...",
      "paper_count": <int>,
      "percentage": <float>,
      "paper_ids": [<int>, ...]
    }}
  ],
  "dominant_theme": "...",
  "diversity_score": <float 0-10>,
  "focus_type": "deep_specialist" | "broad_specialist" | "generalist" | "interdisciplinary",
  "topic_trend": {{
    "trend": "stable" | "shifting" | "expanding" | "insufficient_data",
    "explanation": "..."
  }},
  "overall_interpretation": "..."
}}

PUBLICATIONS  ({len(publications)} total)

{pub_lines}

Remember: respond with ONLY the JSON object above. Nothing else.
"""

    try:
        reply = litellm_chat(prompt).content
        result = TopicVariabilityResult.model_validate(parse_json_object(reply))
    except (RuntimeError, ValueError) as exc:
        logger.warning("Topic analysis failed: %s", type(exc).__name__)
        return {**_topics_not_scored("LLM evaluation failed, topics were not scored."), "failed": True}

    #  Validate paper_ids coverage 
    all_pub_ids   = {pub["id"] for pub in publications}
    assigned_ids  = set()
    for theme in result.themes:
        for pid in theme.paper_ids:
            assigned_ids.add(pid)

    missing  = all_pub_ids - assigned_ids
    extra    = assigned_ids - all_pub_ids

    id_coverage_ok = (len(missing) == 0 and len(extra) == 0)

    #  Build return dict 
    themes_list = []
    for theme in result.themes:
        themes_list.append({
            "theme_name":  theme.theme_name,
            "description": theme.description,
            "paper_count": theme.paper_count,
            "percentage":  round(theme.percentage, 1),
            "paper_ids":   theme.paper_ids,
        })

    # Sort themes descending by paper_count
    themes_list.sort(key=lambda t: t["paper_count"], reverse=True)

    return {
        "applicable":             True,
        "reason":                 f"{len(publications)} publication(s) analysed.",
        "themes":                 themes_list,
        "dominant_theme":         result.dominant_theme,
        "diversity_score":        round(min(10.0, max(0.0, result.diversity_score)), 1),
        "focus_type":             result.focus_type,
        "topic_trend":            result.topic_trend.trend,
        "trend_explanation":      result.topic_trend.explanation,
        "overall_interpretation": result.overall_interpretation,
        "_meta": {
            "total_publications":    len(publications),
            "themes_identified":     len(themes_list),
            "id_coverage_ok":        id_coverage_ok,
            "missing_pub_ids":       list(missing),
            "extra_pub_ids":         list(extra),
        },
    }


# ============================================================
# MODULE 3.7: Co-author Collaboration Analysis (Direct)
# ============================================================

def _normalise_name(raw: str) -> str:
    """Normalise an author name string to canonical form."""
    if raw is None:
        return ""

    name = raw.strip()
    if not name or name.lower() in {"et al.", "et al", "..."}:
        return ""

    name = re.sub(r"\.", " ", name)
    name = re.sub(r"\s+", " ", name).strip()

    tokens = name.split()
    normalised_tokens = []
    for tok in tokens:
        if len(tok) == 1:
            normalised_tokens.append(tok.upper())
        else:
            normalised_tokens.append(tok.capitalize())
    return " ".join(normalised_tokens)


def _is_same_person(name_a: str, name_b: str) -> bool:
    """Fuzzy check: are two author name strings the same person?"""
    if not name_a or not name_b:
        return False

    tokens_a = name_a.split()
    tokens_b = name_b.split()

    if name_a == name_b:
        return True

    if tokens_a and tokens_b:
        last_a = tokens_a[-1]
        last_b = tokens_b[-1]
        if last_a != last_b:
            return False

        first_a = tokens_a[0][0].upper() if tokens_a else ""
        first_b = tokens_b[0][0].upper() if tokens_b else ""
        return first_a == first_b

    return False


def _parse_author_list(authors_string: str) -> list[str]:
    """Split a comma-separated author string into a cleaned list."""
    if not authors_string or not authors_string.strip():
        return []

    raw_parts = authors_string.split(",")
    result = []
    for part in raw_parts:
        normalised = _normalise_name(part)
        if normalised:
            result.append(normalised)
    return result


def _resolve_candidate_name(candidate_name: str, author_list: list[str]) -> str | None:
    """Find the version of the candidate's name in the author list."""
    cand_norm = _normalise_name(candidate_name)
    for author in author_list:
        if _is_same_person(cand_norm, author):
            return author
    return None


_INTL_INDICATORS = [
    "shanshan", "tu", "wei", "li", "zhang", "wang", "chen", "liu",
    "alenezi", "fayadh", "alnaim", "norah", "alamri", "atif", "alqahtani",
    "mardeni", "roslee", "bin", "singh", "kumar", "patel",
]

def _detect_international(coauthor_names: list[str]) -> bool:
    """Rough heuristic: does co-author list suggest international collaboration?"""
    name_parts = {part for name in coauthor_names for part in name.lower().split()}
    return not name_parts.isdisjoint(_INTL_INDICATORS)


def _hhi_diversity(freq_dict: dict) -> float:
    """Compute collaboration diversity using inverted HHI."""
    if not freq_dict:
        return 0.0

    total = sum(freq_dict.values())
    hhi = sum((count / total) ** 2 for count in freq_dict.values())
    diversity = (1.0 - hhi) * 10.0
    return round(diversity, 2)


def _collaboration_style(avg_authors: float, max_authors: int, solo_papers: int, total_pubs: int) -> str:
    """Classify collaboration style based on team size statistics."""
    solo_ratio = solo_papers / total_pubs if total_pubs else 0

    if solo_ratio >= 0.6:
        return "solo_researcher"
    if avg_authors <= 2.5:
        return "small_team"
    if avg_authors >= 4.5 or max_authors >= 7:
        return "large_group"
    return "mixed"


def _collaboration_type(unique_coauthors: int) -> str:
    """Classify collaboration network breadth."""
    if unique_coauthors < 5:
        return "narrow_network"
    if unique_coauthors <= 10:
        return "moderate_network"
    return "broad_network"


def _interpret_collaboration(
    unique_coauthors: int,
    recurring: int,
    style: str,
    coll_type: str,
    diversity_score: float,
    international: bool,
) -> str:
    """Generate 2-3 sentence evaluator interpretation."""
    parts = []

    if coll_type == "broad_network":
        parts.append(
            f"The candidate has a broad collaboration network with {unique_coauthors} "
            f"unique co-authors, indicating strong professional reach."
        )
    elif coll_type == "moderate_network":
        parts.append(
            f"The candidate collaborates with a moderate-sized network of "
            f"{unique_coauthors} unique co-authors."
        )
    else:
        parts.append(
            f"The candidate's collaboration network is narrow, with only "
            f"{unique_coauthors} unique co-author(s), suggesting limited external connections."
        )

    if recurring >= 3:
        parts.append(
            f"There are {recurring} recurring collaborator(s) (appearing in 2+ papers), "
            f"indicating stable and productive long-term research partnerships."
        )
    elif recurring > 0:
        parts.append(
            f"{recurring} collaborator(s) appear in multiple papers, suggesting some stability "
            f"in research partnerships."
        )
    else:
        parts.append(
            "No recurring collaborators detected — each publication involves a different co-author set."
        )

    if international and diversity_score >= 6:
        parts.append(
            "International collaboration is present and the diversity of co-authors is high, "
            "reflecting strong global academic engagement."
        )
    elif international:
        parts.append("Some evidence of international collaboration was detected.")
    elif diversity_score < 3:
        parts.append(
            "Collaboration diversity is low — the candidate tends to work repeatedly "
            "with the same small group."
        )

    return " ".join(parts)


def _coauthors_not_scored(reason: str, interpretation: str) -> dict:
    return {
        "applicable": False,
        "reason": reason,
        "unique_coauthors": 0,
        "total_collaborations": 0,
        "solo_papers": 0,
        "avg_authors_per_paper": 0.0,
        "max_authors_in_one_paper": 0,
        "top_collaborators": [],
        "recurring_collaborators": 0,
        "collaboration_style": None,
        "network_diversity_score": 0.0,
        "collaboration_type": None,
        "international_flag": False,
        "interpretation": interpretation,
        "_meta": {},
    }


def analyse_coauthors(publications: list, candidate_name: str) -> dict:
    """
    Module 3.7  Co-author Collaboration Analysis.
    
    Parses co-author lists and computes network-level collaboration statistics.
    """

    if not candidate_name or not str(candidate_name).strip():
        return _coauthors_not_scored(
            "Candidate name is missing — collaboration analysis cannot be assessed.", "No candidate name provided."
        )

    #  Guard: no publications 
    if not publications:
        return _coauthors_not_scored(
            "No publications found — collaboration analysis cannot be assessed.", "No publications to analyse."
        )

    #  Core data structures 
    coauthor_freq: dict[str, int] = {}
    coauthor_papers: dict[str, list[str]] = {}
    author_counts_per_paper: list[int] = []

    solo_count = 0
    collaborative_count = 0
    parse_warnings = []
    cand_norm = _normalise_name(candidate_name)

    #  Per-publication processing 
    for pub in publications:
        raw_authors = pub.get("authors") or ""
        title       = pub.get("title") or "Untitled"
        pub_id      = pub.get("id")

        author_list = _parse_author_list(raw_authors)

        if not author_list:
            parse_warnings.append(f"[PUB {pub_id}] No authors parsed from: '{raw_authors[:60]}'")
            continue

        cand_in_paper = _resolve_candidate_name(candidate_name, author_list)

        if cand_in_paper is None:
            parse_warnings.append(
                f"[PUB {pub_id}] Candidate '{candidate_name}' not matched in author list: "
                f"{author_list}"
            )

        author_counts_per_paper.append(len(author_list))

        coauthors_this_paper = [
            a for a in author_list
            if not _is_same_person(cand_norm, a)
        ]

        if not coauthors_this_paper:
            solo_count += 1
        else:
            collaborative_count += 1
            for coauthor in coauthors_this_paper:
                coauthor_freq[coauthor] = coauthor_freq.get(coauthor, 0) + 1
                if coauthor not in coauthor_papers:
                    coauthor_papers[coauthor] = []
                coauthor_papers[coauthor].append(title)

    #  Aggregate statistics 
    total_pubs  = len(publications)
    unique_coa  = len(coauthor_freq)
    avg_authors = (
        round(sum(author_counts_per_paper) / len(author_counts_per_paper), 2)
        if author_counts_per_paper else 0.0
    )
    max_authors = max(author_counts_per_paper) if author_counts_per_paper else 0

    recurring_count = sum(1 for cnt in coauthor_freq.values() if cnt >= 2)

    top_n = 5
    sorted_coauthors = sorted(
        coauthor_freq.items(),
        key=lambda x: (-x[1], x[0])
    )
    top_collaborators = [
        {
            "name":   name,
            "count":  count,
            "papers": coauthor_papers.get(name, []),
        }
        for name, count in sorted_coauthors[:top_n]
    ]

    diversity_score = _hhi_diversity(coauthor_freq)
    style = _collaboration_style(avg_authors, max_authors, solo_count, total_pubs)
    coll_type = _collaboration_type(unique_coa)
    
    all_coauthor_names = list(coauthor_freq.keys())
    intl_flag = _detect_international(all_coauthor_names)

    interpretation = _interpret_collaboration(
        unique_coa, recurring_count, style, coll_type, diversity_score, intl_flag
    )

    return {
        "applicable": True,
        "reason": f"{total_pubs} publication(s) analysed.",
        "unique_coauthors":          unique_coa,
        "total_collaborations":      collaborative_count,
        "solo_papers":               solo_count,
        "avg_authors_per_paper":     avg_authors,
        "max_authors_in_one_paper":  max_authors,
        "top_collaborators":         top_collaborators,
        "recurring_collaborators":   recurring_count,
        "collaboration_style":       style,
        "network_diversity_score":   diversity_score,
        "collaboration_type":        coll_type,
        "international_flag":        intl_flag,
        "interpretation":            interpretation,
        "_meta": {
            "total_publications":   total_pubs,
            "candidate_name_used":  cand_norm,
            "parse_warnings":       parse_warnings,
            "all_coauthor_freq":    dict(sorted_coauthors),
        },
    }


def score_topics_and_coauthors(candidate: dict) -> dict:
    """Run modules 3.6 and 3.7 for one candidate loaded by cv_storage.load_candidate."""
    publications = candidate["publications"]
    return {
        "topic_variability": analyse_topic_variability(publications),
        "coauthor_analysis": analyse_coauthors(publications, candidate["name"] or "Unknown"),
    }


def save_topic_and_coauthor_scores(candidate_id: int, result: dict) -> None:
    """Replace the candidate's stored module 3.6 and 3.7 results with this one."""
    topic, coauthor = result["topic_variability"], result["coauthor_analysis"]
    topic_meta, coauthor_meta = topic.get("_meta", {}), coauthor["_meta"]

    replace_scores(
        candidate_id,
        TopicVariabilityScore(
            candidate_id=candidate_id,
            applicable=topic["applicable"],
            reason=topic["reason"],
            dominant_theme=topic["dominant_theme"],
            diversity_score=topic["diversity_score"],
            focus_type=topic["focus_type"],
            topic_trend=topic["topic_trend"],
            trend_explanation=topic["trend_explanation"],
            overall_interpretation=topic["overall_interpretation"],
            themes=json.dumps(topic["themes"]),
            total_publications=topic_meta.get("total_publications", 0),
            themes_identified=topic_meta.get("themes_identified", 0),
            id_coverage_ok=topic_meta.get("id_coverage_ok", True),
            missing_pub_ids=json.dumps(topic_meta.get("missing_pub_ids", [])),
            extra_pub_ids=json.dumps(topic_meta.get("extra_pub_ids", [])),
        ),
        CoauthorAnalysisScore(
            candidate_id=candidate_id,
            applicable=coauthor["applicable"],
            reason=coauthor["reason"],
            unique_coauthors=coauthor["unique_coauthors"],
            total_collaborations=coauthor["total_collaborations"],
            solo_papers=coauthor["solo_papers"],
            avg_authors_per_paper=coauthor["avg_authors_per_paper"],
            max_authors_in_one_paper=coauthor["max_authors_in_one_paper"],
            recurring_collaborators=coauthor["recurring_collaborators"],
            collaboration_style=coauthor["collaboration_style"],
            network_diversity_score=coauthor["network_diversity_score"],
            collaboration_type=coauthor["collaboration_type"],
            international_flag=coauthor["international_flag"],
            interpretation=coauthor["interpretation"],
            top_collaborators=json.dumps(coauthor["top_collaborators"]),
            all_coauthor_freq=json.dumps(coauthor_meta.get("all_coauthor_freq", {})),
            total_publications=coauthor_meta.get("total_publications", 0),
            candidate_name_used=coauthor_meta.get("candidate_name_used", ""),
            parse_warnings=json.dumps(coauthor_meta.get("parse_warnings", [])),
        ),
    )
