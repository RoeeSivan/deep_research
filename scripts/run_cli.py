"""Run one research from the terminal (the Gradio UI comes in Part 3).

    uv run python scripts/run_cli.py "your request" [--answer "first answer" --answer "/approve" ...] [--mock]

Each pause (ask_user) takes the next --answer, or asks on stdin when none are left. An answer is free text, or:
    /approve [note]   approve the plan shown at checkpoint B
    /assume [note]    continue with explicit assumptions instead of answering (A, C)
    /cancel           cancel the research
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from deep_research.config import LOGS_DIR, load_settings  # noqa: E402
from deep_research.conversation import AnswerError, allowed_actions, format_pending, submit_answer  # noqa: E402
from deep_research.manager import build_manager, build_services, run_segment  # noqa: E402
from deep_research.state import ResearchSession  # noqa: E402
from deep_research.tools import ManagerContext  # noqa: E402
from deep_research.web_search import MockSearchBackend  # noqa: E402


def parse(raw: str) -> tuple[str, str]:
    """'/approve looks good' -> ('approve', 'looks good'); free text -> ('answer', text)."""
    for action in ("approve", "assume", "cancel"):
        if raw.strip().startswith("/" + action):
            return action, raw.strip()[len(action) + 1:].strip()
    return "answer", raw


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("request")
    ap.add_argument("--answer", action="append", default=[])
    ap.add_argument("--mock", action="store_true", help="labelled mock search instead of real web search")
    args = ap.parse_args()

    settings = load_settings()
    services = build_services(settings, search_backend=MockSearchBackend() if args.mock else None)
    session = ResearchSession(args.request)
    ctx = ManagerContext(session=session, services=services)
    manager = build_manager(settings)
    answers = list(args.answer)

    message = args.request
    while True:
        seen = len(ctx.events)
        await run_segment(manager, ctx, message)
        for line in ctx.events[seen:]:
            print("  ·", line)
        if session.status != "waiting":
            break
        print("\n=== WAITING  " + format_pending(session))
        print("actions: " + ", ".join("free text" if a == "answer" else "/" + a for a in allowed_actions(session)))
        while True:
            raw = answers.pop(0) if answers else input("\nYour answer> ")
            print(f"ANSWER: {raw}")
            action, text = parse(raw)
            try:
                message = submit_answer(session, session.pending.question_id, action, text, services.logbook)
                break
            except AnswerError as e:
                print(f"  refused ({e.code}): {e}")
        if message is None:  # cancelled
            break

    print(f"\n=== {session.status.upper()}")
    print("Decisions:")
    for d in session.decisions:
        print(f"  - {d.action}: {d.reason}")
    print("Counters:", json.dumps(session.counters.__dict__))
    if session.report:
        out = LOGS_DIR / f"report_{session.research_id}.md"
        out.write_text(session.report.markdown_report, encoding="utf-8")
        print(f"Report: {out}  ({len(session.report.cited_source_ids)} sources cited, "
              f"unknown ids: {session.report.unknown_source_ids})")
    print(f"Log: {services.logbook.path_for(session)}")


if __name__ == "__main__":
    asyncio.run(main())
