"""Gradio UI for the deep-research manager (brief §3, §4).

    uv run python app.py          # real web search (Claude's web_search tool)
    uv run python app.py --mock   # labelled mock search, no web calls (tests and failure demos only)

Language: the English / עברית toggle sets the UI language and direction. A research is written in the language of
its request (an English request gets English questions, plan and report; a Hebrew one Hebrew), and opening a
research switches the toggle to its language.

Every browser tab is its own conversation. All researches live in one ResearchService for the server run, so a
waiting research can be reopened from the list and answered later. The UI sends the question id it showed, so an
answer is matched by research id + question id; buttons are disabled while a run is working, and the service's
lock refuses a second click that still gets through. Approving the plan is its own button: an option picked at
checkpoint B is a change request, never an approval.
"""

from __future__ import annotations

import argparse
import asyncio
import html
import re
import sys
from pathlib import Path

import gradio as gr

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from deep_research.config import load_settings  # noqa: E402
from deep_research.conversation import AnswerError  # noqa: E402
from deep_research.manager import build_services  # noqa: E402
from deep_research.records import zip_research  # noqa: E402
from deep_research.service import ResearchService  # noqa: E402
from deep_research.state import ResearchSession, new_id  # noqa: E402
from deep_research.web_search import AnthropicSearchBackend, MockSearchBackend  # noqa: E402

MOCK = "--mock" in sys.argv
_settings = load_settings()
service = ResearchService(_settings, services=build_services(
    _settings, search_backend=MockSearchBackend() if MOCK else AnthropicSearchBackend(_settings.search_model)))
LIMITS = service.settings.limits
POLL_SECONDS = 0.5
SLOTS = 3  # ask_user allows 1-3 questions

# ---------------------------------------------------------------- texts

