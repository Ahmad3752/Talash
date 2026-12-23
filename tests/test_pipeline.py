"""The whole pipeline with every outside service faked."""

import json
from types import SimpleNamespace

import pytest

from talash import cv_extraction, edu_scores, runner, tvs_ccs_score
from talash import experience_skill_score as exp
from talash import research_enrichment as enrichment
from talash.cv_extraction import CVExtraction
from talash.cv_storage import degree_level_for, known_candidates, load_candidate, save_candidate
from talash.db_connect import get_session
from talash.db_models import Candidate, CVSummary

from .sample_data import CV_PAGE, SKILL_LLM_REPLY, TOPIC_LLM_REPLY

EXTRACTED = {
    "personal_info": {"name": "Jane Sample", "email": "jane@example.com", "phone": "N/A"},
    "education": [
        {"degree": "B.Sc. (Hons)", "field": "Computer Science", "institution": "Imaginary Institute", "start_year": 2004,
         "end_year": 2008, "cgpa": 3.5, "cgpa_scale": 4},
        {"degree": "Ph.D.", "field": "Computer Science", "institution": "Imaginary Institute", "end_year": 2015},
    ],
    "experience": [
        {"company": "Example University", "role": "Lecturer", "start_date": "Sep 2008", "end_date": "2012"},
        {"company": None, "role": "Assistant Professor", "start_date": "2012-02", "end_date": "Present"},
    ],
    "skills": ["Python", "Welding"],
    "publications": [
        {"type": "journal", "title": "A Study", "venue": "Journal of Samples", "year": 2019, "issn": "1234-5678",
         "authors": ["Jane Sample", "Omar Writer"]},
        {"type": "conference", "title": "Fast Search", "venue": "Example Conference", "year": 2021,
         "authors": ["Omar Writer", "Jane Sample"]},
    ],
    "books": [{"title": "Samples", "authorship_role": "sole", "authors": ["Jane Sample"]}],
    "patents": [{"title": "Sampler", "patent_number": "US1", "inventors": ["Jane Sample", "Omar Writer"]}],
    "supervised_students": [{"student_name": "A. Student", "level": "PhD", "role": "main"}],
}


class FakeApi:
    """Stands in for research_enrichment.ResearchApi."""

    def __init__(self, session):
        self.incomplete = False

    async def get_json(self, url, **kwargs):
        return {}

    async def get_wos_page(self, issn):
        return ""


@pytest.fixture
def services(database, fake_redis, monkeypatch):
    """Every outside service answering normally. Tests change `replies` to break one."""
    replies = SimpleNamespace(
        extraction=lambda: CVExtraction.model_validate(EXTRACTED),
        skills=lambda: SKILL_LLM_REPLY,
        topics=lambda: TOPIC_LLM_REPLY,
        institution=lambda: '{"score": 12, "tier": 2, "reason": "ok"}',
        extraction_calls=0,
    )

    def extract(prompt):
        replies.extraction_calls += 1
        return replies.extraction()

    monkeypatch.setattr(cv_extraction, "_extraction_model", lambda: SimpleNamespace(invoke=extract))
    monkeypatch.setattr(exp, "litellm_chat", lambda prompt: SimpleNamespace(content=replies.skills()))
    monkeypatch.setattr(tvs_ccs_score, "litellm_chat", lambda *a, **k: SimpleNamespace(content=replies.topics()))
    monkeypatch.setattr(edu_scores, "_ask_llm", lambda system, user: replies.institution())
    edu_scores.get_scorer.cache_clear()
    monkeypatch.setattr(enrichment, "ResearchApi", FakeApi)
    replies.cache = fake_redis.data
    yield replies
    edu_scores.get_scorer.cache_clear()


def stored_candidate():
    with get_session() as session:
        candidate = session.query(Candidate).one()
        scores = {
            name: len(getattr(candidate, name))
            for name in ("education_scores", "research_scores", "professional_experience_scores",
                         "skill_alignment_scores", "topic_variability_scores", "coauthor_analysis_scores")
        }
        return candidate.id, scores, json.loads(candidate.cv_summary.summary_data)


def fail(message="service down"):
    raise RuntimeError(message)


def test_full_run_stores_every_score_and_caches_the_cv(services):
    runner.process_cv("cv_1", CV_PAGE)

    db_id, scores, summary = stored_candidate()
    assert set(scores.values()) == {1}
    assert [m["grade"] for m in summary["module_summary"] if m["grade"] in ("INCOMPLETE", "N/A")] == []
    assert 0 < summary["overall_score"] <= 100
    assert list(services.cache.values()) == ["cv_1"]

    candidate = load_candidate(db_id)
    assert candidate["phone"] is None
    assert [e["degree_level"] for e in candidate["education"]] == ["undergrad", "doctorate"]
    assert candidate["education"][0]["normalized_percentage"] == 87.5
    assert [(e["start_date"], e["end_date"]) for e in candidate["experience"]] == [("2008-09", "2012"), ("2012-02", None)]
    assert candidate["publications"][0]["authors"] == "Jane Sample, Omar Writer"
    assert (candidate["publications"][1]["pub_type"], candidate["books"][0]["authorship_role"]) == ("conference", "sole")


