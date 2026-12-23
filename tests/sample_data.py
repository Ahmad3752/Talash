"""Invented candidate data shared by the tests. No real person is described here."""

EDUCATION_FULL = [
    {"id": 1, "degree": "BSc Computer Science", "degree_level": "undergrad", "field": "Computer Science",
     "institution": "COMSATS University Islamabad", "board": None, "start_year": 2004, "end_year": 2008,
     "cgpa": 3.5, "cgpa_scale": 4.0, "percentage": None, "normalized_percentage": 87.5},
    {"id": 2, "degree": "MS Computer Science", "degree_level": "postgrad", "field": "Computer Science",
     "institution": "University of Oxford", "board": None, "start_year": 2009, "end_year": 2011,
     "cgpa": 3.7, "cgpa_scale": 4.0, "percentage": None, "normalized_percentage": 92.5},
    {"id": 3, "degree": "PhD Electrical Engineering", "degree_level": "doctorate", "field": "Electrical Engineering",
     "institution": "Massachusetts Institute of Technology", "board": None, "start_year": 2012, "end_year": 2017,
     "cgpa": 3.9, "cgpa_scale": 4.0, "percentage": None, "normalized_percentage": 97.5},
]

EDUCATION_DECLINING = [
    {"id": 1, "degree": "HSSC", "degree_level": "school", "field": "Science", "institution": "City College",
     "start_year": 2000, "end_year": 2002, "percentage": 80.0, "normalized_percentage": 80.0},
    {"id": 2, "degree": "BE Civil", "degree_level": "undergrad", "field": "Civil Engineering",
     "institution": "Imaginary Institute of Nowhere", "start_year": 2002, "end_year": 2006,
     "percentage": 82.0, "normalized_percentage": 82.0},
    {"id": 3, "degree": "MBA", "degree_level": "postgrad", "field": "Marketing",
     "institution": "Imaginary Institute of Nowhere", "start_year": 2013, "end_year": 2015,
     "percentage": 61.0, "normalized_percentage": 61.0},
]

EXPERIENCE_ACADEMIC = [
    {"id": 1, "company": "Example University", "role": "Lecturer in Computer Science",
     "employment_type": "Full-time", "start_date": "2009-01", "end_date": "2012-06",
     "description": "Taught programming."},
    {"id": 2, "company": "Example University", "role": "Assistant Professor", "employment_type": "Full-time",
     "start_date": "2012-09", "end_date": "2018-08", "description": "Research on neural networks."},
    {"id": 3, "company": "Sample Institute", "role": "Associate Professor", "employment_type": None,
     "start_date": "2018-09", "end_date": None, "description": None},
]

EXPERIENCE_MESSY = [
    {"id": 1, "company": "Alpha Ltd", "role": "Senior Engineer", "employment_type": "Full-time",
     "start_date": "2010-01", "end_date": "2011-01", "description": "Built things."},
    {"id": 2, "company": "Beta Ltd", "role": "Sales Officer", "employment_type": "Full-time",
     "start_date": "2010-03", "end_date": "2011-02", "description": None},
    {"id": 3, "company": "Gamma Consulting", "role": "Junior Developer", "employment_type": "Consultant",
     "start_date": "2013-06", "end_date": "2013-12", "description": "Side work."},
    {"id": 4, "company": "Delta Ltd", "role": "Trainee", "employment_type": "Full-time",
     "start_date": "2014-08", "end_date": "2015-01", "description": "Learned things."},
]

JOURNAL_Q1 = {
    "id": 11, "pub_type": "journal", "title": "A Study of Sample Networks", "venue": "Journal of Samples",
    "year": 2019, "authors": "Jane Sample, Omar Writer, Lena Coder", "doi": "10.1000/sample.1",
    "quartile": "Q1", "wos_indexed": True, "scopus_indexed": True, "impact_factor": 4.2,
    "author_role": "first_author", "is_legitimate": True,
}
JOURNAL_UNRANKED = {
    "id": 12, "pub_type": "journal", "title": "Notes on Nothing", "venue": "International Journal",
    "year": 2015, "authors": "Omar Writer, Jane Sample", "doi": None,
    "quartile": None, "wos_indexed": False, "scopus_indexed": False, "impact_factor": None,
    "author_role": "unknown", "is_legitimate": False,
}
CONFERENCE_A_STAR = {
    "id": 13, "pub_type": "conference", "title": "Fast Sample Search", "venue": "Example Conference (EXC)",
    "year": 2021, "authors": "Omar Writer, Jane Sample, A. Third, B. Fourth, C. Fifth", "doi": "10.1000/sample.3",
    "core_rank": "A*", "publisher": "IEEE", "author_role": "co_author", "is_legitimate": True,
    "maturity": {"maturity_label": "Mature (30+ yrs, est. 1996)"},
}
CONFERENCE_UNKNOWN = {
    "id": 14, "pub_type": "conference", "title": "Slow Sample Search", "venue": "Local Meeting",
    "year": 2012, "authors": "Jane Sample", "doi": None,
    "core_rank": None, "publisher": "Unknown", "author_role": "corresponding_author", "is_legitimate": "uncertain",
    "maturity": {"maturity_label": "Maturity unresolvable (no ordinal, no API data)"},
}
PUBLICATIONS = [JOURNAL_Q1, JOURNAL_UNRANKED, CONFERENCE_A_STAR, CONFERENCE_UNKNOWN]

CV_PAGE = (
    "Curriculum Vitae\nJane Sample\njane.sample@example.com\n+92 300 1234567\n"
    + "Education, experience and publications follow in detail.\n" * 6
)
CV_PAGE_TWO = (
    "Resume\nOmar Writer\nomar.writer@example.com\n+92 300 7654321\n"
    + "A second candidate with a different history entirely.\n" * 6
)
CONTINUATION_PAGE = "Further employment history of the same candidate.\n" * 8

SKILL_LLM_REPLY = """```json
{"skill_details": [
  {"skill": "Python", "evidence_strength": "strong", "exp_match_count": 2, "pub_match_count": 1,
   "source_diversity": 3, "exp_evidence": "Taught programming", "pub_evidence": "Sample Networks",
   "reasoning": "Seen in both."},
  {"skill": "Welding", "evidence_strength": "UNSUPPORTED", "exp_match_count": 0, "pub_match_count": 0,
   "source_diversity": 0, "exp_evidence": "None found", "pub_evidence": "None found",
   "reasoning": "No link."}],
 "scores": {"skill_experience": 14, "skill_publication": 99, "skill_consistency": 6.25},
 "score_reasons": {"skill_experience": "ok", "skill_publication": "ok", "skill_consistency": "ok"}}
```"""

TOPIC_LLM_REPLY = """Here you go:
{"themes": [
  {"theme_name": "Search", "description": "Search papers.", "paper_count": 2, "percentage": 50.04, "paper_ids": [13, 14]},
  {"theme_name": "Networks", "description": "Network papers.", "paper_count": 1, "percentage": 25, "paper_ids": [11, 99]}],
 "dominant_theme": "Search", "diversity_score": 4.26, "focus_type": "broad_specialist",
 "topic_trend": {"trend": "stable", "explanation": "Same area."},
 "overall_interpretation": "Focused on search."}"""
