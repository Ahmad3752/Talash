"""Modules 3.2 to 3.5: research profile score.

Base components, 82 points in total:
  publication quality 35, authorship strength 20, collaboration 15,
  conference maturity 12, supervision 8
The base is rescaled to 100. Having any book adds 5 and having any patent adds 5,
so the final score can reach 110. Patents and books also get their own component
score out of 10, which is stored for information only.
"""

import json
import re
from typing import Optional

from .db_models import ResearchScore
from .research_enrichment import enrich_publications
from .score_storage import replace_scores

MAX_SCORES = {
    "publication_quality": 35,
    "authorship_strength": 20,
    "collaboration":       15,
    "conference_maturity": 12,
    "patents_books":       10,
    "supervision":         8,
}

MAX_BASE = 82  # everything above except patents_books


def _get_quartile(pub: dict) -> Optional[str]:
    q = str(pub.get("quartile") or "").strip().upper()
    return q if q in ("Q1", "Q2", "Q3", "Q4") else None


def _norm_role(pub: dict) -> str:
    role = str(pub.get("author_role") or pub.get("authorship_role") or "unknown").lower().strip()
    mapping = {
        "first":                   "first_author",
        "first_author":            "first_author",
        "corresponding":           "corresponding_author",
        "corresponding_author":    "corresponding_author",
        "first_corresponding":     "first_and_corresponding",
        "first_and_corresponding": "first_and_corresponding",
        "co_author":               "co_author",
        "coauthor":                "co_author",
        "co-author":               "co_author",
    }
    return mapping.get(role, "unknown")


def score_publication_quality(pubs: list) -> dict:
    MAX = MAX_SCORES["publication_quality"]
    reasons, warnings, scores = [], [], []

    for pub in [p for p in pubs if p.get("pub_type") == "journal"]:
        title = (pub.get("title") or "Untitled")[:55]
        q   = _get_quartile(pub)
        wos = pub.get("wos_indexed")
        sc  = pub.get("scopus_indexed")
        pts, note = 0.0, ""

        if   q == "Q1" and wos:          pts, note = 8.0, "Q1 + WoS"
        elif q == "Q1" and sc:           pts, note = 7.0, "Q1 + Scopus"
        elif q == "Q1":                  pts, note = 5.5, "Q1 (indexing unverified)"
        elif q == "Q2" and (wos or sc):  pts, note = 5.0, "Q2 + indexed"
        elif q == "Q2":                  pts, note = 4.0, "Q2 (indexing unverified)"
        elif q == "Q3" and (wos or sc):  pts, note = 3.0, "Q3 + indexed"
        elif q == "Q3":                  pts, note = 2.0, "Q3 (indexing unverified)"
        elif q == "Q4":                  pts, note = 1.0, "Q4"
        elif pub.get("is_legitimate"):   pts, note = 1.5, "Unranked but verified"
        else:                            pts, note = 0.5, "Unranked/unverified"

        scores.append(pts)
        reasons.append(f"Journal '{title}': {pts}pts [{note}]")

    for pub in [p for p in pubs if p.get("pub_type") == "conference"]:
        conf  = (pub.get("venue") or "Unknown")[:55]
        rank  = str(pub.get("core_rank") or "").strip().upper()
        proc  = str(pub.get("publisher") or "").upper()
        pts, note = 0.0, ""
        known = ["IEEE", "ACM", "SPRINGER", "ELSEVIER", "WILEY"]

        if   rank == "A*":                             pts, note = 8.0, "A* CORE"
        elif rank == "A":                              pts, note = 7.0, "A CORE"
        elif rank == "B":                              pts, note = 5.0, "B CORE"
        elif rank == "C":                              pts, note = 2.0, "C CORE"
        elif any(k in proc for k in known):            pts, note = 2.5, f"{proc} publisher"
        else:                                          pts, note = 0.5, "Unranked, unknown pub."

        scores.append(pts)
        reasons.append(f"Conf '{conf}': {pts}pts [{note}]")

    raw   = sum(scores)
    final = min(raw, MAX)
    if raw > MAX:
        reasons.append(f"Capped at {MAX} (raw={raw:.1f})")
    reasons.append(f"{len(scores)} papers total "
                   f"({sum(1 for p in pubs if p.get('pub_type')=='journal')} journal, "
                   f"{sum(1 for p in pubs if p.get('pub_type')=='conference')} conf)")

    return {"score": round(final, 1), "max": MAX, "reasons": reasons, "warnings": warnings}


