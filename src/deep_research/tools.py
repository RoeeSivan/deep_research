"""The manager's tool catalog (brief §1).

Each tool is a `function_tool` that runs one specialist for one defined task and returns a contract from
schemas.py as JSON. The manager decides which tool to call and with what input; the code here only runs
the specialist, validates input, stores results in the session and logs the call.

| tool          | runs                  | input                                        | output             |
|---------------|-----------------------|----------------------------------------------|--------------------|
| plan_research | Planner Agent         | updated request, clarifications, constraints | PlanResult         |
| search_web    | Search Agent per query| a batch of queries the manager chose         | SearchBatchResult  |
| write_report  | Writer Agent          | updated question + guidance (findings from state) | WriteResult   |
| ask_user      | (no agent: pauses)    | ClarificationRequest (1-3 questions)         | PendingQuestion    |
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field

from agents import Agent, RunContextWrapper, Runner, function_tool
from pydantic import BaseModel

from .config import Settings
from .logbook import Logbook
from .schemas import (
    ClarificationRequest,
    PendingQuestion,
    PlanResult,
    ReportData,
    ReportDraft,
    SearchBatchResult,
    SearchRequest,
    ToolError,
    WebSearchPlan,
    WriteResult,
)
from .state import Clarification, ResearchSession
from .web_search import SearchBackend, run_query


@dataclass
class Services:
    settings: Settings
    planner: Agent
    writer: Agent
    search_backend: SearchBackend
    logbook: Logbook


@dataclass
class ManagerContext:
    """The run context every tool receives (local to our code; the model never sees it directly)."""

    session: ResearchSession
    services: Services
    events: list[str] = field(default_factory=list)  # progress lines for the UI


def _out(model: BaseModel) -> str:
    return model.model_dump_json()


def _error(ctx: ManagerContext, tool: str, error: str, detail: str) -> str:
    payload = ToolError(error=error, detail=detail)
    ctx.services.logbook.write(ctx.session, "tool_error", tool=tool, output=payload.model_dump())
    return _out(payload)


def _log_call(ctx: ManagerContext, tool: str, rationale: str, args: dict, output: str) -> None:
    ctx.session.log_decision(tool, rationale)
    ctx.services.logbook.write(
        ctx.session, "tool_call", tool=tool, rationale=rationale, input=args, output=output
    )


# ------------------------------------------------------------------ plan_research


async def plan_research_impl(
    ctx: ManagerContext, rationale: str, request: str, clarifications: list[str], constraints: list[str],
    change_request: str,
) -> str:
    session, services = ctx.session, ctx.services
    session.updated_request = request.strip() or session.updated_request
    previous = session.current_plan
    parts = [f"Research request: {session.updated_request}"]
    if clarifications:
        parts.append("Clarifications from the user:\n" + "\n".join(f"- {c}" for c in clarifications))
    if constraints:
        parts.append("Constraints:\n" + "\n".join(f"- {c}" for c in constraints))
    if previous is not None:
        parts.append(f"Previous plan (v{previous.version}):\n{previous.plan.model_dump_json(indent=1)}")
    if change_request:
        parts.append(f"Requested change: {change_request}")

    ctx.events.append("Planning the research...")
    session.counters.agent_runs += 1
    result = await Runner.run(
        services.planner, "\n\n".join(parts), max_turns=services.settings.limits.inner_agent_max_turns
    )
    plan: WebSearchPlan = result.final_output
    limit = services.settings.limits.max_queries_per_batch
    note = "Plan created. It must be approved by the user before any search."
    if len(plan.searches) > limit:
        plan.searches = plan.searches[:limit]
        note += f" Trimmed to {limit} queries."
    record = session.add_plan(plan)
    out = _out(PlanResult(plan_version=record.version, plan=plan, approved=False, note=note))
    _log_call(ctx, "plan_research", rationale,
              {"request": request, "clarifications": clarifications, "constraints": constraints,
               "change_request": change_request}, out)
    ctx.events.append(f"Plan v{record.version}: {len(plan.searches)} queries, topics: {', '.join(plan.topics)}")
    return out


# ------------------------------------------------------------------ search_web


async def search_web_impl(ctx: ManagerContext, rationale: str, queries: list[SearchRequest]) -> str:
    session, services = ctx.session, ctx.services
    limits = services.settings.limits
    if not queries:
        return _error(ctx, "search_web", "invalid_input", "Give at least one query.")
    if len(queries) > limits.max_queries_per_batch:
        return _error(ctx, "search_web", "batch_too_large",
                      f"At most {limits.max_queries_per_batch} queries per batch; got {len(queries)}.")
    remaining = limits.max_search_queries - session.counters.search_queries
    if remaining <= 0:
        return _error(ctx, "search_web", "search_limit_reached",
                      f"All {limits.max_search_queries} searches are used. Write the report from existing findings "
                      "and state what is missing.")
    note = ""
    if len(queries) > remaining:
        note = f" Only {remaining} searches left; ran the first {remaining}."
        queries = queries[:remaining]

    session.counters.search_queries += len(queries)
    ctx.events.append(f"Searching {len(queries)} queries...")
    results = await asyncio.gather(*(run_query(session, services.search_backend, q, limits) for q in queries))
    before = {s for r in session.query_results for s in r.source_ids}
    session.query_results.extend(results)
    new_ids = [s for r in results for s in r.source_ids if s not in before]
    batch = SearchBatchResult(
        results=list(results),
        new_sources=[session.sources[s] for s in dict.fromkeys(new_ids)],
        searches_used=session.counters.search_queries,
        searches_remaining=limits.max_search_queries - session.counters.search_queries,
    )
    out = _out(batch)
    _log_call(ctx, "search_web", rationale + note, {"queries": [q.model_dump() for q in queries]}, out)
    ok = sum(r.status == "ok" for r in results)
    ctx.events.append(f"Search done: {ok}/{len(results)} ok, {len(batch.new_sources)} new sources")
    return out


# ------------------------------------------------------------------ write_report

SOURCE_MARKER = re.compile(r"\[(S\d+)\]")
HEBREW = re.compile(r"[֐-׿]")
HEADINGS = {
    "en": ("Summary", "Findings", "Conclusions", "Limitations", "Assumptions", "Information gaps", "Sources",
           "Follow-up questions"),
    "he": ("תקציר", "ממצאים", "מסקנות", "מגבלות", "הנחות", "פערי מידע", "מקורות", "שאלות להמשך"),
}


def _writer_input(session: ResearchSession, question: str, guidance: str) -> str:
    lines = [f"Research question: {question}", f"Guidance from the user's answers: {guidance or '(none)'}"]
    answered = [c for c in session.clarifications if c.answer]
    if answered:
        lines.append("User clarifications:\n" + "\n".join(f"- {c.answer}" for c in answered))
    lines.append("\nFindings (one block per search query):")
    for r in session.query_results:
        if r.status == "ok":
            mock = " [MOCK RESULT]" if r.mock else ""
            lines.append(f"\n## Query: {r.query}{mock}\n{r.summary}")
    gaps = [r for r in session.query_results if r.status != "ok"]
    if gaps:
        lines.append("\nSearches without results (mention in limitations):")
        lines += [f"- {r.query}: {r.status}{' - ' + r.error if r.error else ''}" for r in gaps]
    lines.append("\nAvailable sources (cite only these ids):")
    lines += [f"- [{s.source_id}] {s.title}{' (MOCK)' if s.mock else ''}" for s in session.sources.values()]
    return "\n".join(lines)


def build_report(session: ResearchSession, question: str, draft: ReportDraft) -> ReportData:
    """Turn the writer's draft into ReportData. The source list is rendered from the registry only."""
    used = list(dict.fromkeys(
        draft.cited_source_ids + SOURCE_MARKER.findall(draft.findings_md + draft.conclusions_md)
    ))
    known = [s for s in used if s in session.sources]
    unknown = [s for s in used if s not in session.sources]
    h = HEADINGS["he" if HEBREW.search(question) else "en"]

    def bullets(items: list[str]) -> str:
        return "\n".join(f"- {i}" for i in items) if items else "-"

    src_lines = []
    for sid in sorted(known, key=lambda s: int(s[1:])):
        s = session.sources[sid]
        src_lines.append(f"- **[{sid}]** [{s.title}]({s.url}){' — MOCK' if s.mock else ''} — query: \"{s.query}\"")
    if unknown:
        src_lines.append(f"- Unverified ids cited by the writer (not from this research): {', '.join(unknown)}")
    md = "\n\n".join([
        f"# {question}",
        f"## {h[0]}\n{draft.short_summary}",
        f"## {h[1]}\n{draft.findings_md}",
        f"## {h[2]}\n{draft.conclusions_md}",
        f"## {h[3]}\n{draft.limitations_md}",
        f"## {h[4]}\n{bullets(draft.assumptions)}",
        f"## {h[5]}\n{bullets(draft.information_gaps)}",
        f"## {h[6]}\n" + ("\n".join(src_lines) or "-"),
        f"## {h[7]}\n{bullets(draft.follow_up_questions)}",
    ])
    return ReportData(
        short_summary=draft.short_summary, markdown_report=md, follow_up_questions=draft.follow_up_questions,
        findings_md=draft.findings_md, conclusions_md=draft.conclusions_md, limitations_md=draft.limitations_md,
        assumptions=draft.assumptions, information_gaps=draft.information_gaps, cited_source_ids=known,
        unknown_source_ids=unknown,
    )