T = {
    "en": {
        "title": "Deep Research",
        "subtitle": "Ask a research question. The agent asks you when your answer changes the research, "
                    "shows you the plan before searching, and writes a sourced report.",
        "real": "Real web search", "mock": "MOCK search · fake results",
        "new": "＋ New research", "history": "Researches",
        "placeholder": "What should I research? e.g. Compare AI tutoring tools for first-year university courses",
        "start": "Start research",
        "welcome": "Start a research below. Write in English or Hebrew: the research follows your language.",
        "steps": ["Clarify", "Plan", "Approve", "Search", "Report"],
        "cp": {"A": "A few details", "B": "Approve the plan", "C": "Choose a direction"},
        "q": "Question",
        "plan": "Plan", "rq": "Research question", "scope": "Scope", "assumptions": "Assumptions",
        "queries": "searches",
        "approve": "✓ Approve plan and start searching",
        "approve_hint": "Approving starts the web search with exactly this plan.",
        "changes": "Want changes? Pick or write them below and send. The plan will be updated and shown again.",
        "send": "Send answers", "send_changes": "Send changes",
        "assume": "Skip · continue with assumptions", "cancel": "Cancel research",
        "other": "Other / add detail", "your_answer": "Your answer",
        "pick_one": "pick one", "pick_many": "pick any",
        "stage": {"thinking": "The agent is deciding the next step…", "planning": "Building the research plan…",
                  "searching": "Searching the web ({n} queries)…", "writing": "Writing the report…"},
        "status": {"working": "Working", "waiting": "Waiting for you", "done": "Report ready",
                   "cancelled": "Cancelled", "failed": "Stopped"},
        "end": {"report_ready": "The report is ready.",
                "no_report": "The agent ended without a report.",
                "turn_limit": f"The research reached its limit of {LIMITS.max_manager_turns_total} agent steps.",
                "segment_limit": f"The agent took {LIMITS.manager_max_turns_per_segment} steps without pausing "
                                 "or finishing.",
                "error": "The run failed because of a technical error.",
                "cancelled": "You cancelled the research."},
        "done_list": "Done", "missing_list": "Missing",
        "s_plan": "plan v{v} ({a})", "approved": "approved", "not_approved": "not approved", "no_plan": "no plan",
        "s_search": "{n} searches, {ok} with results, {src} sources", "s_rounds": "{n} question rounds",
        "s_report": "report v{v}", "m_report": "the report", "m_approval": "your approval of plan v{v}",
        "m_failed": "results for: {q}",
        "report": "Report", "sources": "Sources", "dl_report": "⬇ Report (.md)",
        "dl_record": "⬇ Research record (.zip)",
        "src_cols": ("ID", "Source", "From the search", "Cited"),
        "details": "Details: limits and activity log",
        "limits": "Searches {s}/{S} · question rounds {c}/{C} · retries {r} · agent steps {m}/{M} · "
                  "planner/writer runs {a}/{A}",
        "decisions": "Agent decisions",
        "err": {"empty_answer": "Pick an option or write an answer first, or use Skip / Cancel.",
                "busy": "This research is already working on your answer.",
                "wrong_question": "That question was already answered. The screen is now up to date.",
                "stale_plan": "The plan changed since you saw it. Look at the new version.",
                "no_pending_question": "This research is not waiting for an answer.",
                "finished": "This research has already ended.", "empty_request": "Type a research request first.",
                "unknown_research": "That research was not found."},
        "lang_note": "This research is in {lang}.",
    },
    "he": {
        "title": "מחקר מעמיק",
        "subtitle": "שאלו שאלת מחקר. הסוכן ישאל אתכם כשהתשובה משנה את המחקר, יציג את התוכנית לפני החיפוש "
                    "ויכתוב דוח עם מקורות.",
        "real": "חיפוש אמיתי ברשת", "mock": "חיפוש MOCK · תוצאות מדומות",
        "new": "＋ מחקר חדש", "history": "מחקרים",
        "placeholder": "מה לחקור? למשל: השוואת כלי AI לחונכות בקורסים של שנה א' באוניברסיטה",
        "start": "התחלת מחקר",
        "welcome": "התחילו מחקר למטה. אפשר לכתוב בעברית או באנגלית: המחקר ייכתב בשפה שבה כתבתם.",
        "steps": ["הבהרה", "תוכנית", "אישור", "חיפוש", "דוח"],
        "cp": {"A": "כמה פרטים", "B": "אישור התוכנית", "C": "בחירת כיוון"},
        "q": "שאלה",
        "plan": "תוכנית", "rq": "שאלת המחקר", "scope": "היקף", "assumptions": "הנחות", "queries": "חיפושים",
        "approve": "✓ לאשר את התוכנית ולהתחיל לחפש",
        "approve_hint": "האישור מפעיל את החיפוש ברשת לפי התוכנית הזו בדיוק.",
        "changes": "רוצים לשנות? בחרו או כתבו למטה ושלחו. התוכנית תעודכן ותוצג שוב לאישור.",
        "send": "שליחת תשובות", "send_changes": "שליחת שינויים",
        "assume": "דילוג · להמשיך לפי הנחות", "cancel": "ביטול המחקר",
        "other": "אחר / פירוט", "your_answer": "התשובה שלך",
        "pick_one": "בחרו אחת", "pick_many": "אפשר לבחור כמה",
        "stage": {"thinking": "הסוכן מחליט על הצעד הבא…", "planning": "בונה את תוכנית המחקר…",
                  "searching": "מחפש ברשת ({n} שאילתות)…", "writing": "כותב את הדוח…"},
        "status": {"working": "בעבודה", "waiting": "ממתין לך", "done": "הדוח מוכן", "cancelled": "בוטל",
                   "failed": "נעצר"},
        "end": {"report_ready": "הדוח מוכן.",
                "no_report": "הסוכן סיים בלי דוח.",
                "turn_limit": f"המחקר הגיע למגבלה של {LIMITS.max_manager_turns_total} צעדי סוכן.",
                "segment_limit": f"הסוכן ביצע {LIMITS.manager_max_turns_per_segment} צעדים בלי לעצור או לסיים.",
                "error": "הריצה נכשלה בגלל תקלה טכנית.",
                "cancelled": "ביטלת את המחקר."},
        "done_list": "הושלם", "missing_list": "חסר",
        "s_plan": "תוכנית v{v} ({a})", "approved": "מאושרת", "not_approved": "לא מאושרת", "no_plan": "אין תוכנית",
        "s_search": "{n} חיפושים, {ok} עם תוצאות, {src} מקורות", "s_rounds": "{n} סבבי שאלות",
        "s_report": "דוח v{v}", "m_report": "הדוח", "m_approval": "האישור שלך לתוכנית v{v}",
        "m_failed": "תוצאות עבור: {q}",
        "report": "דוח", "sources": "מקורות", "dl_report": "⬇ הדוח (md)", "dl_record": "⬇ תיעוד המחקר (zip)",
        "src_cols": ("מזהה", "מקור", "מהחיפוש", "צוטט"),
        "details": "פרטים: מגבלות ויומן פעילות",
        "limits": "חיפושים {s}/{S} · סבבי שאלות {c}/{C} · ניסיונות חוזרים {r} · צעדי סוכן {m}/{M} · "
                  "הרצות מתכנן/כותב {a}/{A}",
        "decisions": "החלטות הסוכן",
        "err": {"empty_answer": "בחרו אפשרות או כתבו תשובה, או השתמשו בדילוג / ביטול.",
                "busy": "המחקר כבר מעבד את התשובה שלך.",
                "wrong_question": "השאלה הזו כבר נענתה. המסך עודכן.",
                "stale_plan": "התוכנית השתנתה מאז שראית אותה. עברו על הגרסה החדשה.",
                "no_pending_question": "המחקר לא ממתין לתשובה.",
                "finished": "המחקר כבר הסתיים.", "empty_request": "כתבו קודם בקשת מחקר.",
                "unknown_research": "המחקר לא נמצא."},
        "lang_note": "המחקר הזה כתוב ב{lang}.",
    },
}
LANG_NAMES = {"en": {"en": "English", "he": "Hebrew"}, "he": {"en": "אנגלית", "he": "עברית"}}
STATUS_ICON = {"working": "⏳", "waiting": "💬", "done": "✅", "cancelled": "⛔", "failed": "⚠️"}


