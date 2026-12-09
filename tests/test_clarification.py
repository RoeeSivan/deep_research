"""Brief §2: the three checkpoints, the code-enforced plan approval and the conversation rules. No API calls."""

import json

import pytest

from deep_research.conversation import AnswerError, allowed_actions, format_pending, submit_answer
from deep_research.manager import build_manager, run_segment
from deep_research.schemas import (
    ClarificationRequest,
    PendingQuestion,
    PlanResult,
    SearchBatchResult,
    SearchRequest,
    ToolError,
    WebSearchItem,
    validate_tool_output,
)
from deep_research.state import ResearchSession
from deep_research.tools import ask_user_impl, plan_research_impl, search_web_impl, write_report_impl
from deep_research.web_search import MockSearchBackend

from fakes import ScriptedModel, approved, make_context, message, sample_plan, tool_call


def q(topic: str = "teaching", text: str = "query 1") -> SearchRequest:
    return SearchRequest(query=text, reason="r", topic=topic)


def ask(checkpoint: str, text: str = "Which focus?") -> ClarificationRequest:
    return ClarificationRequest(checkpoint=checkpoint, context="ctx", questions=[{"text": text, "options": []}])


async def plan(ctx, change: str = "") -> PlanResult:
    return validate_tool_output(await plan_research_impl(ctx, "plan", "req", [], [], change), PlanResult)


def planner_steps(n: int = 1) -> list:
    return [message(sample_plan(2).model_dump_json()) for _ in range(n)]


# ---------------------------------------------------------------- checkpoint B: the approval gate


async def test_search_is_refused_without_a_plan_or_before_the_user_approves_it():
    backend = MockSearchBackend()
    ctx = make_context(ResearchSession("r"), planner_steps=planner_steps(), backend=backend)
    assert validate_tool_output(await search_web_impl(ctx, "go", [q()]), ToolError).error == "no_plan"
    await plan(ctx)
    refused = validate_tool_output(await search_web_impl(ctx, "go", [q()]), ToolError)
    assert refused.error == "plan_not_approved" and "Only the user can approve" in refused.detail
    assert backend.calls == [] and ctx.session.counters.search_queries == 0


async def test_only_the_users_approve_action_opens_the_gate():
    ctx = make_context(ResearchSession("r"), planner_steps=planner_steps())
    await plan(ctx)
    await ask_user_impl(ctx, "approval", ask("B"))
    message_ = submit_answer(ctx.session, "Q1", "approve")
    assert ctx.session.approved_plan_version == 1 and "APPROVED plan v1" in message_
    assert ctx.session.decisions[-1].action == "approve_plan"
    out = validate_tool_output(await search_web_impl(ctx, "go", [q()]), SearchBatchResult)
    assert out.results[0].status == "ok"


async def test_a_new_plan_version_needs_a_new_approval():
    ctx = make_context(ResearchSession("r"), planner_steps=planner_steps(2))
    await plan(ctx)
    await ask_user_impl(ctx, "approval", ask("B"))
    submit_answer(ctx.session, "Q1", "approve")
    v2 = await plan(ctx, change="higher education and measurable outcomes only")
    assert v2.plan_version == 2 and v2.approved is False and "new user approval" in v2.note
    assert validate_tool_output(await search_web_impl(ctx, "go", [q()]), ToolError).error == "plan_not_approved"
    await ask_user_impl(ctx, "approval of v2", ask("B"))
    assert ctx.session.pending.plan_version == 2
    submit_answer(ctx.session, "Q2", "approve")
    assert validate_tool_output(await search_web_impl(ctx, "go", [q()]), SearchBatchResult)


async def test_a_new_topic_is_a_scope_change_but_a_refined_query_is_not():
    ctx = make_context(approved(ResearchSession("r")))
    refused = validate_tool_output(await search_web_impl(ctx, "go", [q(topic="student services")]), ToolError)
    assert refused.error == "outside_approved_scope" and "plan_research" in refused.detail
    refined = [q(topic="Teaching", text="AI tutors in university courses: measured learning gains 2024")]
    assert validate_tool_output(await search_web_impl(ctx, "refine", refined), SearchBatchResult)
    assert ctx.session.approved_plan_version == 1  # no new approval was needed


async def test_the_model_cannot_skip_the_approval():
    """The scripted manager searches right after planning. The code refuses, the manager has to ask."""
    backend = MockSearchBackend()
    session = ResearchSession("AI agents in universities, measurable outcomes, for a pilot recommendation")
    ctx = make_context(session, planner_steps=planner_steps(), backend=backend)
    model = ScriptedModel([
        tool_call("plan_research", rationale="request is specific", request=session.original_request,
                  clarifications=[], constraints=[], change_request=""),
        tool_call("search_web", rationale="skip approval", queries=[q().model_dump()]),
        tool_call("ask_user", rationale="search refused: plan needs approval",
                  request=ask("B").model_dump()),
    ])
    result = await run_segment(build_manager(ctx.services.settings, model=model), ctx, session.original_request)
    assert validate_tool_output(result.final_output, PendingQuestion).checkpoint == "B"
    assert backend.calls == [] and session.counters.search_queries == 0 and session.query_results == []
    assert "plan_not_approved" in json.dumps(model.inputs[2][-1])  # the manager saw the refusal


# ---------------------------------------------------------------- checkpoints in their place


