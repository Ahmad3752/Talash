"""Pins scoring and parsing results so a refactor cannot change them unnoticed.

The expected values in golden/scoring.json were recorded from the code as it was
before the 2026-12 refactor. If a score is meant to change, regenerate with
UPDATE_GOLDEN=1 and review the JSON diff.
"""

import json
import os
from copy import deepcopy
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from talash import cv_extraction, cv_parsing, edu_scores, qs_ranker, summarizers
from talash import experience_skill_score as exp
from talash import research_enrichment as enrichment
from talash import research_scores as research
from talash import tvs_ccs_score as tvs

from . import sample_data as data

GOLDEN_PATH = Path(__file__).parent / "golden" / "scoring.json"

CORE_ROWS = pd.DataFrame(
    [
        [" Example Conference on Things", "EXC", "A*"],
        ["International Symposium on Sample Systems", "ISSS", "B"],
        ["European Meeting of Examples", "EME", "C"],
    ],
    columns=["Conference", "Acronym", "Rank"],
)


def _education(education, experience=(), **extra):
    return edu_scores.score_education(
        {"candidate_id": "cv_x", "name": "Jane Sample", "education": education, "experience": list(experience), **extra}
    )


def _experience(experience, education, skill_analysis=None):
    timeline = exp.analyse_timeline(experience, education)
    career = exp.analyse_career(experience)
    s38 = exp.score_38(timeline, career, experience, education)
    s39 = exp.score_39(skill_analysis)
    return {
        "timeline": timeline,
        "career": career,
        "score_38": s38,
        "score_39": s39,
        "combined": exp.combine_scores(s38, s39),
        "email": exp.generate_inquiry_email("Jane Sample", None, timeline, career, skill_analysis),
    }


def _research(pubs, books=(), patents=(), students=()):
    return research.score_research(
        {"id": 1, "candidate_id": "cv_x", "name": "Jane Sample", "publications": pubs, "books": list(books),
         "patents": list(patents), "supervised_students": list(students)}
    )


def _overall(education, research_result, experience, tvs_result):
    summary = summarizers.generate_overall_summary(
        "Jane Sample",
        "cv_x",
        {
            "education": summarizers.generate_education_report(education),
            "research": summarizers.generate_research_report(research_result),
            "experience": summarizers.generate_experience_skills_report(experience),
            "tvs_ccs": summarizers.generate_tvs_ccs_report(tvs_result),
        },
    )
    keep = ("overall_score", "overall_grade", "overall_percentage", "module_summary", "summary_interpretation",
            "top_strengths", "recommendations")
    return {key: summary[key] for key in keep}


def case_education_full():
    return _education(data.EDUCATION_FULL, data.EXPERIENCE_ACADEMIC, email="a@example.com", phone="123")


def case_education_declining():
    return _education(data.EDUCATION_DECLINING, data.EXPERIENCE_MESSY)


def case_education_empty():
    return _education([])


def case_normalize_education():
    rows = [
        {"cgpa": 3.2, "cgpa_scale": 4.0}, {"cgpa": 3.2, "cgpa_scale": None}, {"cgpa": 4.5, "cgpa_scale": None},
        {"percentage": 71.239}, {"percentage": 60, "cgpa": 3.9}, {"degree": "PhD"},
    ]
    return cv_extraction.normalize_education(rows)


def case_clean_nulls():
    return cv_extraction.clean_nulls({"a": "N/A", "b": ["x", {"c": " Present "}], "d": 0, "e": "-", "f": "ok"})


def case_extraction_validators():
    return [
        cv_extraction.DegreeRecord(degree="BS", start_year="Sept 2004", end_year="n/a", cgpa="3.5/4.0", percentage="81%"),
        cv_extraction.DegreeRecord(start_year="soon", cgpa="unknown"),
        cv_extraction.ExperienceRecord(start_date="Sep-2017", end_date="Present"),
        cv_extraction.ExperienceRecord(start_date="2017 March", end_date="2019-4"),
        cv_extraction.ExperienceRecord(start_date="2015", end_date="whenever"),
        cv_extraction.Publication(title="T", year="2019 (accepted)"),
    ]