def esc(text: str) -> str:
    return html.escape(text or "")


# ---------------------------------------------------------------- pieces of the view


def _header(lang: str) -> str:
    t = T[lang]
    badge = f'<span class="badge {"mock" if MOCK else "real"}">{t["mock"] if MOCK else t["real"]}</span>'
    return f'<div class="hdr"><div><h1>{t["title"]}</h1><p>{t["subtitle"]}</p></div>{badge}</div>'


def _stepper(session: ResearchSession, stage: str, lang: str) -> str:
    done = set()
    if session.plans or any(c.checkpoint == "A" and c.answer for c in session.clarifications):
        done.add(0)
    if session.plans:
        done.add(1)
    if session.plan_approved:
        done.add(2)
    if session.query_results:
        done.add(3)
    if session.report:
        done.add(4)
    current = None
    if session.pending:
        current = {"A": 0, "B": 2, "C": 3}[session.pending.checkpoint]
    elif session.status == "working":
        current = {"planning": 1, "searching": 3, "writing": 4}.get(stage)
        if current is None:
            current = next((i for i in range(5) if i not in done), 4)
    cells = []
    for i, name in enumerate(T[lang]["steps"]):
        cls = "now" if i == current else "done" if i in done else ""
        mark = "✓" if i in done and i != current else str(i + 1)
        cells.append(f'<div class="step {cls}"><span class="dot">{mark}</span><span>{name}</span></div>')
    return f'<div class="stepper">{"".join(cells)}</div>'


def _status(session: ResearchSession, stage: str, count: int, lang: str, error: str) -> str:
    t = T[lang]
    if session.status == "working":
        text = t["stage"].get(stage or "thinking", t["stage"]["thinking"]).format(n=count)
        line = f'<span class="spin"></span>{esc(text)}'
    else:
        line = f'{STATUS_ICON[session.status]} {t["status"][session.status]}'
    out = f'<div class="status {session.status}">{line}</div>'
    if session.language != lang:
        out += f'<div class="note">{t["lang_note"].format(lang=LANG_NAMES[lang][session.language])}</div>'
    if error:
        out += f'<div class="error">⚠️ {esc(error)}</div>'
    return out


def _question_head(session: ResearchSession, lang: str) -> str:
    p = session.pending
    t = T[lang]
    return (f'<div class="qhead"><span class="chip">{t["q"]} {p.question_id} · {t["cp"][p.checkpoint]}</span>'
            f'<p dir="auto">{esc(p.context)}</p></div>')


def _dir(language: str) -> str:
    return "rtl" if language == "he" else "ltr"


