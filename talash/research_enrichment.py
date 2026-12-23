"""Publication metadata from Crossref, OpenAlex, wos-journal.info, Scimago and CORE.

For each publication:
  1. Title recovery: fill in a missing DOI, ISSN, venue or year by searching the title.
  2. Enrichment: look up indexing, impact, authorship and venue age with those IDs.
"""

import asyncio
import logging
import re
from datetime import date
from difflib import SequenceMatcher
from functools import lru_cache, wraps
from typing import Optional
from urllib.parse import quote

import aiohttp
import pandas as pd

from .settings import PROJECT_ROOT

logger = logging.getLogger(__name__)

SCIMAGO_PATH = PROJECT_ROOT / "datasets" / "scimagojr 2025.csv"
CORE_PATH = PROJECT_ROOT / "datasets" / "CORE.csv"

MAX_CONCURRENT_REQUESTS = 10
CROSSREF_SCORE_THRESHOLD = 85   # Crossref API relevance score
TITLE_SIMILARITY_THRESHOLD = 0.82

_CROSSREF_HEADERS = {"User-Agent": "ResearchProfiler/2.0 (research@uni.edu)"}


def normalize_issn(issn: str) -> str:
    return re.sub(r'[-\s"]', '', str(issn)).lower()


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


# ============================================================================
# Local datasets
# ============================================================================

@lru_cache
def load_scimago() -> dict[str, str]:
    """Normalized ISSN -> best SJR quartile."""
    df = pd.read_csv(SCIMAGO_PATH, sep=';', encoding='utf-8', on_bad_lines='skip',
                     usecols=["Issn", "SJR Best Quartile"], dtype=str)
    issn_map = {}
    for issns, quartile in df.dropna().itertuples(index=False):
        for raw in issns.split(","):
            issn = normalize_issn(raw)
            if issn:
                issn_map[issn] = quartile.strip()
    return issn_map


@lru_cache
def load_core() -> pd.DataFrame:
    """CORE conference rankings with Conference, Acronym and Rank columns."""
    df = pd.read_csv(CORE_PATH, header=None, dtype=str, on_bad_lines='skip', usecols=[1, 2, 4])
    df.columns = ['Conference', 'Acronym', 'Rank']
    for column in df.columns:
        df[column] = df[column].astype(str).str.strip()
    return df


# ============================================================================
# HTTP
# ============================================================================

class ResearchApi:
    """Lookups that return nothing on failure instead of losing the whole CV.

    `incomplete` is set when a service was down or rate limiting us, because the
    score is then lower than it should be.
    """

    def __init__(self, session: aiohttp.ClientSession):
        self._session = session
        self.incomplete = False

    async def get_json(self, url: str, *, max_seconds: int, **kwargs) -> dict:
        host = url.split("/")[2]
        try:
            async with self._session.get(
                url, timeout=aiohttp.ClientTimeout(total=max_seconds), **kwargs
            ) as response:
                if response.status == 200:
                    data = await response.json(content_type=None)
                    return data if isinstance(data, dict) else {}
                if response.status != 404:
                    logger.warning("%s answered HTTP %s", host, response.status)
                if response.status == 429 or response.status >= 500:
                    self.incomplete = True
        except (TimeoutError, aiohttp.ClientError, ValueError) as exc:
            logger.warning("%s lookup failed: %s", host, type(exc).__name__)
            self.incomplete = True
        return {}

    async def get_wos_page(self, issn: str) -> str:
        # Certificate checks have always been off for this site only: it is a
        # third-party page we scrape, and nothing private is sent to it.
        # Its failures do not set `incomplete`, it is an optional extra.
        url = f"https://wos-journal.info/journalid/{quote(issn, safe='')}"
        try:
            async with self._session.get(
                url, timeout=aiohttp.ClientTimeout(total=12), ssl=False
            ) as response:
                return await response.text()
        except (TimeoutError, aiohttp.ClientError, UnicodeDecodeError) as exc:
            logger.warning("wos-journal.info lookup failed: %s", type(exc).__name__)
            return ""


