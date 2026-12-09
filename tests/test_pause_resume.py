"""Brief §3: pause and resume through the service, the same-turn guard, the lock, limits and cancel. No API calls."""

import asyncio

import pytest

from deep_research.conversation import AnswerError
from deep_research.manager import build_manager, run_segment
from deep_research.schemas import ClarificationRequest, ToolError, validate_tool_output
from deep_research.service import ResearchService
from deep_research.state import ResearchSession
from deep_research.web_search import MockSearchBackend

from fakes import ScriptedModel, approved, make_context, message, sample_draft, sample_plan, tool_call


def ask(checkpoint: str = "A", text: str = "Schools or universities?") -> dict:
    return ClarificationRequest(checkpoint=checkpoint, context="ctx",
                                questions=[{"text": text, "options": []}]).model_dump()


def search(*topics: str) -> list:
    return tool_call("search_web", rationale="run", queries=[
        {"query": f"q {t}", "reason": "r", "topic": t} for t in topics or ("teaching",)])


def make_service(steps: list, *, backend=None, planner=1, writer=1, **limits) -> tuple[ResearchService, ScriptedModel]:
    ctx = make_context(ResearchSession("unused"), backend=backend,
                       planner_steps=[message(sample_plan(2).model_dump_json()) for _ in range(planner)],
                       writer_steps=[message(sample_draft(["S1"]).model_dump_json()) for _ in range(writer)],
                       **limits)
    model = ScriptedModel(steps)
    service = ResearchService(settings=ctx.services.settings, services=ctx.services,
                              manager=build_manager(ctx.services.settings, model=model))
    return service, model


PLAN_CALL = tool_call("plan_research", rationale="plan", request="r", clarifications=[], constraints=[],
                      change_request="")

# ---------------------------------------------------------------- the same-turn guard


@pytest.mark.parametrize("order", ["ask_first", "search_first"])
async def test_a_search_sent_with_a_question_does_not_bypass_the_wait(order):
    backend = MockSearchBackend()
    session = approved(ResearchSession("r"))
    ctx = make_context(session, backend=backend)
    searching = search()  # inside the approved scope, so only the guard can stop it
    question = tool_call("ask_user", rationale="direction", request=ask("B"))
    session.approved_plan_version = None  # B is valid: the plan waits for approval
    both = question + searching if order == "ask_first" else searching + question
    model = ScriptedModel([both])
    await run_segment(build_manager(ctx.services.settings, model=model), ctx, "go")
    assert session.status == "waiting" and session.pending.checkpoint == "B"
    assert backend.calls == [] and session.counters.search_queries == 0
    outputs = [i for i in session.history if i.get("type") == "function_call_output"]
    refused = [validate_tool_output(o["output"], ToolError) for o in outputs if '"error"' in o["output"]]
    assert [r.error for r in refused] == ["same_turn_as_question"]


# ---------------------------------------------------------------- the service: ids, lock, isolation


async def test_two_researches_are_kept_apart_and_resume_in_any_order():
    service, _ = make_service([
        tool_call("ask_user", rationale="a: audience", request=ask("A", "A: schools or universities?")),
        tool_call("ask_user", rationale="b: region", request=ask("A", "B: which region?")),
        message("B is closed by its answer."),  # B resumes first and ends without a report
        tool_call("plan_research", rationale="a: plan", request="universities", clarifications=["universities"],
                  constraints=[], change_request=""),
        tool_call("ask_user", rationale="a: approve", request=ask("B", "Approve?")),
    ])
    a = service.create("AI agents in education", conversation_id="conv_a")
    b = service.create("Electric buses", conversation_id="conv_b")
    await service.start(a.research_id)
    await service.start(b.research_id)
    assert a.pending.question_id == b.pending.question_id == "Q1"  # ids are per research
    assert a.status == b.status == "waiting"

    with pytest.raises(AnswerError):  # A's question is not answered through B's id by accident
        await service.answer(b.research_id, "Q2", "answer", "x")
    await service.answer(b.research_id, "Q1", "answer", "Europe")
    assert b.status == "failed" and a.status == "waiting" and a.plans == [] and b.plans == []

    await service.answer(a.research_id, "Q1", "answer", "Universities")
    assert a.status == "waiting" and a.pending.question_id == "Q2" and len(a.plans) == 1
    assert b.plans == [] and b.clarifications[0].answer == "Europe" and a.clarifications[0].answer == "Universities"
    assert [s.research_id for s in service.list("conv_a")] == [a.research_id]


async def test_a_double_click_runs_the_answer_once():
    service, _ = make_service([
        tool_call("ask_user", rationale="audience", request=ask("A")),
        tool_call("plan_research", rationale="plan", request="universities", clarifications=[], constraints=[],
                  change_request=""),
        tool_call("ask_user", rationale="approve", request=ask("B", "Approve?")),
    ])
    s = service.create("AI agents in education")
    await service.start(s.research_id)
    first, second = await asyncio.gather(
        service.answer(s.research_id, "Q1", "answer", "Universities"),
        service.answer(s.research_id, "Q1", "answer", "Universities"),
        return_exceptions=True,
    )
    assert first is s and isinstance(second, AnswerError) and second.code == "busy"
    with pytest.raises(AnswerError) as late:  # the same click arriving after the run: Q1 is answered
        await service.answer(s.research_id, "Q1", "answer", "Universities")
    assert late.value.code == "wrong_question"
    assert len(s.plans) == 1 and s.counters.clarify_rounds == 2 and s.clarifications[0].answer == "Universities"