def test_scored_cv_is_skipped(services):
    runner.process_cv("cv_1", CV_PAGE)
    runner.process_cv("cv_1", CV_PAGE)
    assert services.extraction_calls == 1


def test_cached_cv_is_scored_again_if_its_row_was_deleted(services):
    """The cache alone used to decide, so a deleted candidate could never be uploaded again."""
    runner.process_cv("cv_1", CV_PAGE)
    with get_session() as session, session.begin():
        session.delete(session.query(Candidate).one())
    runner.process_cv("cv_1", CV_PAGE)
    assert services.extraction_calls == 2
    assert set(stored_candidate()[1].values()) == {1}


def test_scoring_again_replaces_the_old_rows(services):
    runner.process_cv("cv_1", CV_PAGE)
    first_id = stored_candidate()[0]
    services.cache.clear()
    runner.process_cv("cv_1", CV_PAGE)
    db_id, scores, _ = stored_candidate()
    assert db_id == first_id
    assert set(scores.values()) == {1}


@pytest.mark.parametrize("service", ["skills", "topics", "institution"])
def test_failed_llm_call_keeps_other_scores_but_is_not_cached(services, service):
    """These CVs used to be cached with a zero or default score for good."""
    setattr(services, service, fail)
    runner.process_cv("cv_1", CV_PAGE)
    assert set(stored_candidate()[1].values()) == {1}
    assert services.cache == {}


def test_lookup_outage_is_not_cached(services, monkeypatch):
    class Unavailable(FakeApi):
        async def get_json(self, url, **kwargs):
            self.incomplete = True
            return {}

    monkeypatch.setattr(enrichment, "ResearchApi", Unavailable)
    runner.process_cv("cv_1", CV_PAGE)
    assert services.cache == {}


def test_crash_in_one_module_does_not_lose_the_others(services, monkeypatch, caplog):
    monkeypatch.setattr(edu_scores, "score_education", lambda candidate: fail(candidate["name"]))
    runner.process_cv("cv_1", CV_PAGE)

    _, scores, summary = stored_candidate()
    assert scores["education_scores"] == 0
    assert scores["research_scores"] == scores["skill_alignment_scores"] == 1
    assert summary["module_summary"][0]["grade"] == "INCOMPLETE"
    assert services.cache == {}
    assert "education analysis failed for cv_1: RuntimeError" in caplog.text
    assert "Jane Sample" not in caplog.text


def test_failed_extraction_raises_and_stores_nothing(services):
    services.extraction = fail
    with pytest.raises(RuntimeError):
        runner.process_cv("cv_1", CV_PAGE)
    assert known_candidates(["cv_1"]) == {}
    assert services.cache == {}


def test_failed_save_keeps_the_previous_scores(services, monkeypatch):
    runner.process_cv("cv_1", CV_PAGE)
    db_id, _, before = stored_candidate()

    with pytest.raises(Exception, match="NOT NULL|constraint"):
        from talash.score_storage import replace_scores
        replace_scores(db_id, CVSummary(candidate_id=None, overall_score=1.0))
    assert stored_candidate()[2] == before


def test_command_line_reports_failures(services, make_pdf, tmp_path):
    (tmp_path / "cv.pdf").write_bytes(make_pdf(CV_PAGE))
    assert runner.main([str(tmp_path)]) == 0
    services.cache.clear()
    services.extraction = fail
    assert runner.main([str(tmp_path / "cv.pdf")]) == 1


def test_command_line_skips_an_unreadable_file(services, make_pdf, tmp_path):
    (tmp_path / "a_bad.pdf").write_bytes(b"%PDF-1.7 but nothing else")
    (tmp_path / "b_good.pdf").write_bytes(make_pdf(CV_PAGE))
    assert runner.main([str(tmp_path)]) == 1
    assert services.extraction_calls == 1


def test_candidate_without_any_details_can_be_scored(services):
    services.extraction = lambda: CVExtraction()
    services.skills = services.topics = fail
    runner.process_cv("cv_1", CV_PAGE)
    assert 0 <= stored_candidate()[2]["overall_score"] <= 100


def test_updating_a_candidate_replaces_child_rows(database):
    extracted = {**CVExtraction.model_validate(EXTRACTED).model_dump(), "skills_inferred": False}
    first = save_candidate("cv_1", extracted)
    second = save_candidate("cv_1", {**extracted, "skills": ["SQL"], "books": []})
    candidate = load_candidate(second)
    assert first == second
    assert [skill["skill_name"] for skill in candidate["skills"]] == ["SQL"]
    assert candidate["books"] == []
    assert len(candidate["publications"]) == 2


@pytest.mark.parametrize(
    ("degree", "level"),
    [
        ("PhD", "doctorate"), ("Ph.D. Physics", "doctorate"), ("Doctor of Philosophy", "doctorate"),
        ("MS", "postgrad"), ("M.Sc.", "postgrad"), ("M.Phil", "postgrad"), ("Master's in CS", "postgrad"),
        ("BSc", "undergrad"), ("B.E. Civil", "undergrad"), ("Bachelor of Arts", "undergrad"), ("BSCS", "undergrad"),
        ("SSC", "school"), ("Matric", "school"), ("HSSC", "school"),
        ("Basket weaving", "other"), ("", "other"), (None, "other"),
    ],
)
def test_degree_levels(degree, level):
    assert degree_level_for(degree) == level