def _returns_on_odd_record(default: dict):
    """Give up on one lookup when its record has nulls or types nobody expects.

    Without this, one such record would cost the candidate the whole research module.
    """

    def decorate(lookup):
        @wraps(lookup)
        async def guarded(*args, **kwargs):
            try:
                return await lookup(*args, **kwargs)
            except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as exc:
                logger.warning("%s got a record it cannot read: %s", lookup.__name__, type(exc).__name__)
                return dict(default)

        return guarded

    return decorate


# ============================================================================
# Title-based metadata recovery
# ============================================================================

# Venue strings that are effectively "unknown"  trigger title recovery
_GENERIC_VENUES = {
    "international journal", "international conference",
    "journal", "conference", "proceedings", "unknown", "",
}


def _is_generic_venue(venue: str | None) -> bool:
    return (venue or "").strip().lower() in _GENERIC_VENUES


def _best_crossref_item(items: list, query_title: str):
    """Pick the best Crossref result by API score + fuzzy title similarity."""
    if not items:
        return None, 0
    best_item, best_score = None, 0
    for item in items[:5]:
        api_score  = item.get("score", 0)
        titles     = item.get("title", [])
        item_title = titles[0] if titles else ""
        sim = similarity(query_title, item_title)
        combined   = api_score if sim >= 0.50 else 0   # reject dissimilar matches
        if combined > best_score:
            best_score, best_item = combined, item
    return best_item, best_score


def _extract_issn_from_crossref(item: dict) -> Optional[str]:
    issn_l = item.get("ISSN-L")
    if issn_l:
        return issn_l if isinstance(issn_l, str) else issn_l[0]
    issns = item.get("ISSN", [])
    return issns[0] if issns else None


def _extract_venue_from_crossref(item: dict) -> Optional[str]:
    container = item.get("container-title", [])
    if container:
        return container[0]
    event = item.get("event", {})
    if event.get("name"):
        return event["name"]
    return None


def _extract_year_from_crossref(item: dict) -> Optional[int]:
    for key in ("published", "published-print", "published-online"):
        dp = item.get(key, {}).get("date-parts", [[]])
        if dp and dp[0]:
            return int(dp[0][0])
    return None


@_returns_on_odd_record({})
async def _resolve_via_crossref(api: ResearchApi, title: str) -> dict:
    """Search Crossref by title. Returns recovered metadata dict."""
    raw = await api.get_json(
        "https://api.crossref.org/works",
        params={
            "query.title": title,
            "rows":        5,
            "select":      (
                "DOI,title,ISSN,ISSN-L,container-title,publisher,"
                "score,published,published-print,published-online,event,type"
            ),
        },
        headers=_CROSSREF_HEADERS,
        max_seconds=14,
    )
    items = (raw.get("message") or {}).get("items") or []
    item, score = _best_crossref_item(items, title)
    if not item:
        return {}

    # Accept if API score is high enough OR fuzzy similarity alone is high
    titles = item.get("title") or [""]
    if score < CROSSREF_SCORE_THRESHOLD and similarity(title, titles[0]) < TITLE_SIMILARITY_THRESHOLD:
        return {}

    return {
        "doi":          item.get("DOI"),
        "issn":         _extract_issn_from_crossref(item),
        "venue":        _extract_venue_from_crossref(item),
        "year":         _extract_year_from_crossref(item),
        "publisher_cr": item.get("publisher", ""),
        "cr_type":      item.get("type", ""),
    }


@_returns_on_odd_record({})
async def _resolve_via_openalex(api: ResearchApi, title: str) -> dict:
    """Fallback: search OpenAlex by title."""
    data = await api.get_json(
        "https://api.openalex.org/works",
        params={
            "search":   title,
            "per-page": 3,
            "select":   "doi,ids,primary_location,publication_year,title",
        },
        max_seconds=12,
    )

    best, best_similarity = None, 0.0
    for work in data.get("results") or []:
        score = similarity(title, work.get("title") or "")
        if score > best_similarity:
            best_similarity, best = score, work

    if best is None or best_similarity < TITLE_SIMILARITY_THRESHOLD:
        return {}

    source = (best.get("primary_location") or {}).get("source") or {}
    issns = source.get("issn") or []
    return {
        "doi":   (best.get("doi") or "").replace("https://doi.org/", "") or None,
        "issn":  issns[0] if issns else source.get("issn_l") or None,
        "venue": source.get("display_name") or None,
        "year":  best.get("publication_year"),
    }


