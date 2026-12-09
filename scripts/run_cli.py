"""Run one research from the terminal (the UI is app.py).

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

from deep_research.config import load_settings  # noqa: E402
from deep_research.conversation import AnswerError, allowed_actions, format_pending  # noqa: E402
from deep_research.manager import build_services  # noqa: E402
from deep_research.service import ResearchService  # noqa: E402
from deep_research.web_search import AnthropicSearchBackend, MockSearchBackend  # noqa: E402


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
    # real search unless --mock is given (an environment variable cannot switch it to mock by accident)
    backend = MockSearchBackend() if args.mock else AnthropicSearchBackend(settings.search_model)
    services = build_services(settings, search_backend=backend)
    print(f"Search: {'MOCK (fake results)' if args.mock else 'real web search'}")
    service = ResearchService(settings, services=services)
    session = service.create(args.request)
    events = service.context(session.research_id).events
    answers = list(args.answer)

    seen = 0
    await service.start(session.research_id)
    while True:
        for line in events[seen:]:
            print("  ·", line)
        seen = len(events)
        if session.status != "waiting":
            break
        print("\n=== WAITING  " + format_pending(session))
        print("actions: " + ", ".join("free text" if a == "answer" else "/" + a for a in allowed_actions(session)))
        raw = answers.pop(0) if answers else input("\nYour answer> ")
        print(f"ANSWER: {raw}")
        action, text = parse(raw)
        try:
            await service.answer(session.research_id, session.pending.question_id, action, text)
        except AnswerError as e:
            print(f"  refused ({e.code}): {e}")

    print(f"\n=== {session.status.upper()}\n{session.end_note}")
    print("Decisions:")
    for d in session.decisions:
        print(f"  - {d.action}: {d.reason}")
    print("Counters:", json.dumps(session.counters.__dict__))
    if session.report:
        print(f"Report: {len(session.report.cited_source_ids)} sources cited, removed ids: "
              f"{session.report.unknown_source_ids}, removed links: {len(session.report.removed_urls)}")
    print(f"Research record: {service.record_dir(session.research_id)}  (state.json, report.md, log.jsonl)")


if __name__ == "__main__":
    asyncio.run(main())
