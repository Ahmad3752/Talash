"""Publication lookups, against a local HTTP server."""

import asyncio

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer as LocalServer

from talash import research_enrichment as enrichment


def call(handler, use):
    """Run `use(api, base_url)` against a server that answers with `handler`."""

    async def run():
        application = web.Application()
        application.router.add_get("/{path:.*}", handler)
        async with LocalServer(application) as server, aiohttp.ClientSession() as session:
            api = enrichment.ResearchApi(session)
            return await use(api, str(server.make_url("/")).rstrip("/")), api.incomplete

    return asyncio.run(run())


@pytest.mark.parametrize(
    ("status", "incomplete"), [(200, False), (404, False), (400, False), (429, True), (500, True), (503, True)]
)
def test_only_temporary_failures_mark_the_result_incomplete(status, incomplete):
    async def handler(request):
        return web.json_response({"ok": 1}, status=status)

    result, flagged = call(handler, lambda api, url: api.get_json(f"{url}/x", max_seconds=5))
    assert result == ({"ok": 1} if status == 200 else {})
    assert flagged is incomplete


def test_timeout_and_bad_json_are_reported_as_incomplete():
    async def slow(request):
        await asyncio.sleep(1)

    async def html(request):
        return web.Response(text="<html>down for maintenance</html>")

    assert call(slow, lambda api, url: api.get_json(f"{url}/x", max_seconds=0.05)) == ({}, True)
    assert call(html, lambda api, url: api.get_json(f"{url}/x", max_seconds=5)) == ({}, True)


class RecordingApi:
    def __init__(self, answers=()):
        self.requests, self.answers, self.incomplete = [], dict(answers), False

    async def get_json(self, url, *, max_seconds, params=None, headers=None):
        self.requests.append((url, params))
        return next((answer for part, answer in self.answers.items() if part in url), {})

    async def get_wos_page(self, issn):
        return self.answers.get("wos", "")


def test_values_from_the_cv_cannot_change_the_request():
    api = RecordingApi()
    asyncio.run(enrichment._fetch_crossref_doi(api, "10.1000/x?rows=1#frag", "Jane"))
    asyncio.run(enrichment._fetch_openalex_conf_age(api, "Trends, Tools|Tests"))
    assert api.requests[0][0] == "https://api.crossref.org/works/10.1000/x%3Frows%3D1%23frag"
    filters = [params["filter"].split(":", 1)[1] for _, params in api.requests[1:]]
    assert filters
    assert not any(separator in value for value in filters for separator in ",|")


@pytest.mark.parametrize("venue", ["Proceedings", "Conference", "International Conference", "", None])
def test_generic_venue_has_no_core_rank(venue):
    """ "Proceedings" used to match a rank B conference that contains the word."""
    pub = {"title": None, "pub_type": "conference", "venue": venue}
    result = asyncio.run(enrichment._enrich_one(pub, RecordingApi(), "Jane Sample"))
    assert (result["core_rank"], result["is_a_star"]) == (None, False)


def test_bundled_datasets_load():
    assert set(enrichment.load_scimago().values()) >= {"Q1", "Q2", "Q3", "Q4"}
    assert enrichment._get_core_rank("International Conference on Machine Learning (ICML)", enrichment.load_core()) == "A*"


def test_journal_is_enriched_from_all_sources():
    api = RecordingApi({
        "api.crossref.org/works/": {"message": {"author": [{"given": "Jane", "family": "Sample", "sequence": "first"}],
                                                "publisher": "Sample Press"}},
        "api.openalex.org/sources": {"results": [{"summary_stats": {"2yr_mean_citedness": 2.34567, "h_index": 40}}]},
        "wos": "Journal Citation Reports ... Impact Factor: 3,5",
    })
    pub = {"title": "A Study", "pub_type": "journal", "venue": "Journal of Samples", "issn": "0000-0000",
           "doi": "10.1000/a", "year": 2019}
    result = asyncio.run(enrichment._enrich_one(pub, api, "Jane Sample"))
    assert (result["wos_indexed"], result["impact_factor"], result["avg_citations_2yr"]) == (True, 3.5, 2.346)
    assert result["scopus_indexed"] is True
    assert result["is_legitimate"] is True
    assert result["author_role"].startswith("first")


def test_title_search_fills_only_missing_fields():
    item = {"DOI": "10.1/found", "title": ["A Study of Things"], "ISSN": ["1111-2222"], "container-title": ["Found Journal"],
            "score": 99, "type": "journal-article", "publisher": "P", "published": {"date-parts": [[2018]]}}
    api = RecordingApi({"api.crossref.org": {"message": {"items": [item]}}})
    pub = {"title": "A Study of Things", "venue": "Real Venue", "doi": None, "issn": None, "year": 2020}
    result = asyncio.run(enrichment.resolve_metadata_by_title(pub, api))
    assert (result["doi"], result["issn"], result["venue"], result["year"]) == (
        "10.1/found", "1111-2222", "Real Venue", 2020)
    assert result["pub_type"] == "journal"


def test_no_publications_means_no_lookups():
    assert asyncio.run(enrichment.enrich_publications([], "Jane")) == ([], True)


@pytest.mark.parametrize(
    "record",
    [
        {"published": {"date-parts": [[None]]}},
        {"event": None},
        {"author": [{"family": None, "given": "Jane"}]},
        {"score": None},
    ],
)
def test_one_odd_crossref_record_does_not_stop_the_rest(record):
    """Fields that are null instead of missing used to end research scoring for the candidate."""
    item = {"title": ["A Study"], "score": 90, "DOI": "10.1/x", **record}
    api = RecordingApi({"/works/": {"message": item}, "/works": {"message": {"items": [item]}}})
    pub = {"pub_type": "journal", "title": "A Study", "issn": "1234-5678"}

    resolved = asyncio.run(enrichment.resolve_metadata_by_title(dict(pub), api))
    asyncio.run(enrichment._enrich_journal({**resolved, "doi": "10.1/x"}, api, "Jane Sample"))

    assert api.incomplete is False