async def resolve_metadata_by_title(pub: dict, api: ResearchApi) -> dict:
    """Fill in missing doi, issn, venue and year. Never overwrites real data."""
    title = (pub.get("title") or "").strip()
    if not title:
        return pub

    needs_doi   = not pub.get("doi") or "XXXXX" in str(pub.get("doi", ""))
    needs_issn  = not pub.get("issn")
    needs_venue = _is_generic_venue(pub.get("venue", ""))
    if not (needs_doi or needs_issn or needs_venue):
        return pub

    meta = await _resolve_via_crossref(api, title)

    # OpenAlex fallback if Crossref didn't return both doi + issn
    if not meta or (needs_issn and not meta.get("issn") and needs_doi and not meta.get("doi")):
        for key, value in (await _resolve_via_openalex(api, title)).items():
            if value and not meta.get(key):
                meta[key] = value

    if meta.get("doi") and needs_doi:
        pub["doi"] = meta["doi"]
    if meta.get("issn") and needs_issn:
        pub["issn"] = meta["issn"]
    if meta.get("venue") and needs_venue:
        pub["venue"] = meta["venue"]
    if meta.get("year") and not pub.get("year"):
        pub["year"] = meta["year"]

    corrected_type = {"proceedings-article": "conference", "journal-article": "journal"}
    pub["pub_type"] = corrected_type.get(meta.get("cr_type"), pub.get("pub_type"))

    # Store publisher hint for conference indexing detection later
    if meta.get("publisher_cr"):
        pub["_publisher_hint"] = meta["publisher_cr"]

    return pub


# ============================================================================
# Lookups by ISSN, DOI and venue
# ============================================================================

@_returns_on_odd_record({})
async def _fetch_openalex_journal(api: ResearchApi, issn: str) -> dict:
    if not issn:
        return {}
    data = await api.get_json(
        "https://api.openalex.org/sources", params={"filter": f"issn:{issn}"}, max_seconds=10
    )
    results = data.get("results") or []
    if not results:
        return {}
    stats   = results[0].get("summary_stats") or {}
    raw_2yr = stats.get("2yr_mean_citedness")
    return {
        "found":             True,
        "avg_citations_2yr": round(raw_2yr, 3) if raw_2yr is not None else None,
        "h_index":           stats.get("h_index"),
        "scopus_proxy":      (stats.get("h_index") or 0) > 10,
    }


_IMPACT_FACTOR_PATTERNS = [
    r'Impact\s+Factor[^\d]{0,30}?([\d]+[.,][\d]+)',
    r'JIF[^\d]{0,20}?([\d]+[.,][\d]+)',
    r'<td[^>]*>\s*([\d]+[.,][\d]+)\s*</td>(?=[^<]*Impact)',
    r'([\d]+[.,][\d]+)\s*(?:Impact Factor)',
]


async def _check_wos(api: ResearchApi, issn: str) -> dict:
    text = await api.get_wos_page(issn) if issn else ""
    if "Journal Citation Reports" not in text:
        return {"wos_indexed": False, "impact_factor": None}

    for pattern in _IMPACT_FACTOR_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            value = float(match.group(1).replace(',', '.'))
            if 0.05 <= value <= 100:
                return {"wos_indexed": True, "impact_factor": value}
    return {"wos_indexed": True, "impact_factor": None}


@_returns_on_odd_record({"found": False})
async def _fetch_crossref_doi(api: ResearchApi, doi: str | None, candidate: str | None) -> dict:
    """Fetch authorship / publisher via known DOI."""
    if not doi or "XXXXX" in str(doi):
        return {"found": False}
    raw = await api.get_json(
        f"https://api.crossref.org/works/{quote(str(doi), safe='/')}",
        headers=_CROSSREF_HEADERS,
        max_seconds=12,
    )
    if not raw:
        return {"found": False}
    message = raw.get("message") or {}
    return {
        "found":     True,
        "role":      _detect_role(message.get("author") or [], candidate),
        "publisher": message.get("publisher", ""),
    }


