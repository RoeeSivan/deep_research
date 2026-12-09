"""Run one research from the terminal (Part 1 check; the Gradio UI comes in Part 3).

    uv run python scripts/run_cli.py "your request" [--answer "first answer" --answer "second" ...] [--mock]

Each pause (ask_user) takes the next --answer, or asks on stdin when none are left.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from deep_research.config import LOGS_DIR, load_settings  # noqa: E402
from deep_research.manager import build_manager, build_services, run_segment  # noqa: E402
from deep_research.state import ResearchSession  # noqa: E402
from deep_research.tools import ManagerContext  # noqa: E402
from deep_research.web_search import MockSearchBackend  # noqa: E402


def show_pending(session: ResearchSession) -> None:
    p = session.pending
    print(f"\n=== WAITING  {p.question_id} / checkpoint {p.checkpoint}" + (f" / plan v{p.plan_version}" if p.plan_version else ""))
    print(p.context)
    for i, q in enumerate(p.questions, 1):
        print(f"  {i}. {q.text}" + (f"  options: {q.options}" if q.options else ""))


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
        show_pending(session)
        answer = answers.pop(0) if answers else input("\nYour answer> ")
        print(f"ANSWER: {answer}")
        p = session.pending
        session.clarifications[-1].answer = answer  # Part 3 moves this into the service
        session.pending = None
        message = f"[Answer to {p.question_id} / checkpoint {p.checkpoint}] {answer}"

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