def score_authorship_strength(pubs: list) -> dict:
    MAX = MAX_SCORES["authorship_strength"]
    ROLE_PTS = {
        "first_and_corresponding": 5.0,
        "first_author":            4.0,
        "corresponding_author":    3.0,
        "co_author":               1.0,
        "unknown":                 2.0,
    }
    reasons, warnings = [], []
    role_counts: dict[str, int] = {}
    total_pts = 0.0

    for pub in pubs:
        role = _norm_role(pub)
        pts  = ROLE_PTS.get(role, 1.0)
        total_pts += pts
        role_counts[role] = role_counts.get(role, 0) + 1
        if role == "unknown":
            warnings.append(f"'{(pub.get('title') or '')[:45]}': authorship unverified")

    # First-author bonus
    n = len(pubs)
    bonus, bonus_reason = 0.0, ""
    if n > 0:
        fa = role_counts.get("first_author", 0) + role_counts.get("first_and_corresponding", 0)
        r  = fa / n
        if   r == 1.0: bonus, bonus_reason = 3.0, f"All {n} papers as first author (+3)"
        elif r >= 0.6: bonus, bonus_reason = 2.0, f"{fa}/{n} first author (+2)"
        elif r >= 0.3: bonus, bonus_reason = 1.0, f"{fa}/{n} first author (+1)"

    raw   = total_pts + bonus
    final = min(raw, MAX)

    for role, count in sorted(role_counts.items()):
        pts   = ROLE_PTS.get(role, 1.0)
        label = role.replace("_", " ").title()
        note  = " [unverified  partial credit]" if role == "unknown" else ""
        reasons.append(f"{count} {label} = {count * pts:.0f}pts{note}")
    if bonus > 0:
        reasons.append(bonus_reason)
    if raw > MAX:
        reasons.append(f"Capped at {MAX} (raw={raw:.1f})")

    return {"score": round(final, 1), "max": MAX, "reasons": reasons, "warnings": warnings}


def score_collaboration(pubs: list, candidate_name: str) -> dict:
    MAX = MAX_SCORES["collaboration"]
    reasons, warnings = [], []

    if not pubs:
        return {"score": 2.0, "max": MAX,
                "reasons": ["No publications  grace 2 pts"],
                "warnings": ["No publication data"]}

    cand_last = (candidate_name or "").lower().split()[-1] if candidate_name else ""
    all_authors: set = set()
    for pub in pubs:
        for author in re.split(r'[;,]', pub.get("authors") or ""):
            author = author.strip()
            if author and not (cand_last and cand_last in author.lower()):
                all_authors.add(author.lower())

    unique_co = len(all_authors)
    totals    = []
    for pub in pubs:
        cnt = len([a for a in re.split(r'[;,]', pub.get("authors") or "") if a.strip()])
        totals.append(cnt)
    avg_authors = sum(totals) / len(totals) if totals else 1

    has_intl = any(
        len([a for a in re.split(r'[;,]', p.get("authors") or "") if a.strip()]) >= 5
        for p in pubs
    )

    if   unique_co >= 10: base, label = 13.0, "High"
    elif unique_co >= 6:  base, label = 10.0, "Good"
    elif unique_co >= 3:  base, label = 7.0,  "Moderate"
    elif unique_co >= 1:  base, label = 4.0,  "Limited"
    else:                 base, label = 2.0,  "Solo/minimal"

    intl_bonus = 2.0 if has_intl else 0.0
    raw   = base + intl_bonus
    final = min(raw, MAX)

    reasons.append(f"{label} collaboration: {unique_co} unique co-authors, "
                   f"avg {avg_authors:.1f} authors/paper")
    if has_intl:
        reasons.append("International collaboration detected (+2 pts)")
    if raw > MAX:
        reasons.append(f"Capped at {MAX} (raw={raw:.1f})")

    return {"score": round(final, 1), "max": MAX, "reasons": reasons, "warnings": warnings}