async def test_each_checkpoint_is_refused_at_the_wrong_stage():
    ctx = make_context(ResearchSession("r"), planner_steps=planner_steps())
    assert validate_tool_output(await ask_user_impl(ctx, "x", ask("B")), ToolError).error == "wrong_checkpoint"
    assert validate_tool_output(await ask_user_impl(ctx, "x", ask("C")), ToolError).error == "wrong_checkpoint"
    await plan(ctx)
    assert validate_tool_output(await ask_user_impl(ctx, "x", ask("A")), ToolError).error == "wrong_checkpoint"
    ctx.session.approved_plan_version = 1
    again = validate_tool_output(await ask_user_impl(ctx, "x", ask("B")), ToolError)
    assert "already approved" in again.detail
    assert ctx.session.pending is None and ctx.session.counters.clarify_rounds == 0 and ctx.session.status != "waiting"


async def test_a_refused_question_does_not_pause_the_manager():
    session = ResearchSession("AI agents in education")
    ctx = make_context(session)
    model = ScriptedModel([
        tool_call("ask_user", rationale="direction?", request=ask("C").model_dump()),  # no findings yet
        tool_call("ask_user", rationale="audience missing", request=ask("A", "Schools or universities?").model_dump()),
    ])
    result = await run_segment(build_manager(ctx.services.settings, model=model), ctx, session.original_request)
    pending = validate_tool_output(result.final_output, PendingQuestion)
    assert pending.checkpoint == "A" and pending.question_id == "Q1" and session.counters.clarify_rounds == 1


async def test_checkpoint_c_after_findings_and_the_answer_reaches_the_manager():
    ctx = make_context(approved(ResearchSession("r")))
    await search_web_impl(ctx, "go", [q()])
    out = validate_tool_output(await ask_user_impl(ctx, "two directions", ask("C", "Pilots or live systems?")),
                               PendingQuestion)
    assert out.checkpoint == "C" and allowed_actions(ctx.session) == ["answer", "assume", "cancel"]
    msg = submit_answer(ctx.session, out.question_id, "answer", "Live systems")
    assert msg == f"[Answer to {out.question_id} / checkpoint C] Live systems"


# ---------------------------------------------------------------- waiting means nothing runs


async def test_nothing_runs_while_a_question_is_waiting():
    ctx = make_context(approved(ResearchSession("r")))
    await search_web_impl(ctx, "go", [q()])
    await ask_user_impl(ctx, "direction", ask("C"))
    for out in (await search_web_impl(ctx, "go", [q()]), await write_report_impl(ctx, "w", "q", ""),
                await ask_user_impl(ctx, "again", ask("C"))):
        assert validate_tool_output(out, ToolError).error == "waiting_for_user"
    assert ctx.session.counters.search_queries == 1 and ctx.session.counters.clarify_rounds == 1


# ---------------------------------------------------------------- conversation rules


async def waiting_at(checkpoint: str) -> ResearchSession:
    ctx = make_context(ResearchSession("r"), planner_steps=planner_steps())
    if checkpoint == "B":
        await plan(ctx)
    await ask_user_impl(ctx, "x", ask(checkpoint))
    return ctx.session


@pytest.mark.parametrize("checkpoint, question_id, action, text, code", [
    ("A", "Q9", "answer", "Universities", "wrong_question"),
    ("A", "Q1", "answer", "   ", "empty_answer"),  # silence is not consent
    ("A", "Q1", "approve", "", "nothing_to_approve"),
    ("B", "Q1", "assume", "", "approval_needed"),  # a plan is never accepted by assumption
    ("A", "Q1", "shrug", "x", "invalid_action"),
])
async def test_answers_that_do_not_fit_are_refused_and_change_nothing(checkpoint, question_id, action, text, code):
    session = await waiting_at(checkpoint)
    with pytest.raises(AnswerError) as err:
        submit_answer(session, question_id, action, text)
    assert err.value.code == code
    assert session.status == "waiting" and session.pending is not None
    assert session.clarifications[0].answer is None and session.approved_plan_version is None


async def test_an_answer_is_accepted_once():
    session = await waiting_at("A")
    submit_answer(session, "Q1", "answer", "Universities")
    with pytest.raises(AnswerError) as err:
        submit_answer(session, "Q1", "answer", "Universities")
    assert err.value.code == "no_pending_question"


async def test_continue_with_assumptions_and_cancel():
    session = await waiting_at("A")
    msg = submit_answer(session, "Q1", "assume", "general audience is fine")
    assert "explicit assumptions" in msg and "do not ask about this point again" in msg
    assert session.clarifications[0].action == "assume" and session.status == "working"

    session = await waiting_at("B")
    assert allowed_actions(session) == ["approve", "answer", "cancel"]
    assert submit_answer(session, "Q1", "cancel") is None
    assert session.status == "cancelled" and session.pending is None and session.approved_plan_version is None
    assert session.decisions[-1].action == "cancel"


async def test_the_planner_sees_every_answer_from_the_state():
    ctx = make_context(ResearchSession("AI agents in education"), planner_steps=planner_steps())
    await ask_user_impl(ctx, "audience", ask("A", "Schools or universities?"))
    submit_answer(ctx.session, "Q1", "answer", "Universities, measurable outcomes")
    await plan_research_impl(ctx, "plan", "AI agents in education", [], [], "")  # manager left the answer out
    planner_input = json.dumps(ctx.services.planner.model.inputs[0])
    assert "Schools or universities?" in planner_input and "Universities, measurable outcomes" in planner_input


async def test_plan_b_shows_the_stored_plan_and_every_query_has_a_listed_topic():
    off_topic = sample_plan(2)
    off_topic.searches.append(WebSearchItem(reason="r", query="chatbots for student services", topic="services"))
    ctx = make_context(ResearchSession("r"), planner_steps=[message(off_topic.model_dump_json())])
    out = await plan(ctx)
    assert out.plan.topics == ["teaching", "assessment", "services"]
    await ask_user_impl(ctx, "approval", ask("B"))
    shown = format_pending(ctx.session)
    assert "plan v1" in shown and "Topic: services" in shown and "chatbots for student services" in shown
