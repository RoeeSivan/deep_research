"""Per-research state the tools read and write.

Part 1 keeps what the tools need: plans, findings, the source registry, the pending question, the report,
the decision log and the counters. Part 2 adds the plan approval (per version) and the answer's action.
Part 3 adds the cancel request and the explained end (what was done, what is missing); the store and the lock
are in service.py. Part 4 adds the research language and `snapshot()`, the full record exported per research.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from .schemas import PendingQuestion, QueryResult, ReportData, SourceRef, WebSearchPlan

Status = Literal["working", "waiting", "done", "cancelled", "failed"]
Language = Literal["en", "he"]
LANGUAGE_NAMES = {"en": "English", "he": "Hebrew"}

_HEBREW = re.compile(r"[\u05d0-\u05ea]")
_LATIN = re.compile(r"[A-Za-z]")


def detect_language(text: str, default: Language = "en") -> Language:
    """The language the user wrote in: Hebrew when Hebrew letters outnumber Latin ones. Text with no letters
    (e.g. only numbers) keeps the default, which is the language picked in the UI."""
    hebrew, latin = len(_HEBREW.findall(text or "")), len(_LATIN.findall(text or ""))
    if hebrew == latin == 0:
        return default
    return "he" if hebrew > latin else "en"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


@dataclass
class Counters:
    """Usage counters. They only grow, across pauses and resumes (brief §3)."""

    search_queries: int = 0  # web searches attempted (each query counts once)
    retries: int = 0  # extra attempts after failures
    clarify_rounds: int = 0  # ask_user calls, plan approval included
    manager_turns: int = 0  # manager LLM calls
    agent_runs: int = 0  # inner planner / writer runs


@dataclass
class PlanRecord:
    version: int
    plan: WebSearchPlan
    created_at: str = field(default_factory=now_iso)


@dataclass
class Clarification:
    question_id: str
    checkpoint: str
    questions: list[str]
    answer: str | None = None  # filled when the user answers
    action: str | None = None  # answer / approve / assume / cancel (conversation.submit_answer)
    answered_at: str | None = None


@dataclass
class Decision:
    """One manager decision: the chosen action and its short operational reason (brief §1)."""

    action: str
    reason: str
    at: str = field(default_factory=now_iso)


@dataclass
class ResearchSession:
    original_request: str
    conversation_id: str = field(default_factory=lambda: new_id("conv"))
    research_id: str = field(default_factory=lambda: new_id("res"))
    status: Status = "working"
    updated_request: str = ""
    clarifications: list[Clarification] = field(default_factory=list)
    plans: list[PlanRecord] = field(default_factory=list)
    approved_plan_version: int | None = None  # set only by conversation.submit_answer (the user's approval)
    query_results: list[QueryResult] = field(default_factory=list)
    sources: dict[str, SourceRef] = field(default_factory=dict)  # source_id -> source
    pending: PendingQuestion | None = None
    reports: list[ReportData] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    counters: Counters = field(default_factory=Counters)
    history: list[Any] = field(default_factory=list)  # manager input list (SDK items)
    final_message: str = ""  # the manager's closing message
    end_note: str = ""  # why the research ended and what is done / missing (set for done, cancelled, failed)
    cancel_requested: bool = False  # set by the UI while working; the run stops at the next step
    language: Language = "en"  # questions, plan and report are written in it (detected from the request)
    end_code: str = ""  # report_ready / no_report / turn_limit / segment_limit / error / cancelled (for the UI)
    created_at: str = field(default_factory=now_iso)

    def __post_init__(self) -> None:
        if not self.updated_request:
            self.updated_request = self.original_request

    # -- plan
    @property
    def current_plan(self) -> PlanRecord | None:
        return self.plans[-1] if self.plans else None

    @property
    def plan_approved(self) -> bool:
        """True only if the user approved the current plan version. A new version needs a new approval."""
        plan = self.current_plan
        return plan is not None and self.approved_plan_version == plan.version

    def add_plan(self, plan: WebSearchPlan) -> PlanRecord:
        record = PlanRecord(version=len(self.plans) + 1, plan=plan)
        self.plans.append(record)
        return record

    # -- sources
    def register_source(self, title: str, url: str, query: str, mock: bool = False) -> SourceRef:
        """Add a source that a search really returned. The same URL keeps its first id."""
        for src in self.sources.values():
            if src.url == url:
                return src
        source_id = f"S{len(self.sources) + 1}"
        ref = SourceRef(source_id=source_id, title=title or url, url=url, query=query, mock=mock)
        self.sources[source_id] = ref
        return ref

    # -- report
    @property
    def report(self) -> ReportData | None:
        return self.reports[-1] if self.reports else None

    def log_decision(self, action: str, reason: str) -> None:
        self.decisions.append(Decision(action=action, reason=reason))

    @property
    def finished(self) -> bool:
        return self.status in ("done", "cancelled", "failed")

    def progress_summary(self) -> str:
        """What was completed and what is missing, from the state (brief §3: an explained end)."""
        c = self.counters
        ok = sum(r.status == "ok" for r in self.query_results)
        plan = self.current_plan
        done = [
            f"plan: v{plan.version}" + (" (approved)" if self.plan_approved else " (not approved)") if plan else "plan: none",
            f"searches: {c.search_queries} run, {ok} with results, {len(self.sources)} sources",
            f"clarification rounds: {c.clarify_rounds}",
            f"manager turns: {c.manager_turns}, inner agent runs: {c.agent_runs}",
            "report: " + (f"v{len(self.reports)} written" if self.report else "not written"),
        ]
        missing = []
        if plan is None:
            missing.append("no research plan")
        elif not self.plan_approved:
            missing.append(f"plan v{plan.version} was never approved, so nothing could be searched for it")
        if plan is not None and self.plan_approved:
            covered = {r.query for r in self.query_results if r.status == "ok"}
            if not covered:
                missing.append("no successful search")
        failed = [r.query for r in self.query_results if r.status != "ok"]
        if failed:
            missing.append("searches without results: " + "; ".join(failed))
        if self.report is None:
            missing.append("the final report")
        if self.pending is not None:
            missing.append(f"an answer to {self.pending.question_id}")
        return ("Completed: " + " · ".join(done)
                + ("\nMissing: " + " · ".join(missing) if missing else ""))

    def snapshot(self) -> dict[str, Any]:
        """The whole research record as plain JSON data (brief §3 state + §4 sources), without the SDK history."""
        return {
            "research_id": self.research_id,
            "conversation_id": self.conversation_id,
            "status": self.status,
            "end_code": self.end_code,
            "end_note": self.end_note,
            "language": self.language,
            "created_at": self.created_at,
            "original_request": self.original_request,
            "updated_request": self.updated_request,
            "clarifications": [asdict(c) for c in self.clarifications],
            "plans": [{"version": p.version, "created_at": p.created_at,
                       "approved": p.version == self.approved_plan_version, **p.plan.model_dump()}
                      for p in self.plans],
            "approved_plan_version": self.approved_plan_version,
            "query_results": [r.model_dump() for r in self.query_results],
            "sources": [s.model_dump() for s in self.sources.values()],
            "pending": self.pending.model_dump() if self.pending else None,
            "reports": [r.model_dump() for r in self.reports],
            "decisions": [asdict(d) for d in self.decisions],
            "counters": asdict(self.counters),
            "final_message": self.final_message,
        }