def case_boundaries():
    pages = [data.CV_PAGE, data.CONTINUATION_PAGE, data.CV_PAGE_TWO, "", "short", "   ", data.CONTINUATION_PAGE]
    cvs = cv_parsing.detect_cv_boundaries(pages)
    return [[len(cv), cv_parsing.cv_id_for(cv).removeprefix("cv_")] for cv in cvs]


def case_institutions():
    scorer = qs_ranker.InstitutionQualityScorer(llm_caller=None)
    names = ["University of Oxford", "COMSATS University Islamabad", "Imaginary Institute of Nowhere", "UCL",
             "National University of Modern Languages", "University of Engineering and Technology Lahore", "Unknown"]
    return {name: vars(scorer.score_full(name)) for name in names}


def case_institution_llm_replies():
    replies = {
        "plain": '{"score": 14, "tier": 2, "reason": "ok"}',
        "fenced": '```json\n{"score": 9, "tier": 2}\n```',
        "garbage": "I would say quite good",
    }
    return {
        key: vars(qs_ranker.InstitutionQualityScorer(lambda s, u, r=reply: r).score_full("Imaginary Institute of Nowhere"))
        for key, reply in replies.items()
    }


def case_research_mixed():
    books = [{"title": "B", "authorship_role": "co_author"}, {"title": "C", "authorship_role": None}]
    patents = [{"patent_number": "US1"}, {"patent_number": None}]
    students = [{"level": "PhD"}, {"level": "MS"}, {"level": None}]
    return _research(data.PUBLICATIONS, books, patents, students)


def case_research_capped():
    pubs = [dict(data.JOURNAL_Q1, id=i, authors=f"Jane Sample, Person {i}, Other {i}") for i in range(12)]
    return _research(pubs, students=[{"level": "PhD"}] * 9)


def case_research_empty():
    return _research([])


def case_research_helpers():
    venues = ["Example Conference (EXC)", "isss", "2019 European Meeting of Examples", "3rd Totally Different Gathering"]
    authors = [{"given": "Jane", "family": "Sample", "sequence": "first", "affiliation": [{"name": "Corresponding"}]},
               {"given": "Omar", "family": "Writer", "sequence": "additional"}]
    return {
        "core": [enrichment._get_core_rank(v, CORE_ROWS) for v in venues],
        "maturity": [enrichment._build_maturity(o, y, 2026) for o, y in
                     [(None, 1990), (None, 2012), (None, 2020), ("3rd", 2024), ("25th", None), ("12th", None),
                      ("6th", None), ("2nd", None), (None, None)]],
        "ordinal": [enrichment._extract_ordinal(v) for v in ["The 12th Conf", "2nd ACM", "Conf 2019"]],
        "roles": [enrichment._detect_role(authors, n) for n in ["Jane Sample", "Omar Writer", "Nobody Here", "", None]],
        "indexing": [enrichment._detect_conference_indexing(v) for v in
                     ["IEEE Radar", "International Conference on X", "Local Meeting", "Lecture Notes Y"]],
    }


def case_experience_academic():
    return _experience(data.EXPERIENCE_ACADEMIC, data.EDUCATION_FULL)


def case_experience_messy():
    return _experience(data.EXPERIENCE_MESSY, data.EDUCATION_DECLINING)


def case_experience_empty():
    return _experience([], [])


def case_seniority():
    roles = ["Research Assistant", "Associate Professor", "Vice President", "Junior Analyst", "Team Lead",
             "Managing Director", "Chief Engineer", "Head of Department", "", None, "Gardener"]
    return [[role, exp._job_seniority(role)] for role in roles]


def _fake_llm(reply):
    return lambda *args, **kwargs: SimpleNamespace(content=reply)


