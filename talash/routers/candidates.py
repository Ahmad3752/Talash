"""Candidate profiles and scores."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ..db_connect import get_db
from ..db_models import Candidate
from ..dependencies import get_candidate
from ..schemas import (
    CandidateDetailSchema,
    CandidateListSchema,
    CVSummarySchema,
    EducationSchema,
    EducationScoreSchema,
    ExperienceSchema,
    ProfessionalExperienceScoreSchema,
    PublicationSchema,
    ResearchScoreSchema,
    SkillAlignmentScoreSchema,
    SkillSchema,
)

router = APIRouter(prefix="/candidates")


@router.get("", response_model=List[CandidateListSchema], tags=["Candidates"])
def list_candidates(db: Session = Depends(get_db)):
    """List all candidates with basic info and cv_summary if available."""
    return db.query(Candidate).options(joinedload(Candidate.cv_summary)).order_by(Candidate.id).all()


@router.get("/{candidate_id}", response_model=CandidateDetailSchema, tags=["Candidates"])
def get_candidate_details(candidate: Candidate = Depends(get_candidate)):
    """Full candidate detail including all scores and summary."""
    return candidate


@router.get("/{candidate_id}/education", response_model=List[EducationSchema], tags=["Candidates"])
def get_candidate_education(candidate: Candidate = Depends(get_candidate)):
    return candidate.education


@router.get("/{candidate_id}/experience", response_model=List[ExperienceSchema], tags=["Candidates"])
def get_candidate_experience(candidate: Candidate = Depends(get_candidate)):
    return candidate.experience


@router.get("/{candidate_id}/skills", response_model=List[SkillSchema], tags=["Candidates"])
def get_candidate_skills(candidate: Candidate = Depends(get_candidate)):
    return candidate.skills


@router.get("/{candidate_id}/publications", response_model=List[PublicationSchema], tags=["Candidates"])
def get_candidate_publications(candidate: Candidate = Depends(get_candidate)):
    return candidate.publications


@router.get("/{candidate_id}/scores/education", response_model=List[EducationScoreSchema], tags=["Scores"])
def get_education_scores(candidate: Candidate = Depends(get_candidate)):
    return candidate.education_scores


@router.get("/{candidate_id}/scores/research", response_model=List[ResearchScoreSchema], tags=["Scores"])
def get_research_scores(candidate: Candidate = Depends(get_candidate)):
    return candidate.research_scores


@router.get(
    "/{candidate_id}/scores/experience",
    response_model=List[ProfessionalExperienceScoreSchema],
    tags=["Scores"],
)
def get_experience_scores(candidate: Candidate = Depends(get_candidate)):
    return candidate.professional_experience_scores


@router.get("/{candidate_id}/scores/skills", response_model=List[SkillAlignmentScoreSchema], tags=["Scores"])
def get_skill_alignment_scores(candidate: Candidate = Depends(get_candidate)):
    return candidate.skill_alignment_scores


@router.get("/{candidate_id}/scores/summary", response_model=CVSummarySchema, tags=["Scores"])
def get_cv_summary(candidate: Candidate = Depends(get_candidate)):
    if candidate.cv_summary is None:
        raise HTTPException(
            status_code=404,
            detail=f"No CV summary for candidate {candidate.id} — scoring may still be running",
        )
    return candidate.cv_summary