async def write_report_impl(ctx: ManagerContext, rationale: str, research_question: str, guidance: str) -> str:
    session, services = ctx.session, ctx.services
    if not any(r.status == "ok" for r in session.query_results):
        return _error(ctx, "write_report", "no_findings",
                      "No successful search results yet. Search first, or explain to the user why nothing was found.")
    ctx.events.append("Writing the report...")
    session.counters.agent_runs += 1
    result = await Runner.run(
        services.writer, _writer_input(session, research_question, guidance),
        max_turns=services.settings.limits.inner_agent_max_turns,
    )
    report = build_report(session, research_question, result.final_output)
    session.reports.append(report)
    out = _out(WriteResult(
        report_version=len(session.reports), short_summary=report.short_summary,
        cited_sources=len(report.cited_source_ids), unknown_source_ids=report.unknown_source_ids,
        note="Report stored and shown to the user. Reply with a short closing message.",
    ))
    _log_call(ctx, "write_report", rationale, {"research_question": research_question, "guidance": guidance}, out)
    ctx.events.append(f"Report v{len(session.reports)} written ({len(report.cited_source_ids)} sources cited)")
    return out


# ------------------------------------------------------------------ ask_user


async def ask_user_impl(ctx: ManagerContext, rationale: str, request: ClarificationRequest) -> str:
    session = ctx.session
    plan = session.current_plan
    question_id = f"Q{len(session.clarifications) + 1}"
    pending = PendingQuestion(
        question_id=question_id, research_id=session.research_id, checkpoint=request.checkpoint,
        context=request.context, questions=request.questions,
        plan_version=plan.version if (plan and request.checkpoint == "B") else None,
    )
    session.pending = pending
    session.status = "waiting"
    session.counters.clarify_rounds += 1
    session.clarifications.append(Clarification(
        question_id=question_id, checkpoint=request.checkpoint, questions=[q.text for q in request.questions]
    ))
    out = _out(pending)
    _log_call(ctx, "ask_user", rationale, request.model_dump(), out)
    ctx.events.append(f"Waiting for the user (checkpoint {request.checkpoint}, {question_id})")
    return out


