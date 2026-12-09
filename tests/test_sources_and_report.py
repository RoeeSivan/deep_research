"""Part 4 (brief §4): sources, the report, the research language and the exported research record. No API calls."""

import json

import pytest

from deep_research.manager import manager_instructions
from deep_research.schemas import ReportDraft
from deep_research.state import ResearchSession, detect_language
from deep_research.tools import search_web_impl, write_report_impl
from deep_research.web_search import MockSearchBackend, RawSearchOutcome

from fakes import approved, make_context, message, sample_draft, sample_plan, tool_call
from test_pause_resume import ask, make_service
from test_tools_and_manager import qs


def draft(**changes) -> str:
    return sample_draft(["S1"]).model_copy(update=changes).model_dump_json()


# ---------------------------------------------------------------- sources


async def test_every_source_keeps_id_title_received_url_and_query():
    backend = MockSearchBackend()
    ctx = make_context(approved(ResearchSession("r")), backend=backend)
    await search_web_impl(ctx, "r", qs(2))
    sources = list(ctx.session.sources.values())
    assert [s.source_id for s in sources] == ["S1", "S2", "S3", "S4"]
    for s in sources:
        assert s.title and s.url.startswith("https://mock.invalid/") and s.query in ("query 1", "query 2")
    # each finding points at its sources, and each source at the query it came from
    for r in ctx.session.query_results:
        assert all(ctx.session.sources[sid].query == r.query for sid in r.source_ids)


class CitingBackend:
    """A real-shaped outcome: the summary cites a URL that is not in the result list."""

    async def search(self, query, reason):
        return RawSearchOutcome(
            text_blocks=[("Finding A.", ["https://news.example/a"])],
            results=[("Listed result", "https://list.example/1")],
            cited_titles={"https://news.example/a": "Cited article"},
        )


async def test_a_cited_url_keeps_the_title_from_the_citation():
    ctx = make_context(approved(ResearchSession("r")), backend=CitingBackend())
    await search_web_impl(ctx, "r", qs(1))
    (s1,) = ctx.session.sources.values()
    assert (s1.title, s1.url) == ("Cited article", "https://news.example/a")


# ---------------------------------------------------------------- report


async def test_links_the_research_did_not_receive_are_removed():
    findings = ("Real [S1] and [the paper](https://mock.invalid/query-1/1). Invented [a study](https://invented.example/x)"
                " and https://also-invented.example/y [S42].")
    ctx = make_context(approved(ResearchSession("r")), writer_steps=[message(draft(findings_md=findings))])
    await search_web_impl(ctx, "r", qs(1))
    await write_report_impl(ctx, "write", "Q?", "")
    report = ctx.session.report
    assert "[the paper](https://mock.invalid/query-1/1)" in report.findings_md
    assert "invented.example" not in report.markdown_report and "a study" in report.findings_md
    assert report.removed_urls == ["https://invented.example/x", "https://also-invented.example/y"]
    assert report.unknown_source_ids == ["S42"] and "[S42]" not in report.markdown_report
    assert "2 link(s) not returned by any search were removed" in report.limitations_md


async def test_assumptions_limitations_and_gaps_come_from_the_state_too():
    plan = sample_plan(2)
    plan.assumptions = ["English-language sources only"]
    session = approved(ResearchSession("r"), plan)
    session.clarifications.append(_assumed())
    backend = MockSearchBackend({"query 2": "fail"})
    empty = ReportDraft(short_summary="S.", findings_md="F [S1].", conclusions_md="C.", limitations_md="",
                        assumptions=[], information_gaps=[], cited_source_ids=["S1"], follow_up_questions=[])
    ctx = make_context(session, backend=backend, writer_steps=[message(empty.model_dump_json())])
    await search_web_impl(ctx, "r", qs(2))
    await write_report_impl(ctx, "write", "Q?", "")
    report = ctx.session.report
    assert report.assumptions[0].startswith("Plan v1 approved by you: teaching, assessment")
    assert "English-language sources only" in report.assumptions
    assert any("Q1 (checkpoint A) you chose to continue with explicit assumptions" in a for a in report.assumptions)
    assert report.information_gaps == ['No usable result for the search: "query 2" (failed).']
    assert "MOCK" in report.limitations_md  # the writer wrote no limitations; the code still lists them
    assert "## Follow-up questions\n- None." in report.markdown_report


def _assumed():
    from deep_research.state import Clarification
    return Clarification(question_id="Q1", checkpoint="A", questions=["Which level?"], answer="(assume)",
                         action="assume")


# ---------------------------------------------------------------- language


@pytest.mark.parametrize("text, default, expected", [
    ("Research AI agents in education", "he", "en"),
    ("חקור סוכני AI בחינוך", "en", "he"),
    ("2025", "he", "he"),  # no letters: the language picked in the UI
    ("", "en", "en"),
])
def test_the_request_language_decides(text, default, expected):
    assert detect_language(text, default) == expected


async def test_hebrew_research_tells_every_agent_to_write_hebrew():
    service, model = make_service([tool_call("plan_research", rationale="plan", request="r", clarifications=[],
                                             constraints=[], change_request=""),
                                   tool_call("ask_user", rationale="b", request=ask("B", "לאשר?"))])
    session = service.create("חקור סוכני AI בחינוך", "conv_t", language="en")
    assert session.language == "he"
    await service.start(session.research_id)
    planner_input = service.services.planner.model.inputs[0]
    assert "Write the plan in Hebrew" in json.dumps(planner_input, ensure_ascii=False)
    ctx = service.context(session.research_id)
    assert "Research language\nHebrew" in manager_instructions(type("W", (), {"context": ctx})(), None)


# ---------------------------------------------------------------- research record


async def test_the_record_is_exported_at_every_pause_and_at_the_end(tmp_path):
    service, _ = make_service([
        tool_call("ask_user", rationale="a", request=ask("A")),
        tool_call("plan_research", rationale="plan", request="r", clarifications=[], constraints=[],
                  change_request=""),
        tool_call("ask_user", rationale="b", request=ask("B", "Which topics?")),
        tool_call("search_web", rationale="s", queries=[{"query": "q1", "reason": "r", "topic": "teaching"}]),
        tool_call("write_report", rationale="w", research_question="Q?", guidance=""),
        message("Done."),
    ])
    service.services.runs_dir = tmp_path
    session = service.create("Research AI agents", "conv_t")
    await service.start(session.research_id)
    state = json.loads((tmp_path / session.research_id / "state.json").read_text())
    assert state["status"] == "waiting" and state["pending"]["question_id"] == "Q1"

    await service.answer(session.research_id, "Q1", "answer", "Universities")
    await service.answer(session.research_id, "Q2", "approve")
    folder = tmp_path / session.research_id
    state = json.loads((folder / "state.json").read_text())
    assert state["status"] == "done" and state["end_code"] == "report_ready"
    assert state["plans"][0]["approved"] is True and state["clarifications"][0]["answer"] == "Universities"
    assert {"source_id", "title", "url", "query"} <= set(state["sources"][0])
    assert (folder / "report.md").read_text().startswith("# Q?")
    events = [json.loads(line)["event"] for line in (folder / "log.jsonl").read_text().splitlines()]
    assert events[0] == "research_created" and events[-1] == "research_end"
