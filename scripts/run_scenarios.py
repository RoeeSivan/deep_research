"""Acceptance scenarios and the two full demo runs (brief §5).

    uv run python scripts/run_scenarios.py                 # everything
    uv run python scripts/run_scenarios.py --only run1     # one of: run1 run2 s3 s5 s6

| key  | covers            | search | what it does                                                              |
|------|-------------------|--------|---------------------------------------------------------------------------|
| run1 | scenarios 1 + 2   | real   | vague request, answers at A, a change request at B, approval of plan v2    |
| run2 | scenario 4        | real   | detailed request, plan approved as shown, no mid-research question expected|
| s3   | scenario 3        | real   | findings force a choice of direction; the answer at C narrows the scope    |
| s5   | scenario 5        | MOCK   | two conversations, resume of the waiting one, double click, late duplicate |
| s6   | scenario 6        | MOCK   | failed + empty search, search limit, cancel while waiting and while working|

The "user" here is a fixed answer policy per scenario (the answers the brief's scenario table asks for). The
manager is the real model in every scenario; only the search backend is mocked where the table says MOCK, and
mock sources are labelled as such in the state and in the report.

Each research is saved to results/<scenario>/: state.json, report.md, log.jsonl (the research record), plus
transcript.md (questions, answers, every plan version) and trace.md (the tool-call log as a table).
checks.json holds what the script verified on the saved state.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from deep_research.config import Settings, load_settings  # noqa: E402
from deep_research.conversation import AnswerError  # noqa: E402
from deep_research.manager import build_services  # noqa: E402
from deep_research.service import ResearchService  # noqa: E402
from deep_research.state import ResearchSession  # noqa: E402
from deep_research.web_search import AnthropicSearchBackend, MockSearchBackend  # noqa: E402

RESULTS = ROOT / "results"
MAX_PAUSES = 8


# ---------------------------------------------------------------- the scripted user


@dataclass
class Policy:
    """What the user answers at each checkpoint. Lists are used in order; when a list is used up the user
    approves (B) or continues with assumptions (A, C)."""

    a: list[tuple[str, str]] = field(default_factory=list)
    b: list[tuple[str, str]] = field(default_factory=list)
    c: list[tuple[str, str]] = field(default_factory=list)

    def next(self, checkpoint: str) -> tuple[str, str]:
        queue = {"A": self.a, "B": self.b, "C": self.c}[checkpoint]
        if queue:
            return queue.pop(0)
        return ("approve", "") if checkpoint == "B" else ("assume", "")


def pause_record(session: ResearchSession) -> dict:
    """The state at a pause, before the answer: what the user saw and what had run until then."""
    p = session.pending
    return {
        "question_id": p.question_id, "checkpoint": p.checkpoint, "context": p.context,
        "questions": [q.model_dump() for q in p.questions], "plan_version": p.plan_version,
        "status": session.status, "counters": dict(session.counters.__dict__),
        "approved_plan_version": session.approved_plan_version, "sources": len(session.sources),
    }


async def drive(service: ResearchService, session: ResearchSession, policy: Policy,
                pauses: list[dict], started: bool = False) -> None:
    """Start (or continue) a research and answer every question from the policy until it ends."""
    if not started:
        await service.start(session.research_id)
    while session.status == "waiting" and len(pauses) < MAX_PAUSES:
        record = pause_record(session)
        action, text = policy.next(session.pending.checkpoint)
        record["answer"] = {"action": action, "text": text}
        pauses.append(record)
        print(f"    {record['question_id']} ({record['checkpoint']}) -> {action}: {text[:70]}")
        await service.answer(session.research_id, record["question_id"], action, text)


# ---------------------------------------------------------------- saving the evidence


def _cell(value, limit: int = 220) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text.replace("\n", " ").replace("|", "\\|")
    return text if len(text) <= limit else text[:limit] + "…"


def trace_md(events: list[dict], title: str) -> str:
    """The tool-call log as a table: input, output summary, conversation state and failures (brief §6)."""
    lines = [f"# Tool-call log: {title}", "",
             "Counters: s = searches, c = clarification rounds, r = retries, m = manager turns, a = planner/writer runs.",
             "", "| # | time (UTC) | event | tool / choice | input | output summary | state | s·c·r·m·a |",
             "|---|---|---|---|---|---|---|---|"]
    for i, e in enumerate(events, 1):
        c = e["counters"]
        what = e.get("tool") or ", ".join(e.get("chose", [])) or e.get("action", "")
        if e["event"] == "tool_error":
            what = f"**FAILED** {what}"
        if e.get("same_turn_guard"):
            what += " (same-turn guard armed)"
        if e.get("rationale"):
            what += f"<br><i>{_cell(e['rationale'], 140)}</i>"
        counters = f"{c['search_queries']}·{c['clarify_rounds']}·{c['retries']}·{c['manager_turns']}·{c['agent_runs']}"
        lines.append(f"| {i} | {e['ts'][11:19]} | {e['event']} | {what} | {_cell(e.get('input', ''))} | "
                     f"{_cell(e.get('output', ''))} | {e['status']} | {counters} |")
    return "\n".join(lines) + "\n"


def transcript_md(state: dict, pauses: list[dict], title: str, search: str) -> str:
    # Hebrew text sits on its own line (a quote or a list item), so each line keeps one reading direction.
    lines = [f"# Clarification transcript: {title}", "",
             f"- Research: `{state['research_id']}` · conversation `{state['conversation_id']}` · search: **{search}**",
             f"- Final status: **{state['status']}** ({state['end_code']})", "",
             "**Original request:**", "", f"> {state['original_request']}", "",
             "**Updated request:**", "", f"> {state['updated_request']}", ""]
    for p in pauses:
        c = p["counters"]
        lines += [f"## {p['question_id']} · checkpoint {p['checkpoint']}"
                  + (f" · plan v{p['plan_version']}" if p["plan_version"] else ""), "",
                  f"State at the pause: status `{p['status']}`, searches run {c['search_queries']}, sources "
                  f"{p['sources']}, approved plan version: {p['approved_plan_version']}.", "",
                  "**Manager:**", "", f"> {p['context']}", ""]
        for i, q in enumerate(p["questions"], 1):
            lines += [f"**Question {i}:**", "", f"> {q['text']}", ""]
            lines += [f"- {o}" for o in q["options"]] + ([""] if q["options"] else [])
        a = p["answer"]
        lines += [f"**User ({a['action']}):**", "", f"> {a['text'] or '(no text)'}", ""]
    lines += ["## Plan versions", ""]
    for plan in state["plans"]:
        lines += [f"### Plan v{plan['version']}" + (" (approved by the user)" if plan["approved"] else " (not approved)"),
                  "", "Research question:", "", f"> {plan['research_question']}", "", "Scope:", "",
                  f"> {plan['scope_note']}", "",
                  "| topic | query |", "|---|---|"]
        lines += [f"| {_cell(s['topic'])} | {_cell(s['query'])} |" for s in plan["searches"]]
        lines.append("")
    lines += ["## Searches that actually ran", "", "| query | status | attempts | sources |", "|---|---|---|---|"]
    lines += [f"| {_cell(r['query'])} | {r['status']}{' (MOCK)' if r['mock'] else ''} | {r['attempts']} | "
              f"{len(r['source_ids'])} |" for r in state["query_results"]]
    lines += ["", "## Manager decisions (action + operational reason)", ""]
    lines += [f"- `{d['action']}`  \n  {d['reason']}" for d in state["decisions"]]
    return "\n".join(lines) + "\n"


def save(service: ResearchService, session: ResearchSession, folder: Path, pauses: list[dict], title: str,
         search: str) -> dict:
    """Copy the research record into results/ and add the readable transcript and trace."""
    record = service.export(session.research_id)
    if folder.exists():
        shutil.rmtree(folder)
    shutil.copytree(record, folder)
    state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
    events = [json.loads(line) for line in (folder / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    (folder / "transcript.md").write_text(transcript_md(state, pauses, title, search), encoding="utf-8")
    (folder / "trace.md").write_text(trace_md(events, title), encoding="utf-8")
    return state


def searches_between(events: list[dict], first_question: str, approved_version: int) -> int:
    """Search calls logged after a question opened and before the plan approval (must be 0)."""
    inside, count = False, 0
    for e in events:
        if e["event"] == "tool_call" and e.get("tool") == "ask_user" and first_question in e.get("output", ""):
            inside = True
        elif e["event"] == "user_answer" and e.get("action") == "approve":
            inside = False
        elif inside and e["event"] == "tool_call" and e.get("tool") == "search_web":
            count += 1
    return count


def write_checks(folder: Path, checks: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    for name, value in checks.items():
        print(f"    check {name}: {value}")


def new_service(settings: Settings, backend) -> ResearchService:
    return ResearchService(settings, services=build_services(settings, search_backend=backend))


def path_of(state: dict) -> list[str]:
    """The route the manager took: its tool calls in order, with the checkpoint for ask_user."""
    asked = iter(c["checkpoint"] for c in state["clarifications"])
    return [f"ask_user({next(asked, '?')})" if d["action"] == "ask_user" else d["action"]
            for d in state["decisions"]]


# ---------------------------------------------------------------- scenarios with real search

RUN1_REQUEST = "חקור סוכני AI בחינוך"
RUN1_A = ("מטרת הדוח: להמליץ להנהלת מוסד לימודים אם להתחיל פיילוט. קהל היעד: הנהלה אקדמית. "
          "רמת החינוך: עוד לא החלטתי, כרגע גם בתי ספר וגם השכלה גבוהה. טווח הזמן: 2023 עד היום. אזור: בינלאומי.")
RUN1_B = "להתמקד בהשכלה גבוהה בלבד ובתוצאות מדידות (ציונים, התמדה, זמן צוות). להוריד את בתי הספר."
RUN1_C = "להעמיק בכיוון שיש לו הכי הרבה תוצאות מדידות. בלי להרחיב את ההיקף."

RUN2_REQUEST = (
    "סקור ראיות מדידות מהשנים 2023 עד 2026 להשפעה של עוזרי הוראה מבוססי בינה מלאכותית יוצרת בקורסי מבוא לתכנות "
    "באוניברסיטאות בארצות הברית ובאירופה. שלושה מדדים: הישגים וציונים, התמדה ונשירה, ועומס על צוות ההוראה. "
    "קהל היעד: ראש תוכנית לימודים במדעי המחשב שמחליט אם להפעיל פיילוט. להעדיף מחקרים ודוחות של מוסדות על פני "
    "חומרי שיווק של ספקים."
)

S3_REQUEST = (
    "חקור סוכני AI בהשכלה גבוהה בשנים 2023 עד 2026, עבור הנהלת אוניברסיטה ששוקלת פיילוט. מעניינים אותי שני סוגי "
    "יישומים: ניסויי הוראה בקורסים, ומערכות שירות לסטודנטים שכבר פועלות. עוד לא החלטתי באיזה מהם להעמיק, "
    "אחליט אחרי שאראה ממצאים ראשוניים."
)
S3_C = ("להעמיק רק במערכות שירות לסטודנטים שכבר פועלות, עם נתוני תוצאה מדידים. לא להמשיך עם ניסויי ההוראה.")


async def run1(settings: Settings) -> None:
    print("run1: vague request with clarifications (scenarios 1 + 2, real search)")
    service = new_service(settings, AnthropicSearchBackend(settings.search_model))
    session = service.create(RUN1_REQUEST)
    pauses: list[dict] = []
    await drive(service, session, Policy(a=[("answer", RUN1_A)], b=[("answer", RUN1_B)], c=[("answer", RUN1_C)]),
                pauses)
    folder = RESULTS / "run1_vague_request"
    state = save(service, session, folder, pauses, "Run 1: vague request (scenarios 1 + 2)", "real web search")
    events = service.services.logbook.events
    first_b = next((p for p in pauses if p["checkpoint"] == "B"), None)
    write_checks(folder, {
        "status": state["status"], "path": path_of(state),
        "scenario1_asked_at_A": bool(pauses) and pauses[0]["checkpoint"] == "A",
        "scenario1_questions": pauses[0]["questions"] if pauses else [],
        "scenario2_searches_run_when_plan_v1_was_shown": first_b["counters"]["search_queries"] if first_b else None,
        "scenario2_search_calls_before_approval": searches_between(events, first_b["question_id"], 0) if first_b else None,
        "scenario2_plan_versions": len(state["plans"]),
        "scenario2_approved_plan_version": state["approved_plan_version"],
        "searches_run": state["counters"]["search_queries"], "sources": len(state["sources"]),
        "real_sources_only": not any(s["mock"] for s in state["sources"]),
        "counters": state["counters"],
    })


async def run2(settings: Settings) -> None:
    print("run2: detailed request, short path (scenario 4, real search)")
    service = new_service(settings, AnthropicSearchBackend(settings.search_model))
    session = service.create(RUN2_REQUEST)
    pauses: list[dict] = []
    await drive(service, session, Policy(), pauses)
    folder = RESULTS / "run2_detailed_request"
    state = save(service, session, folder, pauses, "Run 2: detailed request (scenario 4)", "real web search")
    write_checks(folder, {
        "status": state["status"], "path": path_of(state),
        "asked_at_A": any(p["checkpoint"] == "A" for p in pauses),
        "asked_at_C": any(p["checkpoint"] == "C" for p in pauses),
        "clarification_rounds": state["counters"]["clarify_rounds"],
        "plan_versions": len(state["plans"]), "searches_run": state["counters"]["search_queries"],
        "sources": len(state["sources"]), "real_sources_only": not any(s["mock"] for s in state["sources"]),
        "counters": state["counters"],
    })


async def s3(settings: Settings) -> None:
    print("s3: a choice of direction after initial findings (scenario 3, real search)")
    service = new_service(settings, AnthropicSearchBackend(settings.search_model))
    session = service.create(S3_REQUEST)
    pauses: list[dict] = []
    await drive(service, session, Policy(c=[("answer", S3_C)]), pauses)
    folder = RESULTS / "scenario3_direction_change"
    state = save(service, session, folder, pauses, "Scenario 3: direction chosen at checkpoint C", "real web search")
    c_pause = next((p for p in pauses if p["checkpoint"] == "C"), None)
    after_c = []
    if c_pause:
        seen = False
        for e in service.services.logbook.events:
            if e["event"] == "user_answer" and e.get("question_id") == c_pause["question_id"]:
                seen = True
            elif seen and e["event"] == "tool_call":
                after_c.append(e["tool"])
    write_checks(folder, {
        "status": state["status"], "path": path_of(state),
        "asked_at_C": c_pause is not None,
        "searches_run_when_C_was_asked": c_pause["counters"]["search_queries"] if c_pause else None,
        "tool_calls_after_the_C_answer": after_c,
        "plan_versions": len(state["plans"]), "searches_run": state["counters"]["search_queries"],
        "sources": len(state["sources"]), "counters": state["counters"],
    })


# ---------------------------------------------------------------- scenarios with labelled mock search

S5_A_REQUEST = "Research AI agents in education"
S5_B_REQUEST = "השווה בין שלוש שפות תכנות למתחילים"
S5_A_ANSWER = "Higher education, last three years, worldwide. Goal: decide whether to run a pilot."
S5_B_ANSWER = "Python, JavaScript ו-Java. הקהל: סטודנטים בשנה א'. המטרה: בחירת שפה לקורס מבוא."


async def s5(settings: Settings) -> None:
    print("s5: two conversations, resume and double click (scenario 5, MOCK search)")
    service = new_service(settings, MockSearchBackend(delay=0.5))
    folder = RESULTS / "scenario5_two_conversations"

    a = service.create(S5_A_REQUEST, "conv_A")
    await service.start(a.research_id)  # A stops at its first question
    a_pause = pause_record(a)
    b = service.create(S5_B_REQUEST, "conv_B")
    b_pauses: list[dict] = []
    await drive(service, b, Policy(a=[("answer", S5_B_ANSWER)]), b_pauses)  # B runs to its end while A waits

    a_after_b = pause_record(a)  # A must be exactly where it stopped
    first = asyncio.create_task(service.answer(a.research_id, a_pause["question_id"], "answer", S5_A_ANSWER))
    await asyncio.sleep(0.05)  # the first click is now running
    try:
        await service.answer(a.research_id, a_pause["question_id"], "answer", S5_A_ANSWER)
        second_click = "accepted (BUG)"
    except AnswerError as e:
        second_click = e.code
    await first
    try:  # a late duplicate of the same click, after the first one finished
        await service.answer(a.research_id, a_pause["question_id"], "answer", S5_A_ANSWER)
        late_click = "accepted (BUG)"
    except AnswerError as e:
        late_click = e.code
    a_pause["answer"] = {"action": "answer", "text": S5_A_ANSWER}
    a_pauses = [a_pause]
    await drive(service, a, Policy(), a_pauses, started=True)

    state_a = save(service, a, folder / "conversation_A", a_pauses, "Scenario 5: conversation A (paused, resumed)",
                   "MOCK (labelled fake results)")
    state_b = save(service, b, folder / "conversation_B", b_pauses, "Scenario 5: conversation B", "MOCK (labelled fake results)")
    urls_a, urls_b = {s["url"] for s in state_a["sources"]}, {s["url"] for s in state_b["sources"]}
    answers_q1 = sum(e["event"] == "user_answer" and e["research_id"] == a.research_id
                     and e.get("question_id") == a_pause["question_id"] for e in service.services.logbook.events)
    write_checks(folder, {
        "A_status_while_B_ran": a_after_b["status"], "A_question_kept": a_after_b["question_id"] == a_pause["question_id"],
        "A_counters_unchanged_while_B_ran": a_after_b["counters"] == a_pause["counters"],
        "A_sources_while_B_ran": a_after_b["sources"], "B_status_when_A_resumed": state_b["status"],
        "second_click_while_running": second_click, "late_duplicate_click": late_click,
        "answers_recorded_for_the_question": answers_q1,
        "A_final_status": state_a["status"], "A_path": path_of(state_a), "B_path": path_of(state_b),
        "A_language": state_a["language"], "B_language": state_b["language"],
        "sources_A": len(urls_a), "sources_B": len(urls_b), "shared_sources": len(urls_a & urls_b),
        "A_search_queries_contain_B_topic": any("python" in r["query"].lower() or "java" in r["query"].lower()
                                               for r in state_a["query_results"]),
        "A_counters": state_a["counters"], "B_counters": state_b["counters"],
    })


class FaultyMock(MockSearchBackend):
    """The first distinct query always fails and the second returns nothing; every later query succeeds."""

    def __init__(self) -> None:
        super().__init__()
        self._order: list[str] = []

    def _mode(self, query: str) -> str:
        if query not in self._order:
            self._order.append(query)
        return {0: "fail", 1: "empty"}.get(self._order.index(query), "ok")


S6_REQUEST = ("Compare three note-taking apps for university students: Notion, OneNote and Obsidian. "
              "Criteria: price, offline use and collaboration. Audience: first-year students. Data from 2024-2026.")


async def s6(settings: Settings) -> None:
    print("s6: failures, limits and cancel (scenario 6, MOCK search)")
    root = RESULTS / "scenario6_failures_and_limits"
    mock = "MOCK (labelled fake results)"

    # a. one query fails after all retries, one returns nothing
    service = new_service(settings, FaultyMock())
    session, pauses = service.create(S6_REQUEST), []
    await drive(service, session, Policy(), pauses)
    state = save(service, session, root / "a_failed_and_empty_search", pauses, "Scenario 6a: failed and empty search", mock)
    write_checks(root / "a_failed_and_empty_search", {
        "status": state["status"], "path": path_of(state),
        "query_statuses": [f"{r['status']} x{r['attempts']}" for r in state["query_results"]],
        "retries": state["counters"]["retries"], "retry_limit_per_query": settings.limits.max_retries_per_query,
        "gaps_listed_in_report": state["reports"][-1]["information_gaps"] if state["reports"] else None,
        "report_marks_mock": "MOCK" in (state["reports"][-1]["markdown_report"] if state["reports"] else ""),
        "counters": state["counters"],
    })

    # b. the search limit is used up
    small = replace(settings, limits=replace(settings.limits, max_search_queries=3))
    service = new_service(small, MockSearchBackend())
    session, pauses = service.create(S6_REQUEST), []
    await drive(service, session, Policy(), pauses)
    state = save(service, session, root / "b_search_limit", pauses, "Scenario 6b: search limit of 3", mock)
    errors = [json.loads(e["output"])["error"] if e["output"].startswith("{") else e["output"]
              for e in service.services.logbook.events if e["event"] == "tool_error"]
    write_checks(root / "b_search_limit", {
        "status": state["status"], "path": path_of(state), "search_limit": 3,
        "planned_queries": len(state["plans"][-1]["searches"]) if state["plans"] else 0,
        "searches_run": state["counters"]["search_queries"], "tool_errors": errors,
        "limit_note_in_decisions": [d["reason"] for d in state["decisions"] if "left" in d["reason"]],
        "counters": state["counters"],
    })

    # c. cancel while the research waits for an answer
    service = new_service(settings, MockSearchBackend())
    session = service.create("Research AI agents in education")
    await service.start(session.research_id)
    pauses = [pause_record(session)]
    pauses[0]["answer"] = {"action": "cancel", "text": ""}
    question_id = session.pending.question_id
    service.cancel(session.research_id)
    try:
        await service.answer(session.research_id, question_id, "answer", "too late")
        after_cancel = "accepted (BUG)"
    except AnswerError as e:
        after_cancel = e.code
    state = save(service, session, root / "c_cancel_while_waiting", pauses, "Scenario 6c: cancel while waiting", mock)
    write_checks(root / "c_cancel_while_waiting", {
        "status": state["status"], "end_note": state["end_note"], "answer_after_cancel": after_cancel,
        "searches_run": state["counters"]["search_queries"], "counters": state["counters"],
    })

    # d. cancel while the research is working (the current step finishes, then it stops)
    service = new_service(settings, MockSearchBackend(delay=1.0))
    session = service.create(S6_REQUEST)
    task = asyncio.create_task(service.start(session.research_id))
    await asyncio.sleep(2.0)
    status_at_cancel = session.status
    service.cancel(session.research_id)
    await task
    state = save(service, session, root / "d_cancel_while_working", [], "Scenario 6d: cancel while working", mock)
    write_checks(root / "d_cancel_while_working", {
        "status_when_cancel_was_clicked": status_at_cancel, "status": state["status"],
        "end_note": state["end_note"], "report_written": bool(state["reports"]), "counters": state["counters"],
    })


SCENARIOS = {"run1": run1, "run2": run2, "s3": s3, "s5": s5, "s6": s6}


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(SCENARIOS), action="append")
    args = ap.parse_args()
    settings = load_settings()
    for key in args.only or list(SCENARIOS):
        await SCENARIOS[key](settings)


if __name__ == "__main__":
    asyncio.run(main())
