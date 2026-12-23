"""Request and response bodies. These are the public API contract: only add to them."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ORMSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EducationSchema(ORMSchema):
    id: int
    degree: Optional[str] = None
    degree_level: Optional[str] = None
    field: Optional[str] = None
    institution: Optional[str] = None
    board: Optional[str] = None
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    cgpa: Optional[float] = None
    cgpa_scale: Optional[float] = None
    percentage: Optional[float] = None
    normalized_percentage: Optional[float] = None


class ExperienceSchema(ORMSchema):
    id: int
    company: Optional[str] = None
    role: Optional[str] = None
    employment_type: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None


class SkillSchema(ORMSchema):
    id: int
    skill_name: Optional[str] = None
    inferred: bool = False


class PublicationSchema(ORMSchema):
    id: int
    pub_type: Optional[str] = None
    title: Optional[str] = None
    venue: Optional[str] = None
    issn: Optional[str] = None
    year: Optional[int] = None
    authors: Optional[str] = None
    authorship_role: Optional[str] = None
    wos_indexed: Optional[bool] = None
    scopus_indexed: Optional[bool] = None
    quartile: Optional[str] = None
    impact_factor: Optional[float] = None
    core_rank: Optional[str] = None
    indexed_in: Optional[str] = None
    doi: Optional[str] = None
    publisher: Optional[str] = None
    journal_name: Optional[str] = None
    conference_name: Optional[str] = None
    conference_maturity: Optional[str] = None
    proceedings_publisher: Optional[str] = None


class BookSchema(ORMSchema):
    id: int
    title: Optional[str] = None
    authors: Optional[str] = None
    isbn: Optional[str] = None
    publisher: Optional[str] = None
    year: Optional[int] = None
    url: Optional[str] = None
    authorship_role: Optional[str] = None


class PatentSchema(ORMSchema):
    id: int
    patent_number: Optional[str] = None
    title: Optional[str] = None
    year: Optional[int] = None
    inventors: Optional[str] = None
    country: Optional[str] = None
    verification_url: Optional[str] = None


class SupervisedStudentSchema(ORMSchema):
    id: int
    student_name: Optional[str] = None
    level: Optional[str] = None
    role: Optional[str] = None
    graduation_year: Optional[int] = None


class EducationScoreSchema(ORMSchema):
    id: int
    degree_level_score: Optional[float] = None
    overall_gpa_score: Optional[float] = None
    institution_quality_score: Optional[float] = None
    consistency_score: Optional[float] = None
    continuity_score: Optional[float] = None
    data_completeness_bonus: Optional[float] = None
    raw_score: Optional[float] = None
    grade: Optional[str] = None
    created_at: Optional[datetime] = None
    reasons: Optional[str] = None  # JSON


class ResearchScoreSchema(ORMSchema):
    id: int
    publication_quality_score: Optional[float] = None
    authorship_strength_score: Optional[float] = None
    research_collaboration_score: Optional[float] = None
    conference_maturity_score: Optional[float] = None
    patents_books_score: Optional[float] = None
    supervision_record_score: Optional[float] = None
    raw_score: Optional[float] = None
    grade: Optional[str] = None
    total_publications: Optional[int] = None
    total_journal_papers: Optional[int] = None
    total_conference_papers: Optional[int] = None
    total_books: Optional[int] = None
    total_patents: Optional[int] = None
    total_supervised_students: Optional[int] = None
    created_at: Optional[datetime] = None
    reasons: Optional[str] = None  # JSON
    warnings: Optional[str] = None  # JSON list
    recommendations: Optional[str] = None  # JSON list


class ProfessionalExperienceScoreSchema(ORMSchema):
    id: int
    gap_detection_score: Optional[float] = None
    overlap_analysis_score: Optional[float] = None
    gap_justification_score: Optional[float] = None
    role_seniority_score: Optional[float] = None
    tenure_consistency_score: Optional[float] = None
    domain_continuity_score: Optional[float] = None
    data_quality_bonus: Optional[float] = None
    raw_score: Optional[float] = None
    grade: Optional[str] = None
    avg_tenure_months: Optional[float] = None
    total_experience_months: Optional[int] = None
    seniority_trend: Optional[str] = None
    domain_continuity: Optional[str] = None
    created_at: Optional[datetime] = None
    gaps: Optional[str] = None  # JSON
    job_overlaps: Optional[str] = None  # JSON
    edu_overlaps: Optional[str] = None  # JSON
    flags: Optional[str] = None  # JSON
    seniority_trajectory: Optional[str] = None  # JSON
    career_notes: Optional[str] = None  # JSON


class SkillAlignmentScoreSchema(ORMSchema):
    id: int
    applicable: Optional[bool] = None
    applicability_reason: Optional[str] = None
    skill_experience_score: Optional[float] = None
    skill_publication_score: Optional[float] = None
    skill_consistency_score: Optional[float] = None
    raw_score: Optional[float] = None
    grade: Optional[str] = None
    skill_details: Optional[str] = None  # JSON
    total_skills_evaluated: Optional[int] = None
    strong_count: Optional[int] = None
    partial_count: Optional[int] = None
    weak_count: Optional[int] = None
    unsupported_count: Optional[int] = None
    created_at: Optional[datetime] = None


class TopicVariabilityScoreSchema(ORMSchema):
    id: int
    applicable: Optional[bool] = None
    reason: Optional[str] = None
    dominant_theme: Optional[str] = None
    diversity_score: Optional[float] = None
    focus_type: Optional[str] = None
    topic_trend: Optional[str] = None
    trend_explanation: Optional[str] = None
    overall_interpretation: Optional[str] = None
    themes: Optional[str] = None  # JSON
    total_publications: Optional[int] = None
    themes_identified: Optional[int] = None
    id_coverage_ok: Optional[bool] = None
    missing_pub_ids: Optional[str] = None  # JSON
    extra_pub_ids: Optional[str] = None  # JSON
    created_at: Optional[datetime] = None


class CoauthorAnalysisScoreSchema(ORMSchema):
    id: int
    applicable: Optional[bool] = None
    reason: Optional[str] = None
    unique_coauthors: Optional[int] = None
    total_collaborations: Optional[int] = None
    solo_papers: Optional[int] = None
    avg_authors_per_paper: Optional[float] = None
    max_authors_in_one_paper: Optional[int] = None
    recurring_collaborators: Optional[int] = None
    collaboration_style: Optional[str] = None
    network_diversity_score: Optional[float] = None
    collaboration_type: Optional[str] = None
    international_flag: Optional[bool] = None
    interpretation: Optional[str] = None
    top_collaborators: Optional[str] = None  # JSON
    all_coauthor_freq: Optional[str] = None  # JSON
    total_publications: Optional[int] = None
    candidate_name_used: Optional[str] = None
    parse_warnings: Optional[str] = None  # JSON
    created_at: Optional[datetime] = None


class CVSummarySchema(ORMSchema):
    id: int
    overall_score: Optional[float] = None
    overall_grade: Optional[str] = None
    overall_status: Optional[str] = None
    education_score: Optional[float] = None
    education_grade: Optional[str] = None
    research_score: Optional[float] = None
    research_grade: Optional[str] = None
    experience_score: Optional[float] = None
    experience_grade: Optional[str] = None
    tvs_score: Optional[float] = None
    tvs_grade: Optional[str] = None
    summary_data: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class CandidateDetailSchema(ORMSchema):
    id: int
    candidate_id: str
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None

    education: List[EducationSchema] = Field(default_factory=list)
    experience: List[ExperienceSchema] = Field(default_factory=list)
    skills: List[SkillSchema] = Field(default_factory=list)
    publications: List[PublicationSchema] = Field(default_factory=list)
    books: List[BookSchema] = Field(default_factory=list)
    patents: List[PatentSchema] = Field(default_factory=list)
    supervised_students: List[SupervisedStudentSchema] = Field(default_factory=list)

    education_scores: List[EducationScoreSchema] = Field(default_factory=list)
    research_scores: List[ResearchScoreSchema] = Field(default_factory=list)
    professional_experience_scores: List[ProfessionalExperienceScoreSchema] = Field(default_factory=list)
    skill_alignment_scores: List[SkillAlignmentScoreSchema] = Field(default_factory=list)
    topic_variability_scores: List[TopicVariabilityScoreSchema] = Field(default_factory=list)
    coauthor_analysis_scores: List[CoauthorAnalysisScoreSchema] = Field(default_factory=list)

    cv_summary: Optional[CVSummarySchema] = None


class CandidateListSchema(ORMSchema):
    id: int
    candidate_id: str
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    cv_summary: Optional[CVSummarySchema] = None


class UploadResponseSchema(BaseModel):
    message: str
    candidates_count: int
    new_count: int
    existing_count: int
    candidates: List[Dict[str, Any]] = Field(default_factory=list)
    status: str
    upload_id: Optional[str] = None  # poll GET /live-updates with this


class UploadStatusSchema(BaseModel):
    upload_id: str
    status: str  # queued, processing or completed
    current_cv: int
    total_cvs: int
    completed_count: int
    failed_count: int
    failed_cv_ids: List[str]
    queue_depth: int
    last_updated: datetime


class CacheResetResponseSchema(BaseModel):
    pattern: str
    matched_before: int
    deleted: int
    matched_after: int
    status: str


class FetchEmailResponse(BaseModel):
    email: Optional[str] = None
    found: bool


class SendEmailResponse(BaseModel):
    success: bool
    error: Optional[str] = None


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Seconds until the token stops working")
