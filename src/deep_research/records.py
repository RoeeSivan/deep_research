"""The research record (brief §3 state, §4 sources and report, §5/§6 evidence).

After every pause and at the end, each research is written to runs/<research_id>/:

| file        | what                                                                                      |
|-------------|-------------------------------------------------------------------------------------------|
| state.json  | ResearchSession.snapshot(): requests, clarifications + answers, every plan version and its |
|             | approval, query results, sources (id, title, URL, query), decisions, counters, reports      |
| report.md   | the latest report, as shown in the UI (only when one was written)                          |
| log.jsonl   | this research's tool-call log events                                                       |

The acceptance scenarios and the impact analysis read these files, so the numbers in the submission come from
the saved state and not from what the model said about itself.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from .logbook import Logbook
from .state import ResearchSession


def export_research(session: ResearchSession, logbook: Logbook, runs_dir: Path) -> Path:
    folder = runs_dir / session.research_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "state.json").write_text(
        json.dumps(session.snapshot(), ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    if session.report is not None:
        (folder / "report.md").write_text(session.report.markdown_report, encoding="utf-8")
    events = [e for e in logbook.events if e["research_id"] == session.research_id]
    (folder / "log.jsonl").write_text(
        "".join(json.dumps(e, ensure_ascii=False, default=str) + "\n" for e in events), encoding="utf-8"
    )
    return folder


def zip_research(folder: Path) -> Path:
    """One downloadable archive of the record (the UI's download button)."""
    return Path(shutil.make_archive(str(folder), "zip", root_dir=folder))
