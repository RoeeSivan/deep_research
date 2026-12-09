"""Contracts (schemas) and the search step, with the labelled mock backend. No API calls."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from deep_research.config import Limits
from deep_research.schemas import (
    ClarificationRequest,
    PlanResult,
    SearchRequest,
    validate_tool_output,
)
from deep_research.state import ResearchSession
from deep_research.web_search import AnthropicSearchBackend, MockSearchBackend, RawSearchOutcome, run_query

from fakes import sample_plan


def q(text: str) -> SearchRequest:
    return SearchRequest(query=text, reason="test", topic="teaching")


# ---------------------------------------------------------------- contracts


def test_clarification_request_allows_one_to_three_questions():
    one = {"text": "Schools or universities?", "options": ["Schools", "Universities"]}
    ClarificationRequest(checkpoint="A", context="c", questions=[one] * 3)
    with pytest.raises(ValidationError):
        ClarificationRequest(checkpoint="A", context="c", questions=[one] * 4)
    with pytest.raises(ValidationError):
        ClarificationRequest(checkpoint="A", context="c", questions=[])
    with pytest.raises(ValidationError):
        ClarificationRequest(checkpoint="D", context="c", questions=[one])


def test_tool_output_json_is_checked_against_its_contract():
    raw = PlanResult(plan_version=1, plan=sample_plan(), approved=False, note="n").model_dump_json()
    assert validate_tool_output(raw, PlanResult).plan.topics == ["teaching", "assessment"]
    with pytest.raises(ValidationError):
        validate_tool_output("Here is the plan: search for AI in education", PlanResult)  # free text
    with pytest.raises(ValidationError):
        validate_tool_output('{"plan_version": 1}', PlanResult)  # missing fields


# ---------------------------------------------------------------- run_query with the mock backend


async def test_ok_query_registers_labelled_sources_with_markers():
    s = ResearchSession("r")
    res = await run_query(s, MockSearchBackend(), q("AI tutoring"), Limits())
    assert res.status == "ok" and res.mock and res.attempts == 1
    assert res.source_ids == ["S1", "S2"]
    assert "[S1]" in res.summary and "[S2]" in res.summary
    assert all(src.mock and src.url.startswith("https://mock.invalid/") for src in s.sources.values())
    assert s.sources["S1"].query == "AI tutoring"


async def test_same_url_keeps_its_source_id():
    s = ResearchSession("r")
    backend = MockSearchBackend()
    await run_query(s, backend, q("same"), Limits())
    second = await run_query(s, backend, q("same"), Limits())
    assert second.source_ids == ["S1", "S2"] and len(s.sources) == 2


async def test_failed_query_is_retried_then_reported_as_failed():
    s = ResearchSession("r")
    res = await run_query(s, MockSearchBackend({"broken": "fail"}), q("broken query"), Limits(max_retries_per_query=2))
    assert res.status == "failed" and res.attempts == 3 and "simulated" in res.error
    assert s.counters.retries == 2 and not s.sources


async def test_flaky_query_succeeds_on_retry():
    s = ResearchSession("r")
    res = await run_query(s, MockSearchBackend({"flaky": "flaky"}), q("flaky one"), Limits())
    assert res.status == "ok" and res.attempts == 2 and s.counters.retries == 1


async def test_empty_query():
    s = ResearchSession("r")
    res = await run_query(s, MockSearchBackend({"nothing": "empty"}), q("nothing here"), Limits())
    assert res.status == "empty" and res.source_ids == [] and res.error is None


# ---------------------------------------------------------------- parsing real Anthropic blocks


def _cite(url):
    return SimpleNamespace(type="web_search_result_location", url=url, title="t", cited_text="x")


def test_anthropic_blocks_are_parsed_into_results_and_citations():
    content = [
        SimpleNamespace(type="server_tool_use"),
        SimpleNamespace(type="web_search_tool_result", content=[
            SimpleNamespace(title="Paper A", url="https://a.example/1"),
            SimpleNamespace(title="Paper B", url="https://b.example/2"),
        ]),
        SimpleNamespace(type="text", text="Trials show gains.", citations=[_cite("https://a.example/1")]),
        SimpleNamespace(type="text", text=" Other text.", citations=None),
    ]
    out = RawSearchOutcome()
    AnthropicSearchBackend._collect(content, out)
    assert out.error is None
    assert out.results == [("Paper A", "https://a.example/1"), ("Paper B", "https://b.example/2")]
    assert out.text_blocks[0] == ("Trials show gains.", ["https://a.example/1"])


def test_anthropic_search_error_object_is_a_failure():
    content = [SimpleNamespace(type="web_search_tool_result", content=SimpleNamespace(error_code="unavailable"))]
    out = RawSearchOutcome()
    AnthropicSearchBackend._collect(content, out)
    assert out.error == "web_search error: unavailable"


async def test_only_urls_the_search_returned_become_sources():
    class Canned:
        async def search(self, query, reason):
            return RawSearchOutcome(
                text_blocks=[("Claim one.", ["https://a.example/1"]), (" Claim two.", [])],
                results=[("Paper A", "https://a.example/1"), ("Paper B", "https://b.example/2")],
            )

    s = ResearchSession("r")
    res = await run_query(s, Canned(), q("x"), Limits())
    assert res.summary == "Claim one. [S1] Claim two."
    assert [src.url for src in s.sources.values()] == ["https://a.example/1"]  # cited only
    assert s.sources["S1"].title == "Paper A" and not s.sources["S1"].mock