def _detect_role(authors: list, candidate: str) -> str:
    if not authors or not candidate:
        return "unknown"
    parts    = candidate.lower().split()
    last     = parts[-1]
    first    = parts[0] if len(parts) > 1 else ""
    is_first = is_corr = matched = False
    for i, a in enumerate(authors):
        family = a.get("family", "").lower()
        given  = a.get("given",  "").lower()
        if last not in family and last not in given:
            continue
        if first and first not in given and first not in family:
            continue
        matched = True
        if a.get("sequence") == "first" or i == 0:
            is_first = True
        for aff in a.get("affiliation", []):
            if "correspond" in str(aff).lower():
                is_corr = True
        break
    if not matched:          return "unknown"
    if is_first and is_corr: return "first_and_corresponding"
    if is_first:             return "first_author"
    if is_corr:              return "corresponding_author"
    return "co_author"


PUBLISHER_RULES = [
    (["IEEE"],                                                 "IEEE",      ["IEEE Xplore", "Scopus"]),
    (["ACM ", " ACM", "(ACM)", "SIGCOMM", "SIGGRAPH",
      "SIGKDD", "CHI "],                                      "ACM",       ["ACM Digital Library", "Scopus"]),
    (["SPRINGER", "LECTURE NOTES", "LNCS", "LNAI", "LNEE"],  "Springer",  ["Springer", "Scopus"]),
    (["ELSEVIER", "PROCEDIA"],                                "Elsevier",  ["Elsevier", "Scopus"]),
    (["WILEY"],                                               "Wiley",     ["Wiley", "Scopus"]),
    (["USENIX"],                                              "USENIX",    ["USENIX"]),
    (["IFIP"],                                                "IFIP",      ["Springer", "Scopus"]),
    (["AAAI"],                                                "AAAI",      ["AAAI", "Scopus"]),
    (["ICLR", "NEURIPS", "NIPS", "ICML"],                     "ML Conf",   ["OpenReview/PMLR", "Scopus"]),
    (["INTERSPEECH", "ICASSP", "EUSIPCO"],                    "ISCA/IEEE", ["IEEE Xplore", "Scopus"]),
    (["MULTIMEDIA UNIVERSITY", "MMU"],                        "MMU",       ["IEEE Xplore"]),
]

SCOPUS_SIGNALS = [
    "INTERNATIONAL CONFERENCE", "ANNUAL CONFERENCE", "SYMPOSIUM ON",
    "WORKSHOP ON", "WORLD CONGRESS", "GLOBAL CONFERENCE",
]


def _detect_conference_indexing(venue: str,
                                 crossref_pub: str = "",
                                 publisher_hint: str = "") -> dict:
    combined = f"{venue} {crossref_pub} {publisher_hint}".upper()
    for keywords, label, databases in PUBLISHER_RULES:
        if any(kw in combined for kw in keywords):
            return {
                "publisher":           label,
                "proc_indexed_in":     databases,
                "proc_scopus_indexed": "Scopus" in databases,
            }
    possibly_scopus = any(sig in combined for sig in SCOPUS_SIGNALS)
    databases = ["Scopus (possible)"] if possibly_scopus else []
    return {
        "publisher":           "Unknown",
        "proc_indexed_in":     databases,
        "proc_scopus_indexed": possibly_scopus,
    }


def _determine_legitimacy(cr_found: bool, publisher: str, core_rank):
    if cr_found:                   return True
    if publisher != "Unknown":     return True
    if core_rank and str(core_rank).strip().upper() not in ("NONE", "NAN", ""):
        return True
    return "uncertain"


@_returns_on_odd_record({})
async def _fetch_openalex_conf_age(api: ResearchApi, venue: str) -> dict:
    if not venue:
        return {}
    strategies = []
    m = re.search(r'\(([A-Z0-9\-]+)\)', venue)
    if m:
        strategies.append(m.group(1))
    clean = re.sub(r'^\d{4}\s+', '', venue)
    clean = re.sub(r'\([^)]*\)', '', clean).strip()
    words = [w for w in clean.split() if len(w) > 3][:5]
    if words:
        strategies.append(" ".join(words))
    strategies.append(" ".join(venue.split()[:3]))

    for query in strategies:
        # Commas and pipes separate filters in OpenAlex.
        query = re.sub(r"[,|]+", " ", query).strip()
        if not query:
            continue
        data = await api.get_json(
            "https://api.openalex.org/works",
            params={
                "filter":   f"primary_location.source.display_name.search:{query}",
                "sort":     "publication_year:asc",
                "per-page": 1,
            },
            max_seconds=10,
        )
        results = data.get("results") or []
        year = results[0].get("publication_year") if results else None
        if year and int(year) > 1950:
            return {"earliest_year": int(year)}
    return {}