def _inline_md(text: str) -> str:
    """The manager's closing message: escaped, with **bold** kept and line breaks left to CSS."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc(text.strip()))


def _plan_card(session: ResearchSession, lang: str) -> str:
    """At B the plan is rendered from the stored version, so the user approves what was really planned."""
    p = session.pending
    if p is None or p.checkpoint != "B" or not p.plan_version:
        return ""
    t = T[lang]
    plan = session.plans[p.plan_version - 1].plan
    topics = []
    for topic in plan.topics:
        items = [s for s in plan.searches if s.topic == topic]
        qs = "".join(f'<li><span class="query"><bdi>{esc(s.query)}</bdi></span>'
                     f'<span class="why">{esc(s.reason)}</span></li>' for s in items)
        topics.append(f'<div class="topic"><div class="tname">{esc(topic)} '
                      f'<small>· {len(items)} {t["queries"]}</small></div><ul>{qs}</ul></div>')
    assumptions = "".join(f'<li>{esc(a)}</li>' for a in plan.assumptions)
    return (f'<div class="plan" dir="{_dir(session.language)}"><div class="ptitle">{t["plan"]} v{p.plan_version}</div>'
            f'<div class="field"><b>{t["rq"]}</b><p>{esc(plan.research_question)}</p></div>'
            f'<div class="field"><b>{t["scope"]}</b><p>{esc(plan.scope_note)}</p></div>'
            f'{"".join(topics)}'
            + (f'<div class="field"><b>{t["assumptions"]}</b><ul>{assumptions}</ul></div>' if assumptions else "")
            + "</div>")


def _end_card(session: ResearchSession, lang: str) -> str:
    """Why the research ended and what is done / missing, from the state (brief §3: an explained end)."""
    if not session.finished:
        return ""
    t = T[lang]
    c = session.counters
    ok = sum(r.status == "ok" for r in session.query_results)
    plan = session.current_plan
    done = [t["s_plan"].format(v=plan.version, a=t["approved"] if session.plan_approved else t["not_approved"])
            if plan else t["no_plan"],
            t["s_search"].format(n=c.search_queries, ok=ok, src=len(session.sources)),
            t["s_rounds"].format(n=c.clarify_rounds)]
    if session.report:
        done.append(t["s_report"].format(v=len(session.reports)))
    missing = []
    if plan is not None and not session.plan_approved:
        missing.append(t["m_approval"].format(v=plan.version))
    missing += [t["m_failed"].format(q=r.query) for r in session.query_results if r.status != "ok"]
    if session.report is None:
        missing.append(t["m_report"])
    reason = t["end"].get(session.end_code, session.end_code)
    detail = ""
    if session.end_code in ("error", "no_report") and session.end_note:
        detail = f'<details><summary>…</summary><pre dir="ltr">{esc(session.end_note)}</pre></details>'
    final = (f'<p dir="{_dir(session.language)}" class="final">{_inline_md(session.final_message)}</p>'
             if session.final_message else "")
    done_ul = "".join(f"<li>{esc(x)}</li>" for x in done)
    missing_ul = "".join(f'<li dir="auto">{esc(x)}</li>' for x in missing)
    return (f'<div class="endcard {session.status}"><b>{reason}</b>{final}'
            f'<div class="lists"><div><span>{t["done_list"]}</span><ul>{done_ul}</ul></div>'
            + (f'<div><span>{t["missing_list"]}</span><ul>{missing_ul}</ul></div>' if missing else "")
            + f"</div>{detail}</div>")


def _sources_md(session: ResearchSession, lang: str) -> str:
    """Every source the searches returned: id, title, the real URL and the query it came from (brief §4)."""
    if not session.sources:
        return ""
    t = T[lang]
    cited = set(session.report.cited_source_ids) if session.report else set()
    rows = [f"| {' | '.join(t['src_cols'])} |", "|---|---|---|---|"]
    for s in session.sources.values():
        title = s.title.replace("|", "/").replace("[", "(").replace("]", ")")
        rows.append(f"| {s.source_id} | [{title}]({s.url}){' · MOCK' if s.mock else ''} | "
                    f"{s.query.replace('|', '/')} | {'✓' if s.source_id in cited else ''} |")
    return "\n".join(rows)


def _details_md(session: ResearchSession, events: list[str], lang: str) -> str:
    t = T[lang]
    c = session.counters
    lines = [t["limits"].format(s=c.search_queries, S=LIMITS.max_search_queries, c=c.clarify_rounds,
                                C=LIMITS.max_clarify_rounds, r=c.retries, m=c.manager_turns,
                                M=LIMITS.max_manager_turns_total, a=c.agent_runs, A=LIMITS.max_inner_agent_runs),
             f"`{session.research_id}` · `{session.conversation_id}`", f"**{t['decisions']}**"]
    lines += [f"- `{d.action}` {d.reason}" for d in session.decisions]
    lines.append("```\n" + "\n".join(events[-60:]) + "\n```")
    return "\n\n".join(lines)


def _history(conversation_id: str) -> list[tuple[str, str]]:
    out = []
    for s in service.list():
        other = "" if s.conversation_id == conversation_id else " ·"  # · = started in another tab
        text = s.original_request if len(s.original_request) <= 44 else s.original_request[:43] + "…"
        out.append((f"{STATUS_ICON[s.status]} {text}{other}", s.research_id))
    return out


def _downloads(session: ResearchSession) -> tuple[str | None, str | None]:
    folder = service.record_dir(session.research_id)
    if folder is None or not (folder / "state.json").exists():
        return None, None
    report = folder / "report.md"
    zipped = folder.with_suffix(".zip")
    if session.finished and (not zipped.exists()
                             or zipped.stat().st_mtime < (folder / "state.json").stat().st_mtime):
        zip_research(folder)
    return (str(report) if report.exists() else None), (str(zipped) if zipped.exists() else None)


# ---------------------------------------------------------------- the whole view

_shown: dict[str, str] = {}  # conversation -> "research:question" on screen, so a refresh keeps the user's picks


def render(conversation_id: str, research_id: str | None, lang: str, error: str = "") -> dict:
    """Every output, as {component: update}."""
    t = T[lang]
    session = service.get(research_id) if research_id else None
    view = {
        header: _header(lang), lang_toggle: gr.update(value=lang), root: gr.update(elem_classes=["root", lang]),
        new_btn: gr.update(value=t["new"]),
        history: gr.update(label=t["history"], choices=_history(conversation_id), value=research_id),
        request_box: gr.update(placeholder=t["placeholder"]), start_btn: gr.update(value=t["start"]),
        research: research_id, question: None,
    }
    hidden = gr.update(visible=False)
    if session is None:
        _shown.pop(conversation_id, None)
        view.update({welcome: gr.update(value=f'<div class="welcome">{t["welcome"]}'
                                              + (f'<div class="error">⚠️ {esc(error)}</div>' if error else "")
                                              + "</div>", visible=True),
                     request_view: hidden, stepper: hidden, status: hidden, qcard: hidden, end_html: hidden,
                     report_group: hidden, details: hidden})
        return view

    ctx = service.context(research_id)
    running = service.is_running(research_id)
    pending = session.pending
    can_answer = session.status == "waiting" and not running and pending is not None
    is_b = pending is not None and pending.checkpoint == "B"
    report_path, record_path = _downloads(session)
    view.update({
        welcome: hidden,
        request_view: gr.update(value=f'<div class="bubble" dir="auto">{esc(session.original_request)}</div>',
                                visible=True),
        stepper: gr.update(value=_stepper(session, ctx.stage, lang), visible=True),
        status: gr.update(value=_status(session, ctx.stage, ctx.stage_count, lang, error), visible=True),
        qcard: gr.update(visible=pending is not None),
        question: pending.question_id if pending else None,
        qhead: _question_head(session, lang) if pending else "",
        plan_html: gr.update(value=_plan_card(session, lang), visible=is_b),
        approve_row: gr.update(visible=is_b),
        approve_btn: gr.update(value=t["approve"], interactive=can_answer),
        approve_hint: t["approve_hint"],
        changes_hint: gr.update(value=t["changes"], visible=is_b),
        send_btn: gr.update(value=t["send_changes"] if is_b else t["send"], interactive=can_answer),
        assume_btn: gr.update(value=t["assume"], visible=not is_b, interactive=can_answer),
        cancel_btn: gr.update(value=t["cancel"], visible=not session.finished, interactive=not session.finished),
        end_html: gr.update(value=_end_card(session, lang), visible=session.finished),
        report_group: gr.update(visible=bool(session.report or session.sources)),
        report_tab: gr.update(label=t["report"]),
        sources_tab: gr.update(label=f'{t["sources"]} ({len(session.sources)})'),
        report_md: gr.update(value=session.report.markdown_report if session.report else "",
                             elem_classes=["report", session.language]),
        sources_md: gr.update(value=_sources_md(session, lang), elem_classes=["sources", lang]),
        report_dl: gr.update(value=report_path, label=t["dl_report"], visible=report_path is not None),
        record_dl: gr.update(value=record_path, label=t["dl_record"], visible=record_path is not None),
        details: gr.update(label=t["details"], visible=True),
        details_md: _details_md(session, ctx.events, lang),
    })
    questions = pending.questions if pending else []
    key = f"{research_id}:{pending.question_id}" if pending else ""
    keep = key != "" and _shown.get(conversation_id) == key  # same question as before: keep the user's picks
    _shown[conversation_id] = key
    for i, (s_group, s_md, s_radio, s_checks, s_other) in enumerate(slot_parts):
        if i >= len(questions):
            view.update({s_group: hidden, s_md: "", s_radio: gr.update(visible=False, value=None),
                         s_checks: gr.update(visible=False, value=[]), s_other: gr.update(value="")})
            continue
        q = questions[i]
        multi = q.multi_select and bool(q.options)
        hint = (t["pick_many"] if multi else t["pick_one"]) if q.options else ""
        reset = {} if keep else {"value": None}
        view.update({
            s_group: gr.update(visible=True),
            s_md: f'<div class="qtext" dir="auto"><span class="num">{i + 1}</span><span>{esc(q.text)}</span>'
                  + (f"<small>{hint}</small>" if hint else "") + "</div>",
            s_radio: gr.update(choices=q.options, visible=bool(q.options) and not multi, interactive=can_answer,
                               **reset),
            s_checks: gr.update(choices=q.options, visible=multi, interactive=can_answer,
                                **({} if keep else {"value": []})),
            s_other: gr.update(label=t["other"] if q.options else t["your_answer"], interactive=can_answer,
                               **({} if keep else {"value": ""})),
        })
    return view


async def _follow(conversation_id: str, research_id: str, lang: str, job):
    """Run `job` (a service coroutine) and re-render while it works, so progress shows live."""
    task = asyncio.create_task(job)
    while not task.done():
        yield render(conversation_id, research_id, lang)
        await asyncio.sleep(POLL_SECONDS)
    try:
        task.result()
        yield render(conversation_id, research_id, lang)
    except AnswerError as e:
        yield render(conversation_id, research_id, lang, error=_error_text(e, lang))


def _error_text(e: AnswerError, lang: str) -> str:
    return T[lang]["err"].get(e.code, str(e))


# ---------------------------------------------------------------- event handlers


async def on_start(request: str, conversation_id: str, lang: str):
    try:
        session = service.create(request, conversation_id, language=lang)
    except AnswerError as e:
        yield render(conversation_id, None, lang, error=_error_text(e, lang))
        return
    lang = session.language  # the request's language decides; the toggle follows
    async for view in _follow(conversation_id, session.research_id, lang, service.start(session.research_id)):
        view[request_box] = gr.update(value="", placeholder=T[lang]["placeholder"])
        yield view


def compose_answer(session: ResearchSession | None, values: list) -> str:
    """One line per question: 'question → picked options, free text'. The manager sees what each choice answers."""
    if session is None or session.pending is None:
        return ""
    lines = []
    for i, q in enumerate(session.pending.questions[:SLOTS]):
        radio, checks, other = values[3 * i: 3 * i + 3]
        picked = ([radio] if radio else []) + list(checks or []) + ([other.strip()] if (other or "").strip() else [])
        if picked:
            lines.append(f"{q.text} → {', '.join(picked)}")
    return "\n".join(lines)


def answer_handler(action: str):
    async def handler(conversation_id: str, research_id: str | None, question_id: str | None, lang: str, *values):
        if not research_id or not question_id:
            yield render(conversation_id, research_id, lang, error=T[lang]["err"]["no_pending_question"])
            return
        try:
            session = service.get(research_id)
        except AnswerError as e:
            yield render(conversation_id, None, lang, error=_error_text(e, lang))
            return
        # approve takes the plan as shown; picks at B are a change request and go with "send changes"
        text = "" if action == "approve" else compose_answer(session, list(values))
        async for view in _follow(conversation_id, research_id, lang,
                                  service.answer(research_id, question_id, action, text)):
            yield view
    return handler


def on_cancel(conversation_id: str, research_id: str | None, lang: str):
    if not research_id:
        return render(conversation_id, None, lang)
    try:
        service.cancel(research_id)
        return render(conversation_id, research_id, lang)
    except AnswerError as e:
        return render(conversation_id, research_id, lang, error=_error_text(e, lang))


def on_open(conversation_id: str, research_id: str | None, lang: str):
    """Opening a research shows it in its own language."""
    if research_id:
        try:
            lang = service.get(research_id).language
        except AnswerError:
            research_id = None
    return render(conversation_id, research_id, lang)


def on_lang(conversation_id: str, research_id: str | None, lang: str):
    return render(conversation_id, research_id, lang)


def on_new(conversation_id: str, lang: str):
    return render(conversation_id, None, lang)


# ---------------------------------------------------------------- layout

CSS = """
.gradio-container { max-width: 1180px !important; margin: 0 auto; }
/* Gradio marks every component dir="ltr"; the language class on the root decides instead. A report keeps the
   direction of its own language whatever the UI language. */
