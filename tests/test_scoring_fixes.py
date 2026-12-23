"""Scoring bugs that were fixed on purpose. Unchanged scores are pinned in test_scoring_golden.py."""

from types import SimpleNamespace

import pytest

from talash import experience_skill_score as exp
from talash import qs_ranker, research_scores, summarizers
from talash import tvs_ccs_score as tvs


def job(start, end, role="Engineer", company="Alpha Ltd"):
    return {"role": role, "company": company, "start_date": start, "end_date": end, "employment_type": None,
            "description": None}


@pytest.fixture(scope="module")
def scorer():
    return qs_ranker.InstitutionQualityScorer(llm_caller=None)


@pytest.mark.parametrize(
    "name",
    ["Government College University", "University of Sargodha", "Bahria University",
     "University of Engineering and Technology Peshawar", "FAST National University of Computer and Emerging Sciences"],
)
def test_similar_names_are_not_credited_with_a_ranking(scorer, name):
    """These used to be scored as Ege, Salford, Bar-Ilan, UET Lahore and NUS."""
    assert scorer.score_full(name).method in qs_ranker.FALLBACK_METHODS


@pytest.mark.parametrize(
    ("name", "ranked_as"),
    [
        ("University of Oxford", "University of Oxford"),
        ("Massachusetts Institute of Technology", "Massachusetts Institute of Technology"),
        ("National University of Singapore", "National University of Singapore"),
        ("Comsat", "COMSATS University Islamabad"),  # used to be Osaka
        ("Indian Institute of Technology Hyderabad", "Indian Institute of Technology Hyderabad"),
        ("National University of Modern Languages", "National University of Modern Languages"),
        ("National University of Sciences and Technology", "National University of Sciences"),
    ],
)
def test_ranked_universities_match_their_own_row(scorer, name, ranked_as):
    assert f"Matched: {ranked_as}" in scorer.score_full(name).reason


@pytest.mark.parametrize(
    ("reply", "score", "tier"), [('{"score": 95, "tier": 9}', 20, 3), ('{"score": -3, "tier": 0}', 4, 1)]
)
def test_institution_score_from_the_llm_is_limited(reply, score, tier):
    result = qs_ranker.InstitutionQualityScorer(lambda system, user: reply).score_full("Imaginary Institute")
    assert (result.score, result.tier) == (score, tier)


def test_time_covered_by_a_longer_job_is_not_a_gap():
    jobs = [job("2000-01", "2020-01"), job("2002-01", "2003-01"), job("2010-01", "2011-01")]
    timeline = exp.analyse_timeline(jobs, [])
    assert timeline["gaps"] == []
    assert not any("GAP" in flag for flag in timeline["flags"])


def test_gap_after_a_longer_job_is_measured_from_its_end():
    jobs = [job("2000-01", "2016-01"), job("2005-01", "2006-01"), job("2020-01", "2021-01")]
    gaps = exp.analyse_timeline(jobs, [])["gaps"]
    assert [(gap["period"], gap["months"]) for gap in gaps] == [("2016-01  2020-01", 48)]


def test_education_without_dates_does_not_break_the_timeline():
    """One undated degree used to raise TypeError and lose the whole experience score."""
    jobs = [job("2010-01", "2011-01"), job("2015-01", "2016-01")]
    undated = {"degree": "BS", "institution": "X", "start_year": None, "end_year": None}
    timeline = exp.analyse_timeline(jobs, [undated])
    assert timeline["edu_overlaps"] == []
    assert timeline["gaps"][0]["justified"] is False


def test_job_without_a_title_or_company():
    timeline = exp.analyse_timeline([job("2010", "2012", None, None), job("2011", "2013")], [])
    assert timeline["job_overlaps"][0]["job_a"] == "? @ ?"


@pytest.mark.parametrize(
    ("role", "level"), [("Internal Auditor", 2), ("Intern", 1), ("Summer Internship", 1), ("Programmer", 3), ("Program Director", 5)]
)
def test_seniority_uses_whole_words(role, level):
    assert exp._job_seniority(role) == level


@pytest.mark.parametrize(("role", "points"), [("sole", 6.0), ("lead", 6.0), ("co_author", 4.0), ("contributing", 4.0), (None, 2.0)])
def test_book_roles_from_the_extraction_schema_are_recognised(role, points):
    result = research_scores.score_patents_books([], [{"title": "B", "authorship_role": role}])
    assert result["score"] == points


def test_failed_llm_calls_are_flagged(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("All LLM providers failed")

    monkeypatch.setattr(exp, "litellm_chat", broken)
    monkeypatch.setattr(tvs, "litellm_chat", broken)
    skills = exp.analyse_skills([{"skill_name": "Python", "inferred": False}], [], [])
    topics = tvs.analyse_topic_variability([{"id": 1, "title": "A"}, {"id": 2, "title": "B"}])
    assert skills["failed"] and topics["failed"]
    assert "failed" not in exp.analyse_skills([], [], [])


def test_topic_diversity_from_the_llm_is_limited(monkeypatch):
    from .sample_data import PUBLICATIONS, TOPIC_LLM_REPLY

    text = TOPIC_LLM_REPLY.replace("4.26", "42.6")
    monkeypatch.setattr(tvs, "litellm_chat", lambda *a, **k: SimpleNamespace(content=text))
    assert tvs.analyse_topic_variability(PUBLICATIONS)["diversity_score"] == 10


def test_report_maxima_match_what_each_module_can_score():
    limits = research_scores.MAX_SCORES
    report = summarizers.generate_research_report({
        "score": 100, "grade": "EXCEPTIONAL",
        "components": {**limits, "research_collaboration": limits["collaboration"],
                       "supervision_record": limits["supervision"]},
    })
    assert [part["score"] for part in report["components"]] == [part["max"] for part in report["components"]]
    assert "Exceptional research profile" in report["interpretation"]


@pytest.mark.parametrize("grade", ["STRONG", "GOOD", "SATISFACTORY", "WEAK"])
def test_every_experience_grade_has_its_own_explanation(grade):
    result = {"final_score": 70, "grade": grade, "module_38": {"score": 40, "max": 60, "components": {}},
              "module_39": {"applicable": False, "score": None}, "timeline_flags": []}
    texts = {g: summarizers.generate_experience_skills_report({**result, "grade": g})["interpretation"]
             for g in ("STRONG", "GOOD", "SATISFACTORY", "WEAK")}
    assert len(set(texts.values())) == 4
    assert texts[grade]
