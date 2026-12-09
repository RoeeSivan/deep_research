"""The Gradio handlers, driven directly (no browser) on a scripted service. No API calls."""

import asyncio

import pytest

import app
from deep_research.schemas import ClarificationRequest

from fakes import message, tool_call
from test_pause_resume import make_service

# output positions (app.OUTPUTS)
RID, QID, PICKER, STATUS, PANEL, QUESTION, PICKS, ANSWER, SEND, APPROVE, ASSUME, CANCEL, PROGRESS, END, REPORT, START = range(16)


def ask(checkpoint: str, options: list[str]) -> dict:
    return ClarificationRequest(checkpoint=checkpoint, context="ctx",
                                questions=[{"text": "Which level?", "options": options}]).model_dump()


@pytest.fixture
def ui(monkeypatch):
    service, _ = make_service([
        tool_call("ask_user", rationale="level", request=ask("A", ["Schools", "Universities"])),
        tool_call("plan_research", rationale="plan", request="universities", clarifications=[], constraints=[],
                  change_request=""),
        tool_call("ask_user", rationale="approve", request=ask("B", [])),
        message("unused"),
    ])
    monkeypatch.setattr(app, "service", service)
    return service


async def last(gen):
    views = [v async for v in gen]
    return views[-1]


async def test_start_shows_the_question_with_the_right_actions(ui):
    view = await last(app.on_start("Research AI agents in education", "conv_t"))
    assert view[QID] == "Q1" and view[PANEL]["visible"] is True and "WAITING" in view[STATUS]
    assert view[SEND]["interactive"] and view[ASSUME]["interactive"] and not view[APPROVE]["interactive"]
    assert view[PICKS]["choices"] == ["1. Schools", "1. Universities"]


async def test_an_answer_resumes_and_b_offers_approve(ui):
    first = await last(app.on_start("Research AI agents in education", "conv_t"))
    view = await last(app._answer_handler("answer")("conv_t", first[RID], "Q1", ["1. Universities"], "for a pilot"))
    session = ui.get(first[RID])
    assert session.clarifications[0].answer == "1. Universities; for a pilot"
    assert view[QID] == "Q2" and view[APPROVE]["interactive"] and not view[ASSUME]["interactive"]
    assert "plan v1" in view[QUESTION]


async def test_a_double_click_in_the_ui_runs_once(ui):
    first = await last(app.on_start("r", "conv_t"))
    click = app._answer_handler("answer")
    a, b = await asyncio.gather(last(click("conv_t", first[RID], "Q1", [], "Universities")),
                                last(click("conv_t", first[RID], "Q1", [], "Universities")))
    assert sum("busy" in v[STATUS] for v in (a, b)) == 1
    assert len(ui.get(first[RID]).plans) == 1


async def test_a_stale_question_id_is_refused_and_cancel_ends_it(ui):
    first = await last(app.on_start("r", "conv_t"))
    view = await last(app._answer_handler("answer")("conv_t", first[RID], "Q7", [], "x"))
    assert "wrong_question" in view[STATUS] and ui.get(first[RID]).status == "waiting"
    view = app.on_cancel("conv_t", first[RID])
    assert "CANCELLED" in view[STATUS] and not view[CANCEL]["interactive"] and "Cancelled by the user" in view[END]


async def test_an_empty_request_is_refused(ui):
    view = await last(app.on_start("   ", "conv_t"))
    assert view[RID] is None and "Type a research request" in view[STATUS]