def score_conference_maturity(pubs: list) -> dict:
    MAX = MAX_SCORES["conference_maturity"]
    reasons, warnings = [], []
    conf_pubs = [p for p in pubs if p.get("pub_type") == "conference"]

    if not conf_pubs:
        return {"score": 0.0, "max": MAX,
                "reasons": ["No conference papers  0 pts"], "warnings": []}

    MATURITY_PTS = {
        "mature": 2.5, "established": 2.0,
        "growing": 1.5, "newer": 1.0, "unknown": 1.5,
    }
    total = 0.0
    for pub in conf_pubs:
        conf = (pub.get("venue") or "Unknown")[:55]
        mat_label = str((pub.get("maturity") or {}).get("maturity_label") or "").lower()
        cat = next((k for k in MATURITY_PTS if k in mat_label), "unknown")
        if cat == "unknown":
            warnings.append(f"'{conf}': maturity unknown (partial 1.5 pts)")
        pts = MATURITY_PTS[cat]
        total += pts
        reasons.append(f"'{conf}': {mat_label or 'unknown'}  {pts}pts")

    final = min(total, MAX)
    if total > MAX:
        reasons.append(f"Capped at {MAX} (raw={total:.1f})")
    return {"score": round(final, 1), "max": MAX, "reasons": reasons, "warnings": warnings}


def score_patents_books(patents: list, books: list) -> dict:
    MAX = MAX_SCORES["patents_books"]
    reasons, warnings, total = [], [], 0.0

    for patent in (patents or []):
        num = patent.get("patent_number") or ""
        if num.strip():
            pts = 5.0; reasons.append(f"Granted patent '{num}': {pts}pts")
        else:
            pts = 2.0; reasons.append("Patent (pending/unverified): 2pts")
            warnings.append("Patent number missing  treated as pending")
        total += pts

    for book in (books or []):
        role = str(book.get("authorship_role") or "").lower()
        if role in ("sole", "lead") or ("author" in role and "co" not in role):
            pts = 6.0; reasons.append(f"Authored book: {pts}pts")
        elif "edit" in role or "co" in role:
            pts = 4.0; reasons.append("Edited/co-authored book: 4pts")
        elif "chapter" in role:
            pts = 2.0; reasons.append("Book chapter: 2pts")
        else:
            pts = 2.0; reasons.append("Book (role unspecified): 2pts [partial]")
            warnings.append("Book authorship role not specified")
        total += pts

    if not patents and not books:
        reasons.append("No patents or books  0 pts")

    final = min(total, MAX)
    if total > MAX:
        reasons.append(f"Capped at {MAX}")
    return {"score": round(final, 1), "max": MAX, "reasons": reasons, "warnings": warnings}


def score_supervision(supervised_students: list) -> dict:
    MAX = MAX_SCORES["supervision"]
    LEVEL_PTS = {
        "phd": 1.5, "doctorate": 1.5,
        "ms": 1.0, "mphil": 1.0, "msc": 1.0, "postgrad": 1.0,
        "undergrad": 0.5, "bs": 0.5, "bsc": 0.5, "honors": 0.5,
    }
    reasons, warnings, total = [], [], 0.0
    level_counts: dict[str, int] = {}

    if not supervised_students:
        return {"score": 0.0, "max": MAX,
                "reasons": ["No supervision records  0 pts (may be unrecorded)"],
                "warnings": ["No supervised students in database"]}

    for s in supervised_students:
        lvl = str(s.get("level") or "").lower()
        pts = LEVEL_PTS.get(lvl, 0.5)
        total += pts
        level_counts[lvl] = level_counts.get(lvl, 0) + 1

    for lvl, cnt in sorted(level_counts.items()):
        pts = LEVEL_PTS.get(lvl, 0.5)
        reasons.append(f"{cnt} {lvl.upper()} = {cnt*pts:.1f}pts")

    final = min(total, MAX)
    if total > MAX:
        reasons.append(f"Capped at {MAX}")
    return {"score": round(final, 1), "max": MAX, "reasons": reasons, "warnings": warnings}


def _build_recommendations(components: dict, pubs: list) -> list:
    recs = []
    if components.get("publication_quality", {}).get("score", 0) < 21:
        recs.append("Target Q1/Q2 Scopus-indexed journals to improve publication quality")
    missing_doi = sum(1 for p in pubs if not p.get("doi"))
    if missing_doi:
        recs.append(f"Add valid DOIs for {missing_doi} publication(s)  improves authorship detection")
    if components.get("authorship_strength", {}).get("score", 0) < 12:
        recs.append("Increase first-author publications to demonstrate research leadership")
    conf_pubs = [p for p in pubs if p.get("pub_type") == "conference"]
    if not conf_pubs:
        recs.append("Consider publishing in A/B-ranked CORE conferences")
    elif components.get("conference_maturity", {}).get("score", 0) < 4.8:
        recs.append("Target established/mature conference series (10+ year history)")
    if components.get("supervision_record", {}).get("score", 0) == 0:
        recs.append("Document supervised students (PhD/MS/BS) in the database")
    if components.get("patents_&_books", {}).get("score", 0) == 0:
        recs.append("Document patents or book chapters in the database")
    if components.get("research_collaboration", {}).get("score", 0) < 7.5:
        recs.append("Expand collaboration network  especially international partners")
    return recs