# ------------------------------------------------------------------ function_tool wrappers (what the model sees)


@function_tool
async def plan_research(
    ctx: RunContextWrapper[ManagerContext], rationale: str, request: str, clarifications: list[str],
    constraints: list[str], change_request: str,
) -> str:
    """Create or update the research plan with the Planner Agent.

    Args:
        rationale: One short operational reason for planning now.
        request: The research request as currently understood, with the user's clarifications folded in.
        clarifications: Each clarification the user gave, as short statements. Empty list if none.
        constraints: Hard constraints (region, time range, audience, sources to avoid). Empty list if none.
        change_request: For an update, the change the user asked for; empty string for a first plan.
    """
    return await plan_research_impl(ctx.context, rationale, request, clarifications, constraints, change_request)


@function_tool
async def search_web(ctx: RunContextWrapper[ManagerContext], rationale: str, queries: list[SearchRequest]) -> str:
    """Run a batch of web searches in parallel. Returns per query: status (ok/empty/failed), a summary with
    [S#] source markers, and the new sources (id, title, real URL, query).

    Args:
        rationale: One short operational reason for this batch.
        queries: The queries to run now (1 to 6), each with the reason it is needed.
    """
    return await search_web_impl(ctx.context, rationale, queries)


@function_tool
async def write_report(
    ctx: RunContextWrapper[ManagerContext], rationale: str, research_question: str, guidance: str
) -> str:
    """Write (or rewrite) the report with the Writer Agent from all stored findings and sources.
    The findings and sources are taken from the research state, so only real sources can be cited.

    Args:
        rationale: One short operational reason for writing now.
        research_question: The updated research question the report must answer.
        guidance: What the user's answers mean for the report: audience, focus, goal, explicit assumptions.
    """
    return await write_report_impl(ctx.context, rationale, research_question, guidance)


@function_tool
async def ask_user(ctx: RunContextWrapper[ManagerContext], rationale: str, request: ClarificationRequest) -> str:
    """Ask the real user 1-3 focused questions and pause the research until they answer.
    Must be the only tool call in its turn.

    Args:
        rationale: One short operational reason for asking now.
        request: The checkpoint (A, B or C), a short context, and the questions with optional answer options.
    """
    return await ask_user_impl(ctx.context, rationale, request)


MANAGER_TOOLS = [plan_research, search_web, write_report, ask_user]
STOP_TOOLS = ["ask_user"]


def tool_output_json(raw: str) -> dict:
    """Helper for logs/tests: a tool's JSON string as a dict."""
    return json.loads(raw)