async def test_a_finished_research_does_not_run_again():
    service, _ = make_service([tool_call("ask_user", rationale="a", request=ask("A"))])
    s = service.create("r")
    await service.start(s.research_id)
    service.cancel(s.research_id)
    assert s.status == "cancelled" and "Cancelled by the user" in s.end_note
    for call in (service.answer(s.research_id, "Q1", "answer", "x"), service.start(s.research_id)):
        with pytest.raises(AnswerError):
            await call
    with pytest.raises(ValueError):
        await run_segment(service.manager, service.context(s.research_id), "again")


# ---------------------------------------------------------------- limits end the research with an explanation


async def test_the_total_manager_turn_limit_ends_the_research_explained():
    service, _ = make_service([
        tool_call("ask_user", rationale="a", request=ask("A")),
        tool_call("plan_research", rationale="plan", request="r", clarifications=[], constraints=[], change_request=""),
        tool_call("plan_research", rationale="again", request="r", clarifications=[], constraints=[], change_request=""),
    ], planner=2, max_manager_turns_total=2)
    s = service.create("r")
    await service.start(s.research_id)
    await service.answer(s.research_id, "Q1", "answer", "Universities")
    assert s.status == "failed" and s.counters.manager_turns == 2  # accumulated across the pause, not reset
    assert "turn limit" in s.end_note and "plan: v1 (not approved)" in s.end_note and "Missing:" in s.end_note


async def test_the_per_segment_turn_limit_ends_the_research_explained():
    steps = [tool_call("plan_research", rationale=f"plan {i}", request="r", clarifications=[], constraints=[],
                       change_request="") for i in range(3)]
    service, _ = make_service(steps, planner=3, manager_max_turns_per_segment=2)
    s = service.create("r")
    await service.start(s.research_id)
    assert s.status == "failed" and "2 turns without reaching a pause" in s.end_note


async def test_the_clarify_limit_never_skips_the_plan_approval():
    backend = MockSearchBackend()
    service, model = make_service([
        tool_call("ask_user", rationale="audience", request=ask("A")),
        tool_call("plan_research", rationale="plan", request="r", clarifications=[], constraints=[], change_request=""),
        tool_call("ask_user", rationale="approve", request=ask("B", "Approve?")),  # refused: limit
        search(),  # refused: not approved
        message("I could not get the plan approved, so nothing was searched."),
    ], backend=backend, max_clarify_rounds=1)
    s = service.create("r")
    await service.start(s.research_id)
    await service.answer(s.research_id, "Q1", "answer", "Universities")
    assert s.status == "failed" and backend.calls == [] and s.approved_plan_version is None
    assert "never approved" in s.end_note and s.counters.clarify_rounds == 1
    assert "approval is mandatory" in str(model.inputs[3][-1])


async def test_a_model_error_ends_the_research_as_failed_not_a_crash():
    service, _ = make_service([])  # the scripted model raises on its first call
    s = service.create("r")
    await service.start(s.research_id)
    assert s.status == "failed" and "The run failed" in s.end_note and "Completed:" in s.end_note


# ---------------------------------------------------------------- cancel


async def test_cancel_while_working_stops_after_the_current_step():
    backend = MockSearchBackend(delay=0.2)
    service, _ = make_service([search(), tool_call("write_report", rationale="w", research_question="q", guidance="")],
                              backend=backend)
    s = service.create("r")
    approved(s)
    task = asyncio.create_task(service.start(s.research_id))
    await asyncio.sleep(0.05)
    assert service.is_running(s.research_id) and s.status == "working"
    service.cancel(s.research_id)
    await task
    assert s.status == "cancelled" and len(backend.calls) == 1  # the running search finished
    assert s.report is None and s.counters.agent_runs == 0  # the writer never ran
    assert "Cancelled by the user" in s.end_note


async def test_cancel_that_lands_just_before_a_tool_ends_as_cancelled_not_failed():
    """Found by acceptance scenario 6: the stop raised when a tool is about to start arrives wrapped by the SDK."""
    service, model = make_service([PLAN_CALL, message("unused")])
    s = service.create("Research AI agents in education")
    respond = model.get_response

    async def cancel_during_the_model_call(*args, **kwargs):
        s.cancel_requested = True  # the user clicks Cancel while the manager is deciding
        return await respond(*args, **kwargs)

    model.get_response = cancel_during_the_model_call
    await service.start(s.research_id)
    assert s.status == "cancelled" and s.end_code == "cancelled"
    assert s.plans == [] and "Cancelled by the user" in s.end_note