def _extract_ordinal(venue: str) -> Optional[str]:
    m = re.search(r'\b(\d+)\s*(st|nd|rd|th)\b', str(venue), re.I)
    return f"{m.group(1)}{m.group(2).lower()}" if m else None


def _build_maturity(ordinal: Optional[str], earliest_year: Optional[int],
                    current_year: int | None = None) -> dict:
    current_year = current_year or date.today().year
    result = {
        "ordinal_edition": ordinal,
        "earliest_year":   earliest_year,
        "age_years":       None,
        "maturity_label":  "unknown",
    }
    if earliest_year:
        age = current_year - earliest_year
        result["age_years"] = age
        if age >= 20:   result["maturity_label"] = f"Mature ({age}+ yrs, est. {earliest_year})"
        elif age >= 10: result["maturity_label"] = f"Established ({age} yrs, est. {earliest_year})"
        elif age >= 5:  result["maturity_label"] = f"Growing ({age} yrs, est. {earliest_year})"
        else:           result["maturity_label"] = f"Newer venue ({age} yrs, est. {earliest_year})"
        return result
    if ordinal:
        nm = re.search(r'\d+', ordinal)
        if nm:
            num = int(nm.group())
            age = num - 1
            result["age_years"] = age
            if num >= 20:   result["maturity_label"] = f"Mature series ({ordinal} ed., ~{age}+ yrs)"
            elif num >= 10: result["maturity_label"] = f"Established series ({ordinal} ed., ~{age} yrs)"
            elif num >= 5:  result["maturity_label"] = f"Growing series ({ordinal} ed., ~{age} yrs)"
            else:           result["maturity_label"] = f"Newer series ({ordinal} ed., ~{age} yrs)"
        return result
    result["maturity_label"] = "Maturity unresolvable (no ordinal, no API data)"
    return result


def _get_core_rank(venue: str | None, core_df: pd.DataFrame) -> str | None:
    # "Proceedings" alone would match any conference with that word in its name.
    if _is_generic_venue(venue) or core_df.empty:
        return None
    clean = re.sub(r'^\d{4}\s+', '', venue).strip()

    acronyms = core_df['Acronym'].str.upper()
    bracketed = re.search(r'\(([A-Z0-9\-]+)\)', venue)
    for acronym in ([bracketed.group(1)] if bracketed else []) + [venue.strip().upper()]:
        res = core_df[acronyms == acronym]
        if not res.empty:
            return res.iloc[0]['Rank']

    res = core_df[core_df['Conference'].str.contains(clean, case=False, regex=False)]
    if not res.empty:
        return res.iloc[0]['Rank']

    best_score, best_rank = 0.0, None
    for conference, rank in zip(core_df['Conference'], core_df['Rank'], strict=True):
        score = similarity(clean, conference)
        if score > best_score:
            best_score, best_rank = score, rank
    return best_rank if best_score >= 0.72 else None


def _journal_note(p: dict) -> str:
    tier  = {"Q1": "Top-tier Q1", "Q2": "Good Q2",
             "Q3": "Mid-tier Q3", "Q4": "Lower-tier Q4"}
    parts = [f"{tier.get(p.get('quartile'), 'Unranked / not in Scimago')} journal"]
    if p.get("scopus_indexed"):                     parts.append("Scopus indexed")
    if p.get("wos_indexed"):                        parts.append("WoS indexed")
    if p.get("impact_factor") is not None:          parts.append(f"IF={p['impact_factor']}")
    if p.get("is_legitimate") is not True:          parts.append(" legitimacy uncertain")
    parts.append(f"Author: {p.get('author_role','unknown').replace('_',' ')}")
    return "; ".join(parts)