def case_skills(monkeypatch):
    monkeypatch.setattr(exp, "litellm_chat", _fake_llm(data.SKILL_LLM_REPLY))
    skills = [{"skill_name": "Python", "inferred": False}, {"skill_name": "Welding", "inferred": False}]
    analysis = exp.analyse_skills(skills, data.EXPERIENCE_ACADEMIC, data.PUBLICATIONS)
    return {"analysis": analysis, "scored": _experience(data.EXPERIENCE_ACADEMIC, data.EDUCATION_FULL, analysis)}


def case_skills_not_applicable():
    return [exp.analyse_skills([], [], []), exp.analyse_skills([{"skill_name": "X", "inferred": True}], [], [])]


def case_topics(monkeypatch):
    monkeypatch.setattr(tvs, "litellm_chat", _fake_llm(data.TOPIC_LLM_REPLY))
    return tvs.analyse_topic_variability(data.PUBLICATIONS)


def case_coauthors():
    pubs = [*data.PUBLICATIONS, {"id": 15, "title": "No Authors", "authors": None}]
    return [
        tvs.analyse_coauthors(pubs, "Jane Sample"),
        tvs.analyse_coauthors([], "Jane Sample"),
        tvs.analyse_coauthors(pubs, None),
    ]


def case_overall():
    education = {"score": 82, "grade": "GOOD", "base_total": 78, "bonus": 4,
                 "components": case_education_full()["components"]}
    research_result = {"score": 71.3, "grade": "SATISFACTORY", "counts": {"total_publications": 6},
                       "components": {"authorship_strength": 12, "research_collaboration": 13,
                                      "publication_quality": 21, "conference_maturity": 4,
                                      "supervision_record": 0, "patents_books": 5},
                       "warnings": ["w1"], "recommendations": ["r1", "r2"]}
    experience = {"final_score": 63.5, "grade": "SATISFACTORY",
                  "module_38": {"score": 42.0, "max": 60, "components": {"role_seniority": 9, "domain_continuity": 7}},
                  "module_39": {"applicable": True, "score": 21.5}, "timeline_flags": ["flag"]}
    tvs_result = {"module_36": {"applicable": True, "diversity_score": 4.3, "focus_type": "broad_specialist",
                                "themes_count": 2},
                  "module_37": {"applicable": True, "network_diversity_score": 8.8, "unique_coauthors": 9,
                                "recurring_collaborators": 2}}
    return [
        _overall(education, research_result, experience, tvs_result),
        _overall({"error": "x"}, {"error": "x"}, {"error": "x"}, {"error": "x"}),
    ]


CASES = {name[5:]: fn for name, fn in list(globals().items()) if name.startswith("case_")}


class FrozenDate(date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 1)


@pytest.fixture(autouse=True)
def frozen_inputs(monkeypatch):
    monkeypatch.setattr(exp, "_today", FrozenDate.today)
    monkeypatch.setattr(edu_scores, "date", FrozenDate)
    scorer = qs_ranker.InstitutionQualityScorer(llm_caller=None)
    monkeypatch.setattr(edu_scores, "get_scorer", lambda: scorer)


def _to_plain(value):
    return json.loads(json.dumps(value, default=lambda o: o.model_dump()))


@pytest.mark.parametrize("name", sorted(CASES))
def test_matches_recorded_result(name, monkeypatch):
    case = CASES[name]
    takes_monkeypatch = case.__code__.co_argcount == 1
    actual = _to_plain(deepcopy(case(monkeypatch) if takes_monkeypatch else case()))

    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8")) if GOLDEN_PATH.exists() else {}
    if os.getenv("UPDATE_GOLDEN"):
        golden[name] = actual
        GOLDEN_PATH.parent.mkdir(exist_ok=True)
        GOLDEN_PATH.write_text(json.dumps(golden, indent=1, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        return
    assert actual == golden[name]