.root.he, .root.he .block[dir="ltr"] { direction: rtl; }
.root.he .block.en { direction: ltr; }
.root.en .block.he { direction: rtl; }
.root textarea, .root input[type=text], .root .prose { text-align: start; }
.report p, .report li, .sources td { unicode-bidi: plaintext; }
.sources td:first-child, .sources th:first-child, .sources td:last-child, .sources th:last-child { white-space: nowrap; width: 1%; }
.sources td:nth-child(3) { font-size: 12px; opacity: .75; max-width: 260px; }
.hdr { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; padding: 4px 2px 8px; }
.hdr h1 { font-family: ui-serif, Georgia, 'Times New Roman', serif; font-weight: 500; font-size: 30px; margin: 0; }
.hdr p { margin: 4px 0 0; opacity: .75; max-width: 680px; }
.badge { white-space: nowrap; font-size: 12px; padding: 4px 10px; border-radius: 999px; border: 1px solid; }
.badge.real { color: #2f7a4b; border-color: #2f7a4b55; background: #2f7a4b14; }
.badge.mock { color: #b4541f; border-color: #b4541f66; background: #b4541f17; font-weight: 600; }
.side { border-inline-end: 1px solid var(--border-color-primary); padding-inline-end: 12px; }
.history .wrap { flex-direction: column !important; gap: 4px !important; }
.history label { width: 100%; border-radius: 8px !important; font-size: 13px !important; }
.bubble { margin-inline-start: auto; max-width: 85%; width: fit-content; background: var(--color-accent-soft);
  border-radius: 16px; padding: 10px 16px; white-space: pre-wrap; }
.welcome { padding: 48px 8px; text-align: center; opacity: .8; font-size: 16px; }
.stepper { display: flex; gap: 6px; flex-wrap: wrap; margin: 6px 0; }
.step { display: flex; align-items: center; gap: 8px; padding-block: 6px; padding-inline: 6px 12px;
  border-radius: 999px; border: 1px solid var(--border-color-primary); font-size: 13px; opacity: .55; }
.step .dot { width: 22px; height: 22px; border-radius: 50%; display: inline-flex; align-items: center;
  justify-content: center; font-size: 12px; background: var(--border-color-primary); }
.step.done { opacity: .9; } .step.done .dot { background: #2f7a4b; color: white; }
.step.now { opacity: 1; border-color: var(--color-accent); font-weight: 600; }
.step.now .dot { background: var(--color-accent); color: white; }
.status { font-size: 15px; padding: 4px 2px; display: flex; align-items: center; gap: 10px; }
.status.waiting { color: var(--color-accent); font-weight: 600; }
.spin { width: 14px; height: 14px; border: 2px solid var(--border-color-primary); border-top-color: var(--color-accent);
  border-radius: 50%; animation: spin 0.9s linear infinite; display: inline-block; }
@keyframes spin { to { transform: rotate(360deg); } }
.note { font-size: 13px; opacity: .7; }
.error { margin-top: 6px; padding: 8px 12px; border-radius: 10px; background: #c2412d18; color: #b3361f; }
.qcard { border: 1px solid var(--color-accent) !important; border-radius: 16px !important; padding: 18px !important;
  box-shadow: 0 2px 14px #0000000f; gap: 14px !important; }
.chip { display: inline-block; font-size: 12px; font-weight: 600; padding: 3px 10px; border-radius: 999px;
  background: var(--color-accent-soft); color: var(--color-accent); }
.qhead p { margin: 8px 0 2px; font-size: 15px; }
.qtext { font-size: 16px; font-weight: 600; display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; }
.qtext .num { min-width: 24px; height: 24px; border-radius: 6px; display: inline-flex; align-items: center;
  justify-content: center; background: var(--color-accent-soft); color: var(--color-accent); font-size: 13px; }
.qtext small { font-weight: 400; opacity: .6; font-size: 12px; }
.opts .wrap { display: flex !important; flex-direction: column !important; gap: 8px !important; }
.opts .wrap label { width: 100% !important; padding: 12px 14px !important; border-radius: 10px !important;
  border: 1px solid var(--border-color-primary) !important; background: var(--block-background-fill) !important;
  cursor: pointer; font-size: 15px !important; transition: border-color .15s, background .15s;
  gap: 10px !important; }
.opts .wrap label input { margin: 0 !important; flex: none; }
.opts .wrap label:hover { border-color: var(--color-accent) !important; }
.opts .wrap label.selected { border-color: var(--color-accent) !important; background: var(--color-accent-soft) !important;
  font-weight: 600; }
.plan { border: 1px solid var(--border-color-primary); border-radius: 12px; padding: 14px 16px; margin: 4px 0 8px; }
.ptitle { font-weight: 700; font-size: 15px; margin-bottom: 8px; }
.plan .field b { font-size: 12px; text-transform: uppercase; letter-spacing: .03em; opacity: .6; }
.plan .field p { margin: 2px 0 10px; }
.topic { border-top: 1px solid var(--border-color-primary); padding: 8px 0 4px; }
.tname { font-weight: 600; } .tname small { font-weight: 400; opacity: .6; }
.topic ul, .plan .field ul { margin: 4px 0; padding-inline-start: 20px; }
.topic li { margin: 3px 0; } .query { display: block; } .why { display: block; font-size: 12px; opacity: .6; }
.approve-btn { font-size: 16px !important; padding: 12px !important; }
.hint { font-size: 13px; opacity: .7; }
.endcard { border-radius: 14px; padding: 14px 16px; border: 1px solid var(--border-color-primary); }
.endcard.done { border-color: #2f7a4b66; background: #2f7a4b0d; }
.endcard.failed { border-color: #b4541f66; background: #b4541f0d; }
.endcard .final { margin: 6px 0; white-space: pre-line; }
.endcard .lists { display: flex; gap: 32px; flex-wrap: wrap; margin-top: 6px; font-size: 14px; }
.endcard .lists span { font-weight: 600; font-size: 12px; text-transform: uppercase; opacity: .6; }
.endcard ul { margin: 2px 0; padding-inline-start: 18px; }
.report { font-family: ui-serif, Georgia, 'Times New Roman', serif; font-size: 16px; line-height: 1.65; }
.report.he { font-family: 'Times New Roman', 'David', serif; }
.report h1 { font-size: 26px; } .report h2 { font-size: 20px; margin-top: 1.4em; }
footer { display: none !important; }
"""

# Typing direction follows what is typed (Hebrew right-to-left, English left-to-right), in every text box.
HEAD = """<script>
const setAuto = () => document.querySelectorAll('textarea, input[type=text]').forEach(e => e.setAttribute('dir', 'auto'));
new MutationObserver(setAuto).observe(document.documentElement, {childList: true, subtree: true});
</script>"""

CLAY = gr.themes.Color(c50="#fdf4f0", c100="#fbe6dc", c200="#f5c9b4", c300="#eda585", c400="#e0805a",
                       c500="#c96442", c600="#b05730", c700="#8f4626", c800="#6e361e", c900="#4e2715",
                       c950="#33190d", name="clay")
THEME = gr.themes.Base(
    primary_hue=CLAY, secondary_hue=CLAY, neutral_hue="stone", radius_size="lg",
    font=["-apple-system", "BlinkMacSystemFont", "Segoe UI", "Arial", "sans-serif"],
).set(
    body_background_fill="#faf9f5", body_background_fill_dark="#262624",
    block_background_fill="#ffffff", block_background_fill_dark="#30302e",
    background_fill_primary="#ffffff", background_fill_primary_dark="#30302e",
    background_fill_secondary="#f4f2ec", background_fill_secondary_dark="#2b2b29",
    border_color_primary="#e6e3d8", border_color_primary_dark="#45443f",
    color_accent="#c96442", color_accent_soft="#c964421f", color_accent_soft_dark="#c9644233",
    button_primary_background_fill="#c96442", button_primary_background_fill_dark="#c96442",
    button_primary_background_fill_hover="#b05730", button_primary_background_fill_hover_dark="#d9774f",
    button_primary_text_color="#ffffff", button_primary_text_color_dark="#ffffff",
    block_border_width="1px", block_shadow="none", layout_gap="12px",
)

with gr.Blocks(title="Deep Research · manager agent") as demo:
    conversation = gr.State()
    research = gr.State()
    question = gr.State()  # the question id the user is looking at (answers quote it)

    with gr.Column(elem_classes=["root", "en"]) as root:
        with gr.Row(equal_height=False):
            header = gr.HTML(_header("en"))
            lang_toggle = gr.Radio([("English", "en"), ("עברית", "he")], value="en", show_label=False,
                                   container=False, scale=0, min_width=190)
        with gr.Row(equal_height=False):
            with gr.Column(scale=1, min_width=220, elem_classes=["side"]):
                new_btn = gr.Button(T["en"]["new"], size="sm")
                history = gr.Radio([], label=T["en"]["history"], elem_classes=["history"], interactive=True)
            with gr.Column(scale=4):
                welcome = gr.HTML(f'<div class="welcome">{T["en"]["welcome"]}</div>')
                request_view = gr.HTML(visible=False)
                stepper = gr.HTML(visible=False)
                status = gr.HTML(visible=False)
                with gr.Column(visible=False, elem_classes=["qcard"]) as qcard:
                    qhead = gr.HTML()
                    plan_html = gr.HTML(visible=False)
                    with gr.Column(visible=False) as approve_row:
                        approve_btn = gr.Button(T["en"]["approve"], variant="primary", elem_classes=["approve-btn"])
                        approve_hint = gr.HTML(elem_classes=["hint"])
                    changes_hint = gr.HTML(visible=False, elem_classes=["hint"])
                    slot_parts = []
                    for _ in range(SLOTS):
                        with gr.Column(visible=False) as s_group:
                            s_md = gr.HTML()
                            s_radio = gr.Radio([], show_label=False, container=False, elem_classes=["opts"])
                            s_checks = gr.CheckboxGroup([], show_label=False, container=False, elem_classes=["opts"],
                                                        visible=False)
                            s_other = gr.Textbox(label=T["en"]["other"], lines=1, max_lines=4)
                        slot_parts.append((s_group, s_md, s_radio, s_checks, s_other))
                    with gr.Row():
                        send_btn = gr.Button(T["en"]["send"], variant="primary")
                        assume_btn = gr.Button(T["en"]["assume"])
                        cancel_btn = gr.Button(T["en"]["cancel"], variant="stop")
                end_html = gr.HTML(visible=False)
                with gr.Column(visible=False) as report_group:
                    with gr.Row():
                        report_dl = gr.DownloadButton(T["en"]["dl_report"], visible=False, size="sm")
                        record_dl = gr.DownloadButton(T["en"]["dl_record"], visible=False, size="sm")
                    with gr.Tabs():
                        with gr.Tab(T["en"]["report"]) as report_tab:
                            report_md = gr.Markdown(elem_classes=["report", "en"])
                        with gr.Tab(T["en"]["sources"]) as sources_tab:
                            sources_md = gr.Markdown(elem_classes=["sources", "en"])
                with gr.Accordion(T["en"]["details"], open=False, visible=False) as details:
                    details_md = gr.Markdown()
                with gr.Row(equal_height=True):
                    request_box = gr.Textbox(placeholder=T["en"]["placeholder"], show_label=False, lines=2,
                                             max_lines=6, scale=6, autofocus=True)
                    start_btn = gr.Button(T["en"]["start"], variant="primary", scale=1, min_width=140)

    OUTPUTS = [header, lang_toggle, root, new_btn, history, request_box, start_btn, research, question, welcome,
               request_view, stepper, status, qcard, qhead, plan_html, approve_row, approve_btn, approve_hint,
               changes_hint, send_btn, assume_btn, cancel_btn, end_html, report_group, report_tab, sources_tab,
               report_md, sources_md, report_dl, record_dl, details, details_md,
               *[c for part in slot_parts for c in part]]
    SLOT_VALUES = [c for (_, _, s_radio, s_checks, s_other) in slot_parts for c in (s_radio, s_checks, s_other)]
    ANSWER_INPUTS = [conversation, research, question, lang_toggle, *SLOT_VALUES]

    demo.load(lambda: new_id("conv"), outputs=conversation)
    start_btn.click(on_start, [request_box, conversation, lang_toggle], OUTPUTS)
    request_box.submit(on_start, [request_box, conversation, lang_toggle], OUTPUTS)
    send_btn.click(answer_handler("answer"), ANSWER_INPUTS, OUTPUTS)
    approve_btn.click(answer_handler("approve"), ANSWER_INPUTS, OUTPUTS)
    assume_btn.click(answer_handler("assume"), ANSWER_INPUTS, OUTPUTS)
    cancel_btn.click(on_cancel, [conversation, research, lang_toggle], OUTPUTS)
    history.input(on_open, [conversation, history, lang_toggle], OUTPUTS)
    lang_toggle.input(on_lang, [conversation, research, lang_toggle], OUTPUTS)
    new_btn.click(on_new, [conversation, lang_toggle], OUTPUTS)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="labelled mock search instead of real web search")
    ap.add_argument("--port", type=int, default=None)
    args = ap.parse_args()
    print(f"Search: {'MOCK (fake results)' if MOCK else 'real web search'} · records: {service.services.runs_dir}")
    # Several researches (and a cancel click) may run at the same time; the service locks each research.
    demo.queue(default_concurrency_limit=16).launch(theme=THEME, css=CSS, head=HEAD, server_port=args.port)
