"""The 4 tools (called directly) and the manager loop driven by a scripted model. No API calls."""

import json

from deep_research.manager import build_manager, run_segment
from deep_research.schemas import (
    ClarificationRequest,
    PendingQuestion,
    PlanResult,
    SearchBatchResult,
    SearchRequest,
    ToolError,
    WriteResult,
    validate_tool_output,
)
from deep_research.conversation import submit_answer
from deep_research.state import ResearchSession
from deep_research.tools import (
    ask_user_impl,
    pause_on_pending_question,
    plan_research_impl,
    search_web_impl,
    write_report_impl,
)

from fakes import ScriptedModel, approved, fake_settings, make_context, message, sample_draft, sample_plan, tool_call


def qs(n: int) -> list[SearchRequest]:
    return [SearchRequest(query=f"query {i}", reason="r", topic="teaching") for i in range(1, n + 1)]


QUESTION = {"text": "Schools or universities?", "options": ["Schools", "Universities"]}

# ---------------------------------------------------------------- plan_research


async def test_plan_research_stores_a_new_unapproved_version_and_logs_the_decision():
    ctx = make_context(ResearchSession("AI agents in education"),
                       planner_steps=[message(sample_plan().model_dump_json())])
    out = validate_tool_output(
        await plan_research_impl(ctx, "need a plan", "AI agents in universities", ["higher ed"], [], ""), PlanResult
    )
    s = ctx.session
    assert out.plan_version == 1 and out.approved is False
    assert s.current_plan.plan.topics == ["teaching", "assessment"]
    assert s.updated_request == "AI agents in universities" and s.original_request == "AI agents in education"
    assert s.decisions[-1].action == "plan_research" and s.decisions[-1].reason == "need a plan"
    assert s.counters.agent_runs == 1


async def test_plan_is_trimmed_to_the_batch_limit():
    ctx = make_context(ResearchSession("r"), planner_steps=[message(sample_plan(9).model_dump_json())])
    out = validate_tool_output(await plan_research_impl(ctx, "r", "req", [], [], ""), PlanResult)
    assert len(out.plan.searches) == 6 and "Trimmed" in out.note


# ---------------------------------------------------------------- search_web


async def test_search_web_returns_contract_and_counts_queries():
    ctx = make_context(approved(ResearchSession("r")))
    out = validate_tool_output(await search_web_impl(ctx, "run plan", qs(3)), SearchBatchResult)
    assert [r.status for r in out.results] == ["ok"] * 3
    assert len(out.new_sources) == 6 and out.searches_used == 3 and out.searches_remaining == 12
    assert ctx.session.counters.search_queries == 3 and len(ctx.session.query_results) == 3


async def test_search_web_rejects_an_oversized_batch():
    ctx = make_context(approved(ResearchSession("r")))
    out = validate_tool_output(await search_web_impl(ctx, "r", qs(7)), ToolError)
    assert out.error == "batch_too_large" and ctx.session.counters.search_queries == 0


async def test_search_budget_is_enforced():
    ctx = make_context(approved(ResearchSession("r")), max_search_queries=4)
    first = validate_tool_output(await search_web_impl(ctx, "r", qs(3)), SearchBatchResult)
    partial = validate_tool_output(await search_web_impl(ctx, "r", qs(3)), SearchBatchResult)
    assert len(first.results) == 3 and len(partial.results) == 1 and partial.searches_remaining == 0
    blocked = validate_tool_output(await search_web_impl(ctx, "r", qs(1)), ToolError)
    assert blocked.error == "search_limit_reached"


# ---------------------------------------------------------------- write_report


async def test_write_report_needs_findings():
    ctx = make_context(approved(ResearchSession("r")))
    assert validate_tool_output(await write_report_impl(ctx, "r", "q", ""), ToolError).error == "no_findings"


async def test_report_cites_only_registry_sources_and_flags_unknown_ids():
    ctx = make_context(approved(ResearchSession("r")), writer_steps=[message(sample_draft(["S1", "S2", "S99"]).model_dump_json())])
    await search_web_impl(ctx, "r", qs(1))  # registers S1, S2
    out = validate_tool_output(await write_report_impl(ctx, "write", "Question?", "focus"), WriteResult)
    report = ctx.session.report
    assert out.unknown_source_ids == ["S99"] and report.cited_source_ids == ["S1", "S2"]
    assert "https://mock.invalid/query-1/1" in report.markdown_report and "MOCK" in report.markdown_report
    assert "S99" not in report.findings_md and "were removed: S99" in report.limitations_md
    assert "## Findings" in report.markdown_report


