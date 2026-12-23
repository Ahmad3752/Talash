"""Institution quality on a 4-20 scale: QS rankings first, then an LLM estimate."""

import difflib
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from .llm_client import parse_json_object
from .settings import PROJECT_ROOT

logger = logging.getLogger(__name__)

QS_CSV_PATH = PROJECT_ROOT / "QS World University Rankings 2025 (Top global universities).csv"

TIER1_SCORE = 18  # rank up to 500
TIER2_SCORE = 12  # rank 501-1000
TIER3_SCORE = 6   # rank 1001 and below, and the default

# The score is a default because the LLM could not be used, not a real estimate.
FALLBACK_METHODS = {"llm_unavailable", "llm_parse_error", "default_fallback"}

# Words that say nothing about which institution is meant.
_GENERIC_WORDS = frozenset(
    "a and at for in of the university universiti universidad universitat college institute school "
    "national international state technology technological science sciences engineering research "
    "management higher education".split()
)

_SYSTEM_PROMPT = (
    "You are an academic quality evaluator. You know universities worldwide "
    "especially in Pakistan, Asia, and the Middle East. "
    "Always respond ONLY with valid JSON, no extra text, no markdown."
)

_USER_PROMPT = """Score this university for academic quality/prestige on a scale of 4-20.
University: '{institution_name}'

Scoring tiers:
  Tier 1 (16-20): World-class, internationally recognized, strong global research 
                   reputation (e.g., MIT, Oxford, NUST Islamabad, LUMS)
  Tier 2 (9-15):  Nationally recognized, government-chartered, HEC-recognized in 
                   Pakistan, decent research output (e.g., COMSATS, IIU Islamabad, 
                   UET Lahore)
  Tier 3 (4-8):   Regional or lesser-known, HEC-recognized but minimal research 
                   presence (e.g., Qurtuba University, small private universities)

Consider: HEC recognition, research output, global presence, age/reputation.

Respond ONLY with this exact JSON (no markdown, no extra text):
{{"score": <int 4-20>, "tier": <1 or 2 or 3>, "reason": "<one sentence>", "method": "llm_fallback"}}"""


@dataclass
class InstitutionScore:
    score: int   # 4-20
    tier: int    # 1, 2 or 3
    method: str  # "qs_matrix", "llm_fallback" or one of FALLBACK_METHODS
    reason: str


class InstitutionQualityScorer:
    def __init__(self, llm_caller: Callable[[str, str], str] | None = None):
        """llm_caller takes (system_prompt, user_prompt) and returns the reply text."""
        self.llm_caller = llm_caller
        self._qs = self._load_qs_data()

    @staticmethod
    def _load_qs_data() -> list[tuple[str, str, str]]:
        """(normalized name, original name, rank) for each university, best rank first."""
        try:
            df = pd.read_csv(QS_CSV_PATH, encoding="latin1", dtype=str, keep_default_na=False)
        except OSError:
            logger.exception("Could not load the QS rankings, using the LLM for every institution")
            return []
        return [
            (_normalize(name), name, rank)
            for name, rank in zip(df["Institution_Name"], df["RANK_2025"], strict=True)
        ]

    def score_full(self, institution_name: str) -> InstitutionScore:
        return self._try_qs_matrix(institution_name) or self._try_llm_fallback(institution_name)

    def _try_qs_matrix(self, institution_name: str) -> InstitutionScore | None:
        match = self._find_match(_normalize(institution_name))
        if match is None:
            return None

        matched_name, rank_text = match
        rank = _parse_rank(rank_text)
        if rank is None:
            return None

        score, tier = _rank_to_score(rank)
        return InstitutionScore(
            score=score,
            tier=tier,
            method="qs_matrix",
            reason=f"QS 2025 rank {rank}  Tier {tier} | Matched: {matched_name}",
        )

    def _find_match(self, wanted: str) -> tuple[str, str] | None:
        if not wanted:
            return None

        # An exact name wins, or one Indian Institute of Technology gets the rank of another.
        by_name = {normalized: (name, rank) for normalized, name, rank in reversed(self._qs)}
        if wanted in by_name:
            return by_name[wanted]

        for normalized, name, rank in self._qs:
            overlaps = wanted[:20] in normalized or normalized[:20] in wanted
            if overlaps and _same_institution(wanted, normalized):
                return name, rank

        for close in difflib.get_close_matches(wanted, by_name, n=5, cutoff=0.75):
            if _same_institution(wanted, close):
                return by_name[close]
        return None

    def _try_llm_fallback(self, institution_name: str) -> InstitutionScore:
        if self.llm_caller is None:
            return InstitutionScore(
                TIER3_SCORE, 3, "llm_unavailable", "No LLM caller provided  defaulted to Tier 3"
            )
        try:
            reply = self.llm_caller(_SYSTEM_PROMPT, _USER_PROMPT.format(institution_name=institution_name))
        except Exception as exc:  # any provider error falls back to the default score
            logger.warning("Institution LLM call failed: %s", type(exc).__name__)
            return InstitutionScore(
                TIER3_SCORE, 3, "default_fallback", "Both QS matrix and LLM failed  defaulted to Tier 3"
            )
        return _parse_llm_response(reply)


def _parse_llm_response(raw: str) -> InstitutionScore:
    try:
        data = parse_json_object(raw)
        return InstitutionScore(
            score=min(20, max(4, int(data["score"]))),
            tier=min(3, max(1, int(data["tier"]))),
            method="llm_fallback",
            reason=str(data.get("reason") or "LLM scored"),
        )
    except (ValueError, KeyError, TypeError):
        return InstitutionScore(
            TIER3_SCORE, 3, "llm_parse_error", "LLM response could not be parsed  defaulted to Tier 3"
        )


def _normalize(name: str) -> str:
    if not isinstance(name, str):
        return ""
    name = re.sub(r"[^\w\s]", "", name.lower())
    return re.sub(r"\s+", " ", name).strip()


def _same_institution(wanted: str, candidate: str) -> bool:
    """Whether two names agree on the words that identify an institution.

    A shared "University of ..." or a similar spelling is not enough, or NUML
    would be credited with the rank of the National University of Singapore.
    """
    wanted_words, candidate_words = set(wanted.split()), set(candidate.split())
    wanted_key = wanted_words - _GENERIC_WORDS
    candidate_key = candidate_words - _GENERIC_WORDS

    if not wanted_key:
        return len(wanted_words) >= 3 and wanted_words <= candidate_words

    shorter, longer = sorted((wanted_key, candidate_key), key=len)
    return bool(shorter) and all(
        difflib.get_close_matches(word, longer, n=1, cutoff=0.85) for word in shorter
    )


def _parse_rank(rank_text: str) -> int | None:
    """'=401' -> 401, '1001-1200' -> 1200, '1501+' -> 1501."""
    cleaned = rank_text.strip().replace("=", "").replace("+", "").split("-")[-1]
    return int(cleaned) if cleaned.isdigit() else None


def _rank_to_score(rank: int) -> tuple[int, int]:
    if rank <= 500:
        return TIER1_SCORE, 1
    if rank <= 1000:
        return TIER2_SCORE, 2
    return TIER3_SCORE, 3