def _conf_note(p: dict) -> str:
    parts = []
    rank  = p.get("core_rank")
    if p.get("is_a_star"):
        parts.append("A* conference")
    elif rank and str(rank).upper() not in ("NONE", "NAN", ""):
        parts.append(f"CORE {rank}")
    else:
        parts.append("Not in CORE")
    mat = (p.get("maturity") or {})
    parts.append(f"Maturity: {mat.get('maturity_label','unknown')}")
    proc = p.get("proc_indexed_in") or []
    parts.append(f"Indexed: {', '.join(proc) or 'unknown'}")
    leg = p.get("is_legitimate")
    parts.append(f"Legit: {'confirmed' if leg is True else 'uncertain'}")
    parts.append(f"Author: {p.get('author_role','unknown').replace('_',' ')}")
    return "; ".join(parts)


# ============================================================================
# Enrichment
# ============================================================================

async def _enrich_journal(pub: dict, api: ResearchApi, candidate_name: str | None) -> None:
    issn = pub.get("issn") or ""
    wos, oa, cr = await asyncio.gather(
        _check_wos(api, issn),
        _fetch_openalex_journal(api, issn),
        _fetch_crossref_doi(api, pub.get("doi"), candidate_name),
    )
    quartile = load_scimago().get(normalize_issn(issn)) if issn else None
    impact_factor = wos["impact_factor"]
    pub.update({
        "quartile":          quartile,
        "scopus_indexed":    quartile is not None or oa.get("scopus_proxy", False),
        "wos_indexed":       wos["wos_indexed"],
        "impact_factor":     impact_factor if impact_factor is not None else oa.get("avg_citations_2yr"),
        "avg_citations_2yr": oa.get("avg_citations_2yr"),
        "h_index":           oa.get("h_index"),
        "author_role":       cr.get("role", "unknown"),
        "is_legitimate":     bool(quartile or oa.get("found") or cr.get("found")),
    })
    pub["quality_note"] = _journal_note(pub)


async def _enrich_conference(pub: dict, api: ResearchApi, candidate_name: str | None) -> None:
    venue = pub.get("venue") or ""
    cr, age = await asyncio.gather(
        _fetch_crossref_doi(api, pub.get("doi"), candidate_name),
        _fetch_openalex_conf_age(api, venue),
    )
    rank = _get_core_rank(venue, load_core())
    indexing = _detect_conference_indexing(venue, cr.get("publisher", ""), pub.get("_publisher_hint", ""))
    pub.update({
        "core_rank":           rank,
        "is_a_star":           str(rank or "").strip().upper() == "A*",
        "maturity":            _build_maturity(_extract_ordinal(venue), age.get("earliest_year")),
        "publisher":           indexing["publisher"],
        "proc_indexed_in":     indexing["proc_indexed_in"],
        "proc_scopus_indexed": indexing["proc_scopus_indexed"],
        "author_role":         cr.get("role", "unknown"),
        "is_legitimate":       _determine_legitimacy(cr["found"], indexing["publisher"], rank),
        # Journal-only fields the CV may have claimed
        "quartile":            None,
        "scopus_indexed":      None,
        "wos_indexed":         None,
        "impact_factor":       None,
    })
    pub["quality_note"] = _conf_note(pub)


async def _enrich_one(pub: dict, api: ResearchApi, candidate_name: str | None) -> dict:
    pub = await resolve_metadata_by_title(pub, api)
    pub["publication_year"] = pub.get("year") or pub.get("publication_year")
    if pub.get("pub_type") == "journal":
        await _enrich_journal(pub, api, candidate_name)
    elif pub.get("pub_type") == "conference":
        await _enrich_conference(pub, api, candidate_name)
    return pub


async def enrich_publications(pubs: list[dict], candidate_name: str | None) -> tuple[list[dict], bool]:
    """Return enriched copies, and whether every lookup service answered."""
    if not pubs:
        return [], True
    connector = aiohttp.TCPConnector(limit=MAX_CONCURRENT_REQUESTS)
    async with aiohttp.ClientSession(connector=connector) as session:
        api = ResearchApi(session)
        enriched = await asyncio.gather(*(_enrich_one(dict(pub), api, candidate_name) for pub in pubs))
    return list(enriched), not api.incomplete