async def test_a_hebrew_research_gets_hebrew_headings():
    session = approved(ResearchSession("r", language="he"))
    ctx = make_context(session, writer_steps=[message(sample_draft(["S1"]).model_dump_json())])
    await search_web_impl(ctx, "r", qs(1))
    await write_report_impl(ctx, "write", "סוכני AI בהשכלה גבוהה", "")
    assert "## ממצאים" in ctx.session.report.markdown_report and ctx.session.report.language == "he"


# ---------------------------------------------------------------- ask_user


async def test_ask_user_creates_a_pending_question_and_waits():
    ctx = make_context(ResearchSession("r"), planner_steps=[message(sample_plan().model_dump_json())])
    await plan_research_impl(ctx, "r", "req", [], [], "")
    req = ClarificationRequest(checkpoint="B", context="Plan v1", questions=[QUESTION])
    out = validate_tool_output(await ask_user_impl(ctx, "approval needed", req), PendingQuestion)
    s = ctx.session
    assert out.question_id == "Q1" and out.plan_version == 1 and out.research_id == s.research_id
    assert s.status == "waiting" and s.pending == out and s.counters.clarify_rounds == 1
    assert s.clarifications[0].questions == ["Schools or universities?"] and s.clarifications[0].answer is None


# ---------------------------------------------------------------- the manager


def test_manager_has_the_four_tools_and_stops_at_ask_user():
    m = build_manager(fake_settings(), model=ScriptedModel([]))
    assert {t.name for t in m.tools} == {"plan_research", "search_web", "write_report", "ask_user"}
    assert m.tool_use_behavior is pause_on_pending_question
    assert m.model_settings.parallel_tool_calls is False


async def test_manager_chooses_tools_pauses_at_ask_user_and_resumes_the_same_history():
    """The order below comes from the (scripted) model, not from our code: the code only runs what it picks."""
    session = ResearchSession("AI agents in education")
    ctx = make_context(session, planner_steps=[message(sample_plan(2).model_dump_json())],
                       writer_steps=[message(sample_draft(["S1"]).model_dump_json())])
    model = ScriptedModel([
        tool_call("ask_user", rationale="audience missing",
                  request={"checkpoint": "A", "context": "Broad request", "questions": [QUESTION]}),
        # --- resume after the answer
        tool_call("plan_research", rationale="answer received", request="AI agents in universities",
                  clarifications=["universities"], constraints=[], change_request=""),
        tool_call("ask_user", rationale="plan v1 needs approval",
                  request={"checkpoint": "B", "context": "Plan v1", "questions": [{"text": "Approve?", "options": []}]}),
        # --- resume after the approval
        tool_call("search_web", rationale="run plan",
                  queries=[{"query": "q1", "reason": "r", "topic": "teaching"},
                           {"query": "q2", "reason": "r", "topic": "assessment"}]),
        tool_call("write_report", rationale="topics covered", research_question="AI agents in universities",
                  guidance="universities"),
        message("The report is ready."),
    ])
    manager = build_manager(ctx.services.settings, model=model)

    first = await run_segment(manager, ctx, "AI agents in education")
    pending = validate_tool_output(first.final_output, PendingQuestion)
    assert session.status == "waiting" and pending.question_id == "Q1"
    assert session.counters.manager_turns == 1 and session.counters.search_queries == 0  # nothing ran past the pause
    history_len = len(session.history)

    second = await run_segment(manager, ctx, submit_answer(session, "Q1", "answer", "Universities"))
    assert session.status == "waiting" and session.pending.question_id == "Q2"
    # the resumed run saw the earlier conversation (same manager history), plus the answer
    resumed_input = model.inputs[1]
    assert len(resumed_input) == history_len + 1
    assert json.dumps(resumed_input[-1]).find("Universities") > 0

    third = await run_segment(manager, ctx, submit_answer(session, "Q2", "approve"))
    assert third.final_output == "The report is ready."
    assert session.status == "done" and session.report is not None
    assert [d.action for d in session.decisions] == [
        "ask_user", "plan_research", "ask_user", "approve_plan", "search_web", "write_report"]
    assert session.counters.manager_turns == 6 and session.counters.search_queries == 2  # accumulated
    assert session.counters.clarify_rounds == 2
