"""Per-research state the tools read and write.

Part 1 keeps what the tools need: plans, findings, the source registry, the pending question, the report,
the decision log and the counters. Part 2 adds the plan approval (per version) and the answer's action.
Part 3 adds the conversation store, locking and the status lifecycle.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from .schemas import PendingQuestion, QueryResult, ReportData, SourceRef, WebSearchPlan

Status = Literal["working", "waiting", "done", "cancelled", "failed"]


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
