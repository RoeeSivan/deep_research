"""The Gradio handlers, driven directly (no browser) on a scripted service. No API calls."""

import asyncio

import pytest

import app
from deep_research.schemas import ClarificationRequest

from fakes import message, tool_call
from test_pause_resume import make_service


def ask(checkpoint: str, options: list[str], text: str = "Which level?", multi: bool = False) -> dict:
    return ClarificationRequest(checkpoint=checkpoint, context="ctx", questions=[
        {"text": text, "options": options, "multi_select": multi}]).model_dump()


PLAN = tool_call("plan_research", rationale="plan", request="universities", clarifications=[], constraints=[],
                 change_request="")


@pytest.fixture
def ui(monkeypatch):
    service, _ = make_service([
        tool_call("ask_user", rationale="level", request=ask("A", ["Schools", "Universities"])),
        PLAN,
        tool_call("ask_user", rationale="approve", request=ask("B", ["Teaching only", "Assessment only"],
                                                               "Narrow the topics?", multi=True)),
        message("unused"),
    ])
    monkeypatch.setattr(app, "service", service)
    return service


async def last(gen):
    views = [v async for v in gen]
    return views[-1]


def slot(view, i=0):
    group, md, radio, checks, other = app.slot_parts[i]
    return {"group": view[group], "md": view[md], "radio": view[radio], "checks": view[checks], "other": view[other]}


def answer(action, research_id, question_id, radio=None, checks=None, other="", lang="en"):
    values = [radio, checks or [], other] + [None, [], ""] * (app.SLOTS - 1)
    return app.answer_handler(action)("conv_t", research_id, question_id, lang, *values)


async def test_a_question_shows_its_options_as_choices(ui):
    view = await last(app.on_start("Research AI agents in education", "conv_t", "en"))
    s = slot(view)
    assert view[app.question] == "Q1" and view[app.qcard]["visible"] is True
    assert s["radio"]["choices"] == ["Schools", "Universities"] and s["radio"]["visible"] and not s["checks"]["visible"]
    assert view[app.assume_btn]["visible"] and not view[app.approve_row]["visible"]
    assert view[app.send_btn]["value"] == "Send answers" and not slot(view, 1)["group"]["visible"]


async def test_an_answer_names_the_question_it_answers_and_b_shows_the_plan(ui):
    first = await last(app.on_start("Research AI agents in education", "conv_t", "en"))
    view = await last(answer("answer", first[app.research], "Q1", radio="Universities", other="for a pilot"))
    session = ui.get(first[app.research])
    assert session.clarifications[0].answer == "Which level? → Universities, for a pilot"
    assert view[app.question] == "Q2" and view[app.approve_row]["visible"] and view[app.approve_btn]["interactive"]
    assert view[app.send_btn]["value"] == "Send changes" and not view[app.assume_btn]["visible"]
    assert "Plan v1" in view[app.plan_html]["value"] and "query 1" in view[app.plan_html]["value"]
    assert slot(view)["checks"]["visible"] and not slot(view)["radio"]["visible"]  # multi_select


async def test_a_pick_at_b_is_a_change_request_and_only_the_button_approves(monkeypatch):
    service, _ = make_service([
        tool_call("ask_user", rationale="a", request=ask("A", ["Schools", "Universities"])), PLAN,
        tool_call("ask_user", rationale="b", request=ask("B", ["Teaching only"], "Narrow?")),
        tool_call("plan_research", rationale="re-plan", request="r", clarifications=[], constraints=[],
                  change_request="Teaching only"),
        tool_call("ask_user", rationale="b2", request=ask("B", ["Teaching only"], "Narrow?")),
        message("unused"),
    ], planner=2)
    monkeypatch.setattr(app, "service", service)
    first = await last(app.on_start("r", "conv_t", "en"))
    rid = first[app.research]
    await last(answer("answer", rid, "Q1", radio="Universities"))
    await last(answer("answer", rid, "Q2", radio="Teaching only"))  # "Send changes"
    session = service.get(rid)
    assert session.approved_plan_version is None and session.clarifications[1].action == "answer"
    view = await last(answer("approve", rid, "Q3", radio="Teaching only"))  # picks are ignored by Approve
    assert session.approved_plan_version == 2 and session.clarifications[2].action == "approve"
    assert session.clarifications[2].answer == "(approve)" and view[app.research] == rid


async def test_a_double_click_in_the_ui_runs_once(ui):
    first = await last(app.on_start("r", "conv_t", "en"))
    rid = first[app.research]
    a, b = await asyncio.gather(last(answer("answer", rid, "Q1", other="Universities")),
                                last(answer("answer", rid, "Q1", other="Universities")))
    assert sum("already working on your answer" in v[app.status]["value"] for v in (a, b)) == 1
    assert len(ui.get(rid).plans) == 1


async def test_an_empty_answer_a_stale_id_and_cancel(ui):
    first = await last(app.on_start("r", "conv_t", "en"))
    rid = first[app.research]
    view = await last(answer("answer", rid, "Q1"))
    assert "Pick an option or write an answer" in view[app.status]["value"] and ui.get(rid).status == "waiting"
    view = await last(answer("answer", rid, "Q7", other="x"))
    assert "already answered" in view[app.status]["value"] and ui.get(rid).status == "waiting"
    view = app.on_cancel("conv_t", rid, "en")
    assert "You cancelled the research" in view[app.end_html]["value"] and not view[app.cancel_btn]["visible"]


async def test_an_empty_request_is_refused(ui):
    view = await last(app.on_start("   ", "conv_t", "en"))
    assert view[app.research] is None and "Type a research request first" in view[app.welcome]["value"]


async def test_a_hebrew_request_switches_the_ui_to_hebrew(ui):
    view = await last(app.on_start("חקור סוכני AI בחינוך", "conv_t", "en"))
    assert ui.get(view[app.research]).language == "he"
    assert view[app.lang_toggle]["value"] == "he" and view[app.root]["elem_classes"] == ["root", "he"]
    assert view[app.send_btn]["value"] == "שליחת תשובות" and "כמה פרטים" in view[app.qhead]


async def test_the_toggle_changes_the_ui_language_and_opening_a_research_restores_its_own(ui):
    first = await last(app.on_start("Research AI agents", "conv_t", "en"))
    rid = first[app.research]
    view = app.on_lang("conv_t", rid, "he")
    assert view[app.root]["elem_classes"] == ["root", "he"] and view[app.cancel_btn]["value"] == "ביטול המחקר"
    assert "המחקר הזה כתוב באנגלית" in view[app.status]["value"]
    view = app.on_open("conv_t", rid, "he")
    assert view[app.lang_toggle]["value"] == "en"


async def test_picks_survive_a_refresh_of_the_same_question(ui):
    first = await last(app.on_start("r", "conv_t", "en"))
    again = app.on_open("conv_t", first[app.research], "en")
    assert "value" not in slot(again)["radio"]  # the same question: the user's pick is not reset
