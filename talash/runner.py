"""The CV pipeline: extract, store, score each module, then summarize.

One LangGraph run handles one CV. A module that fails is recorded as an error and
the others still run, but the CV is then not cached, so uploading it again
rescores it.

Command line: python -m talash.runner <pdf file or folder of PDFs>
"""

import argparse
import asyncio
import logging
import operator
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from . import edu_scores, experience_skill_score, qs_ranker, research_scores, summarizers, tvs_ccs_score
from .cv_extraction import extract_cv
from .cv_parsing import PDFError, extract_cvs
from .cv_storage import known_candidates, load_candidate, save_candidate
from .log_utils import configure_logging, log_failure
from .redis_cache import get_cached_candidate_id, mark_as_cached
from .settings import get_settings

logger = logging.getLogger(__name__)


class CVState(TypedDict, total=False):
    candidate_id: str
    cv_text:      str
    candidate:    dict
    education:    dict
    research:     dict
    experience:   dict
    tvs_ccs:      dict
    # Modules that failed or had to fall back to a default
    incomplete:   Annotated[list[str], operator.add]


# ============================================================================
# Nodes
# ============================================================================

def extract_and_store(state: CVState) -> dict:
    extracted = extract_cv(state["cv_text"])
    db_id = save_candidate(state["candidate_id"], extracted)
    return {"candidate": load_candidate(db_id)}


def _analysis_node(module: str, analyse: Callable):
    """Wrap `analyse(candidate) -> (report, complete)` so its failure stays in its module."""

    async def node(state: CVState) -> dict:
        try:
            report, complete = await analyse(state["candidate"])
        except Exception as exc:
            log_failure(logger, f"{module} analysis failed for {state['candidate_id']}", exc)
            return {module: {"error": "Analysis failed"}, "incomplete": [module]}
        return {module: report, "incomplete": [] if complete else [module]}

    return node


async def analyse_education(candidate: dict) -> tuple[dict, bool]:
    result = edu_scores.score_education(candidate)
    edu_scores.save_education_score(candidate["id"], result)
    report = {
        "score":      result["final_total"],
        "grade":      result["label"],
        "base_total": result["base_total"],
        "bonus":      result["bonus"],
        "components": result["components"],
    }
    method = result["components"]["institution_quality"]["method"]
    return report, method not in qs_ranker.FALLBACK_METHODS


async def analyse_research(candidate: dict) -> tuple[dict, bool]:
    result, complete = await research_scores.score_candidate_research(candidate)
    research_scores.save_research_score(candidate["id"], result)
    scores = {name: part["score"] for name, part in result["components"].items()}
    scores["patents_books"] = scores.pop("patents_&_books")
    report = {
        "score":           result["final_total"],
        "grade":           result["label"],
        "components":      scores,
        "counts":          result["counts"],
        "warnings":        result["warnings"],
        "recommendations": result["recommendations"],
    }
    return report, complete


async def analyse_experience(candidate: dict) -> tuple[dict, bool]:
    result = experience_skill_score.score_experience_and_skills(candidate)
    experience_skill_score.save_experience_and_skill_scores(candidate["id"], result)
    s38, s39 = result["score_38"], result["score_39"]
    report = {
        "final_score":    result["combined"]["final_score"],
        "grade":          result["combined"]["grade"],
        "module_38":      {"score": s38["raw"], "max": s38["max"], "components": s38["scores"]},
        "module_39":      {"applicable": s39["applicable"], "score": s39["raw"] if s39["applicable"] else None},
        "timeline_flags": result["timeline"]["flags"],
    }
    return report, not result["skill_analysis"].get("failed", False)


async def analyse_topics(candidate: dict) -> tuple[dict, bool]:
    result = tvs_ccs_score.score_topics_and_coauthors(candidate)
    tvs_ccs_score.save_topic_and_coauthor_scores(candidate["id"], result)
    topic = result["topic_variability"]
    report = {
        "module_36": {**topic, "themes_count": len(topic["themes"])},
        "module_37": result["coauthor_analysis"],
    }
    return report, not topic.get("failed", False)


def summarize(state: CVState) -> dict:
    candidate = state["candidate"]
    summary = summarizers.generate_overall_summary(
        candidate_name=candidate["name"] or "Unknown",
        candidate_id=state["candidate_id"],
        all_reports={
            "education":  summarizers.generate_education_report(state["education"]),
            "research":   summarizers.generate_research_report(state["research"]),
            "experience": summarizers.generate_experience_skills_report(state["experience"]),
            "tvs_ccs":    summarizers.generate_tvs_ccs_report(state["tvs_ccs"]),
        },
    )
    summarizers.save_summary(candidate["id"], summary)
    return {}


# ============================================================================
# Graph
# ============================================================================

def _build_graph():
    nodes = [
        ("extract_and_store",  extract_and_store),
        ("analyse_education",  _analysis_node("education", analyse_education)),
        ("analyse_research",   _analysis_node("research", analyse_research)),
        ("analyse_experience", _analysis_node("experience", analyse_experience)),
        ("analyse_topics",     _analysis_node("tvs_ccs", analyse_topics)),
        ("summarize",          summarize),
    ]
    graph = StateGraph(CVState)
    previous = START
    for name, node in nodes:
        graph.add_node(name, node)
        graph.add_edge(previous, name)
        previous = name
    graph.add_edge(previous, END)
    return graph.compile()


app = _build_graph()


# ============================================================================
# Running
# ============================================================================

def is_scored(candidate_id: str, cv_text: str) -> bool:
    """Whether this CV is already fully scored and stored, so it can be skipped."""
    return (
        get_cached_candidate_id(cv_text) == candidate_id
        and known_candidates([candidate_id]).get(candidate_id, False)
    )


def process_cv(candidate_id: str, cv_text: str) -> None:
    """Run the pipeline for one CV. Raises if it could not be extracted or stored."""
    if is_scored(candidate_id, cv_text):
        logger.info("%s is already scored, skipping", candidate_id)
        return

    state = asyncio.run(app.ainvoke({"candidate_id": candidate_id, "cv_text": cv_text, "incomplete": []}))

    if state["incomplete"]:
        logger.warning(
            "%s scored with incomplete modules: %s. Upload it again to rescore it.",
            candidate_id, ", ".join(state["incomplete"]),
        )
    else:
        mark_as_cached(cv_text, candidate_id)
        logger.info("%s scored", candidate_id)


def main(argv: list[str] | None = None) -> int:
    from .db_connect import init_db

    parser = argparse.ArgumentParser(description="Extract and score the CVs in a PDF, or in a folder of PDFs.")
    parser.add_argument("path", type=Path)
    path = parser.parse_args(argv).path

    configure_logging(get_settings().log_level)
    init_db()

    failed = 0
    for pdf_file in sorted(path.glob("*.pdf")) if path.is_dir() else [path]:
        try:
            cvs = extract_cvs(pdf_file.read_bytes())
        except PDFError as exc:
            logger.error("%s skipped: %s", pdf_file.name, exc)
            failed += 1
            continue
        for candidate_id, cv_text in cvs:
            try:
                process_cv(candidate_id, cv_text)
            except Exception as exc:
                log_failure(logger, f"{candidate_id} failed", exc)
                failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
