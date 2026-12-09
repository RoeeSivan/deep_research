"""Gradio UI for the deep-research manager (brief §3).

    uv run python app.py                     # real web search
    SEARCH_BACKEND=mock uv run python app.py # labelled mock search, no web calls

Every browser tab is its own conversation. All researches live in one ResearchService for the server run,
so a waiting research can be reopened from the picker and answered later. The UI sends the question id it
showed, so an answer is matched by research id + question id; buttons are disabled while a run is working,
and the service's lock refuses a second click that still gets through.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import gradio as gr

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from deep_research.conversation import AnswerError, allowed_actions, format_pending  # noqa: E402
from deep_research.service import ResearchService  # noqa: E402
from deep_research.state import ResearchSession, new_id  # noqa: E402

service = ResearchService()
LIMITS = service.settings.limits
POLL_SECONDS = 0.5

STATUS_LABEL = {
    "working": "🔄 WORKING",
    "waiting": "⏸️ WAITING FOR YOUR ANSWER",
    "done": "✅ DONE",
    "cancelled": "⛔ CANCELLED",
    "failed": "❌ FAILED",
}


# ---------------------------------------------------------------- rendering


def _options(session: ResearchSession | None) -> list[str]:
    if session is None or session.pending is None:
        return []
    return [f"{i}. {opt}" for i, q in enumerate(session.pending.questions, 1) for opt in q.options]


def _status_md(session: ResearchSession, error: str) -> str:
    c = session.counters
    lines = [
        f"### {STATUS_LABEL[session.status]}",
        f"research `{session.research_id}` · conversation `{session.conversation_id}`"
        + (f" · open question **{session.pending.question_id}** (checkpoint {session.pending.checkpoint})"
           if session.pending else ""),
        f"searches {c.search_queries}/{LIMITS.max_search_queries} · clarification rounds "
        f"{c.clarify_rounds}/{LIMITS.max_clarify_rounds} · retries {c.retries} · manager turns "
        f"{c.manager_turns}/{LIMITS.max_manager_turns_total} · planner/writer runs "
        f"{c.agent_runs}/{LIMITS.max_inner_agent_runs}",
    ]
    if session.updated_request != session.original_request:
        lines.append(f"request: *{session.original_request}* → **{session.updated_request}**")
    if session.current_plan:
        lines.append(f"plan v{session.current_plan.version} · "
                     + ("approved by you" if session.plan_approved else "not approved"))
    if error:
        lines.append(f"> ⚠️ {error}")
    return "\n\n".join(lines)


def _choices(conversation_id: str) -> list[tuple[str, str]]:
    return [(f"{'● ' if s.conversation_id == conversation_id else ''}{s.status} · {s.original_request[:50]} · "
             f"{s.research_id}", s.research_id) for s in service.list()]


def render(conversation_id: str, research_id: str | None, error: str = "") -> tuple:
    """All outputs, in the order of OUTPUTS below."""
    session = service.get(research_id) if research_id else None
    if session is None:
        return (None, None, gr.update(choices=_choices(conversation_id), value=None),
                "Type a research request and press **Start research**." + (f"\n\n> ⚠️ {error}" if error else ""),
                gr.update(visible=False), "", gr.update(choices=[], value=[], visible=False), gr.update(value=""),
                *[gr.update(interactive=False)] * 4, "", "", "", gr.update(interactive=True))
    running = service.is_running(research_id)
    can_answer = session.status == "waiting" and not running
    actions = allowed_actions(session) if can_answer else []
    options = _options(session)
    events = service.context(research_id).events
    return (
        research_id,
        session.pending.question_id if session.pending else None,
        gr.update(choices=_choices(conversation_id), value=research_id),
        _status_md(session, error),
        gr.update(visible=session.pending is not None),
        format_pending(session).replace("\n", "  \n") if session.pending else "",
        gr.update(choices=options, value=[], visible=bool(options), interactive=can_answer),
        gr.update(interactive=can_answer) if can_answer else gr.update(interactive=False, value=""),
        gr.update(interactive="answer" in actions),
        gr.update(interactive="approve" in actions),
        gr.update(interactive="assume" in actions),
        gr.update(interactive=not session.finished),
        "\n".join(f"- {e}" for e in events[-40:]),
        session.end_note.replace("\n", "  \n") if session.finished else "",
        session.report.markdown_report if session.report else "",
        gr.update(interactive=not running),
    )


async def _follow(conversation_id: str, research_id: str, job):
    """Run `job` (a service coroutine) and re-render while it works, so progress shows live."""
    task = asyncio.create_task(job)
    while not task.done():
        yield render(conversation_id, research_id)
        await asyncio.sleep(POLL_SECONDS)
    try:
        task.result()
        yield render(conversation_id, research_id)
    except AnswerError as e:
        yield render(conversation_id, research_id, error=f"{e} ({e.code})")


# ---------------------------------------------------------------- event handlers


async def on_start(request: str, conversation_id: str):
    try:
        session = service.create(request, conversation_id)
    except AnswerError as e:
        yield render(conversation_id, None, error=str(e))
        return
    async for view in _follow(conversation_id, session.research_id, service.start(session.research_id)):
        yield view


def _answer_handler(action: str):
    async def handler(conversation_id: str, research_id: str | None, question_id: str | None, picks: list[str],
                      text: str):
        if not research_id or not question_id:
            yield render(conversation_id, research_id, error="There is no open question.")
            return
        # a picked option keeps its question number ("2. Higher education"), so the manager knows what it answers
        answer = "; ".join(list(picks or []) + ([text.strip()] if text.strip() else []))
        job = service.answer(research_id, question_id, action, answer)
        async for view in _follow(conversation_id, research_id, job):
            yield view
    return handler


def on_cancel(conversation_id: str, research_id: str | None):
    if not research_id:
        return render(conversation_id, None)
    try:
        service.cancel(research_id)
        return render(conversation_id, research_id)
    except AnswerError as e:
        return render(conversation_id, research_id, error=str(e))


def on_open(conversation_id: str, research_id: str | None):
    return render(conversation_id, research_id)


# ---------------------------------------------------------------- layout

with gr.Blocks(title="Deep Research · manager agent") as demo:
    conversation = gr.State()
    research = gr.State()
    question = gr.State()  # the question id the user is looking at (answers quote it)

    gr.Markdown("# Deep Research\nA manager agent plans, asks you when your answer changes the research, "
                "searches the web and writes a sourced report.")
    with gr.Row():
        request_box = gr.Textbox(placeholder="e.g. Research AI agents in education", show_label=False, scale=5,
                                 autofocus=True)
        start_btn = gr.Button("Start research", variant="primary", scale=1)
    with gr.Row():
        picker = gr.Dropdown(label="Researches in this server run (● = this conversation)", choices=[],
                             interactive=True, scale=5)
        refresh_btn = gr.Button("Refresh", scale=1)
    status_md = gr.Markdown()
    with gr.Group(visible=False) as question_panel:
        question_md = gr.Markdown()
        picks = gr.CheckboxGroup(label="Pick options (optional)", choices=[])
        answer_box = gr.Textbox(label="Your answer (free text)", lines=2)
        with gr.Row():
            send_btn = gr.Button("Send answer", variant="primary")
            approve_btn = gr.Button("Approve plan")
            assume_btn = gr.Button("Continue with assumptions")
    cancel_btn = gr.Button("Cancel research", variant="stop", interactive=False)
    end_md = gr.Markdown()
    report_md = gr.Markdown()
    with gr.Accordion("Progress", open=False):
        progress_md = gr.Markdown()

    OUTPUTS = [research, question, picker, status_md, question_panel, question_md, picks, answer_box, send_btn,
               approve_btn, assume_btn, cancel_btn, progress_md, end_md, report_md, start_btn]
    ANSWER_INPUTS = [conversation, research, question, picks, answer_box]

    demo.load(lambda: new_id("conv"), outputs=conversation)
    start_btn.click(on_start, [request_box, conversation], OUTPUTS)
    request_box.submit(on_start, [request_box, conversation], OUTPUTS)
    send_btn.click(_answer_handler("answer"), ANSWER_INPUTS, OUTPUTS)
    approve_btn.click(_answer_handler("approve"), ANSWER_INPUTS, OUTPUTS)
    assume_btn.click(_answer_handler("assume"), ANSWER_INPUTS, OUTPUTS)
    cancel_btn.click(on_cancel, [conversation, research], OUTPUTS)
    picker.input(on_open, [conversation, picker], OUTPUTS)
    refresh_btn.click(on_open, [conversation, research], OUTPUTS)

if __name__ == "__main__":
    # Several researches (and a cancel click) may run at the same time; the service locks each research.
    demo.queue(default_concurrency_limit=16).launch(theme=gr.themes.Soft())