def _research_grade(score: float) -> str:
    if score >= 100: return "EXCEPTIONAL"
    if score >= 90:  return "EXCELLENT"
    if score >= 77:  return "GOOD"
    if score >= 65:  return "SATISFACTORY"
    if score >= 49:  return "DEVELOPING"
    return "WEAK"


def score_research(candidate_data: dict) -> dict:
    """Score an enriched research profile. See the module docstring for the rubric."""
    name  = candidate_data.get("name", "Unknown")
    pubs  = candidate_data.get("publications", [])
    pats  = candidate_data.get("patents", [])
    books = candidate_data.get("books", [])
    sup   = candidate_data.get("supervised_students", [])

    base_components = {
        "publication_quality":    score_publication_quality(pubs),
        "authorship_strength":    score_authorship_strength(pubs),
        "research_collaboration": score_collaboration(pubs, name),
        "conference_maturity":    score_conference_maturity(pubs),
        "supervision_record":     score_supervision(sup),
    }
    base_total = min(sum(part["score"] for part in base_components.values()), MAX_BASE)
    normalized_score = round((base_total / MAX_BASE) * 100.0, 1)

    bonus_books = 5.0 if books else 0.0
    bonus_patents = 5.0 if pats else 0.0
    final_total = round(normalized_score + bonus_books + bonus_patents, 1)

    components = {**base_components, "patents_&_books": score_patents_books(pats, books)}

    return {
        "candidate_id": candidate_data.get("candidate_id", ""),
        "name":         name,
        "id":           candidate_data.get("id", 0),
        "components":   components,
        "base_score":         round(base_total, 1),
        "max_base":           MAX_BASE,
        "normalized_score":   normalized_score,
        "bonus_breakdown": {
            "books":         {"present": bool(books), "count": len(books), "bonus": bonus_books},
            "patents":       {"present": bool(pats), "count": len(pats), "bonus": bonus_patents},
            "total_bonuses": bonus_books + bonus_patents,
        },
        "base_total":   base_total,
        "final_total":  final_total,
        "label":        _research_grade(final_total),
        "warnings":     [w for part in base_components.values() for w in part["warnings"]],
        "recommendations": _build_recommendations(components, pubs),
        "counts": {
            "total_publications":      len(pubs),
            "total_journal_papers":    sum(1 for p in pubs if p.get("pub_type") == "journal"),
            "total_conference_papers": sum(1 for p in pubs if p.get("pub_type") == "conference"),
            "total_books":             len(books),
            "total_patents":           len(pats),
            "total_supervised_students": len(sup),
        },
    }


async def score_candidate_research(candidate: dict) -> tuple[dict, bool]:
    """Enrich and score one candidate loaded by cv_storage.load_candidate.

    The flag is False when a lookup service was unavailable, which can only make
    the score too low.
    """
    publications, complete = await enrich_publications(candidate["publications"], candidate["name"])
    return score_research({**candidate, "publications": publications}), complete


def save_research_score(candidate_id: int, result: dict) -> None:
    """Replace the candidate's stored research score with this result."""
    components, counts = result["components"], result["counts"]
    replace_scores(candidate_id, ResearchScore(
        candidate_id=candidate_id,
        publication_quality_score=float(components["publication_quality"]["score"]),
        authorship_strength_score=float(components["authorship_strength"]["score"]),
        research_collaboration_score=float(components["research_collaboration"]["score"]),
        conference_maturity_score=float(components["conference_maturity"]["score"]),
        patents_books_score=float(components["patents_&_books"]["score"]),
        supervision_record_score=float(components["supervision_record"]["score"]),
        raw_score=float(result["final_total"]),
        grade=result["label"],
        **counts,
        reasons=json.dumps({name: part["reasons"] for name, part in components.items()}),
        warnings=json.dumps(result["warnings"]),
        recommendations=json.dumps(result["recommendations"]),
    ))
