"""Tool-call log (brief §6): one JSON line per event with input, output summary, session state and failures.

Replaces the OpenAI trace viewer, which needs an OpenAI key. Files: logs/run_<research_id>.jsonl
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .config import LOGS_DIR
from .state import ResearchSession, now_iso

SUMMARY_CHARS = 400


def _short(value: Any, limit: int = SUMMARY_CHARS) -> Any:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[:limit] + f"... [+{len(text) - limit} chars]"


class Logbook:
    def __init__(self, directory: Path | None = LOGS_DIR, enabled: bool = True):
        self.directory = directory
        self.enabled = enabled and directory is not None
        self.events: list[dict] = []  # also kept in memory for the UI and tests

    def path_for(self, session: ResearchSession) -> Path | None:
        return self.directory / f"run_{session.research_id}.jsonl" if self.directory else None

    def write(self, session: ResearchSession, event: str, **fields: Any) -> dict:
        entry = {
            "ts": now_iso(),
            "conversation_id": session.conversation_id,
            "research_id": session.research_id,
            "event": event,
            **{k: _short(v) if k in ("input", "output") else v for k, v in fields.items()},
            "status": session.status,
            "counters": asdict(session.counters),
        }
        self.events.append(entry)
        if self.enabled:
            path = self.path_for(session)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
        return entry
