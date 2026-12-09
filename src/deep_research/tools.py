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

Rules the code enforces whatever the manager decides (brief §2):
- search_web runs only on a plan version the user approved (conversation.submit_answer sets the approval),
  and only for topics of that plan. A new plan version needs a new approval; a new query inside an approved
  topic does not.
- ask_user checks that the checkpoint fits the stage: A before any plan, B on an unapproved plan,
  C after findings. A refused ask_user returns an error and does not pause.
- While a question is pending, search_web and write_report refuse to run.
- Same-turn guard (brief §3): when the manager's response holds ask_user together with other tool calls,
  the other calls are refused, so a search created with a question cannot bypass the wait.
- Limits (brief §3): searches, clarification rounds and inner agent runs; a refused call explains what to do.
- Sources and report (brief §4): sources come only from search results (web_search.py). build_report renders
  the source list from the registry, drops links and [S#] ids that the research did not receive, and adds
  assumptions, limitations and gaps from the state, so they are in the report whatever the writer wrote.
- Language: the planner and the writer are told the research language (detected from the request).
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from agents import Agent, FunctionToolResult, RunContextWrapper, Runner, function_tool
from agents.agent import ToolsToFinalOutputResult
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
from .state import LANGUAGE_NAMES, Clarification, ResearchSession
from .web_search import SearchBackend, run_query


PAUSE_TOOL = "ask_user"  # the tool that opens a question and pauses the research


@dataclass
class Services:
    settings: Settings
    planner: Agent
    writer: Agent
    search_backend: SearchBackend
    logbook: Logbook
    runs_dir: Path | None = None  # research records (records.py); None in tests


@dataclass
class ManagerContext:
    """The run context every tool receives (local to our code; the model never sees it directly)."""

    session: ResearchSession
    services: Services
    events: list[str] = field(default_factory=list)  # progress lines for the UI
    question_in_turn: bool = False  # set by ManagerHooks.on_llm_end: this response also calls ask_user
    stage: str = ""  # what runs now, for the UI: thinking / planning / searching / writing
    stage_count: int = 0  # e.g. the number of queries being searched


def _out(model: BaseModel) -> str:
    return model.model_dump_json()


def _error(ctx: ManagerContext, tool: str, error: str, detail: str) -> str:
    payload = ToolError(error=error, detail=detail)
    ctx.services.logbook.write(ctx.session, "tool_error", tool=tool, output=payload.model_dump())
    return _out(payload)


def _waiting_error(ctx: ManagerContext, tool: str) -> str | None:
    if ctx.question_in_turn and tool != PAUSE_TOOL:
        return _error(ctx, tool, "same_turn_as_question",
                      "This call came in the same response as ask_user. Nothing else runs until the user answers.")
    pending = ctx.session.pending
    if pending is None:
        return None
    return _error(ctx, tool, "waiting_for_user",
                  f"Question {pending.question_id} is waiting for the user's answer. Nothing runs until they answer.")


def _agent_run_error(ctx: ManagerContext, tool: str) -> str | None:
    limit = ctx.services.settings.limits.max_inner_agent_runs
    if ctx.session.counters.agent_runs < limit:
        return None
    return _error(ctx, tool, "agent_run_limit_reached",
                  f"All {limit} planner/writer runs are used. End with a short message saying what was done and "
                  "what is missing.")


def _norm(topic: str) -> str:
    return " ".join(topic.casefold().split())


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
    if (refused := _waiting_error(ctx, "plan_research") or _agent_run_error(ctx, "plan_research")) is not None:
        return refused
    session.updated_request = request.strip() or session.updated_request
    previous = session.current_plan
    parts = [f"Research request: {session.updated_request}"]
    if clarifications:
        parts.append("Clarifications from the user:\n" + "\n".join(f"- {c}" for c in clarifications))
    answered = [c for c in session.clarifications if c.answer and c.action in ("answer", "assume")]
    if answered:  # from the state, so the planner sees every answer even if the manager left one out
        parts.append("The user's answers so far:\n" + "\n".join(
            f"- {c.question_id} ({' / '.join(c.questions)}): {c.answer}" for c in answered))
    if constraints:
        parts.append("Constraints:\n" + "\n".join(f"- {c}" for c in constraints))
    if previous is not None:
        parts.append(f"Previous plan (v{previous.version}):\n{previous.plan.model_dump_json(indent=1)}")
    if change_request:
        parts.append(f"Requested change: {change_request}")
    parts.append(f"Write the plan in {LANGUAGE_NAMES[session.language]}. Search queries may be in English when "
                 "that finds better sources.")

    ctx.events.append("Planning the research...")
    ctx.stage = "planning"
    session.counters.agent_runs += 1
    try:
        result = await Runner.run(
            services.planner, "\n\n".join(parts), max_turns=services.settings.limits.inner_agent_max_turns
        )
    finally:
        ctx.stage = "thinking"
    plan: WebSearchPlan = result.final_output
    limit = services.settings.limits.max_queries_per_batch
    note = (f"Plan created. It must be approved by the user (ask_user, checkpoint B) before any search."
            if previous is None else
            f"Plan v{previous.version + 1} replaces v{previous.version}. A new version needs a new user approval "
            "(ask_user, checkpoint B) before any further search.")
    if len(plan.searches) > limit:
        plan.searches = plan.searches[:limit]
        note += f" Trimmed to {limit} queries."
    known = {_norm(t) for t in plan.topics}
    for item in plan.searches:  # keep every query inside a listed topic, so the user approves the real scope
        if _norm(item.topic) not in known:
            plan.topics.append(item.topic)
            known.add(_norm(item.topic))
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
    if (waiting := _waiting_error(ctx, "search_web")) is not None:
        return waiting
    plan = session.current_plan
    if plan is None:
        return _error(ctx, "search_web", "no_plan",
                      "There is no plan yet. Call plan_research, then get the plan approved (ask_user, checkpoint B).")
    if not session.plan_approved:
        return _error(ctx, "search_web", "plan_not_approved",
                      f"Plan v{plan.version} has not been approved by the user. Present it with ask_user "
                      "(checkpoint B) and wait. Only the user can approve a plan.")
    if not queries:
        return _error(ctx, "search_web", "invalid_input", "Give at least one query.")
    allowed = {_norm(t): t for t in plan.plan.topics}
    outside = sorted({q.topic for q in queries if _norm(q.topic) not in allowed})
    if outside:
        return _error(ctx, "search_web", "outside_approved_scope",
                      f"Topics not in the approved plan v{plan.version}: {outside}. Approved topics: "
                      f"{list(allowed.values())}. A new query inside an approved topic is fine. A new topic is a "
                      "scope change: call plan_research and get the new version approved.")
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
    ctx.stage, ctx.stage_count = "searching", len(queries)
    try:
        results = await asyncio.gather(*(run_query(session, services.search_backend, q, limits) for q in queries))
    finally:
        ctx.stage = "thinking"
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
MD_LINK = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
BARE_URL = re.compile(r"https?://[^\s)\]>]+")
HEADINGS = {
    "en": ("Summary", "Findings", "Conclusions", "Limitations", "Assumptions", "Information gaps", "Sources",
           "Follow-up questions"),
    "he": ("תקציר", "ממצאים", "מסקנות", "מגבלות", "הנחות", "פערי מידע", "מקורות", "שאלות להמשך"),
}
# Lines the code adds to the report from the state (brief §4: assumptions, limitations and gaps always shown).
RECORD_TEXT = {
    "en": {
        "query": "query",
        "mock": "The search ran in MOCK mode: the sources are labelled placeholders, not real web pages.",
        "no_result": "No usable result for the search: \"{q}\" ({status}).",
        "dropped_ids": "Source ids cited by the writer but not received in this research were removed: {ids}.",
        "dropped_urls": "{n} link(s) not returned by any search were removed from the text.",
        "assumed": "At {qid} (checkpoint {cp}) you chose to continue with explicit assumptions.",
        "plan": "Plan v{v} approved by you: {topics}.",
        "none": "None.",
    },
    "he": {
        "query": "שאילתה",
        "mock": "החיפוש רץ במצב MOCK: המקורות הם מצייני מקום מסומנים ולא דפי אינטרנט אמיתיים.",
        "no_result": "לא התקבלה תוצאה שמישה לחיפוש: \"{q}\" ({status}).",
        "dropped_ids": "מזהי מקור שהכותב ציטט אך לא התקבלו במחקר הוסרו: {ids}.",
        "dropped_urls": "{n} קישורים שלא הוחזרו מאף חיפוש הוסרו מהטקסט.",
        "assumed": "ב-{qid} (נקודה {cp}) בחרת להמשיך לפי הנחות מפורשות.",
        "plan": "תוכנית v{v} אושרה על ידך: {topics}.",
        "none": "אין.",
    },
}


def _writer_input(session: ResearchSession, question: str, guidance: str) -> str:
    lines = [f"Research question: {question}", f"Guidance from the user's answers: {guidance or '(none)'}",
             f"Write the whole report in {LANGUAGE_NAMES[session.language]}."]
    answered = [c for c in session.clarifications if c.answer]
    if answered:
        lines.append("User clarifications:\n" + "\n".join(f"- {c.question_id}: {c.answer}" for c in answered))
    lines.append("\nFindings (one block per search query):")
    for r in session.query_results:
        if r.status == "ok":
            mock = " [MOCK RESULT]" if r.mock else ""
            lines.append(f"\n## Query: {r.query}{mock}\n{r.summary}")
    gaps = [r for r in session.query_results if r.status != "ok"]
    if gaps:
        lines.append("\nSearches without results (mention in limitations):")
        lines += [f"- {r.query}: {r.status}{' - ' + r.error if r.error else ''}" for r in gaps]
    lines.append("\nAvailable sources (cite only these ids; do not write URLs, the source list is added by code):")
    lines += [f"- [{s.source_id}] {s.title}{' (MOCK)' if s.mock else ''}" for s in session.sources.values()]
    return "\n".join(lines)


class _Sanitizer:
    """Removes from the writer's text every link and [S#] id that this research did not receive (brief §4)."""

    def __init__(self, session: ResearchSession):
        self.sources = session.sources
        self.urls = {s.url for s in session.sources.values()}
        self.dropped_ids: list[str] = []
        self.dropped_urls: list[str] = []

    def __call__(self, text: str) -> str:
        kept: list[str] = []  # valid links, set aside so the bare-URL pass does not touch them

        def link(m: re.Match) -> str:
            if m.group(2) in self.urls:
                kept.append(m.group(0))
                return f"\x00{len(kept) - 1}\x00"
            self.dropped_urls.append(m.group(2))
            return m.group(1)

        def bare(m: re.Match) -> str:
            if m.group(0) in self.urls or m.group(0).rstrip(".,;") in self.urls:
                return m.group(0)
            self.dropped_urls.append(m.group(0))
            return ""

        def marker(m: re.Match) -> str:
            if m.group(1) in self.sources:
                return m.group(0)
            self.dropped_ids.append(m.group(1))
            return ""

        text = BARE_URL.sub(bare, MD_LINK.sub(link, text))
        text = re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], text)
        return SOURCE_MARKER.sub(marker, text)

    def items(self, values: list[str]) -> list[str]:
        return [v for v in (self(x).strip() for x in values) if v]


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for item in items:
        key = " ".join(item.casefold().split())
        if key and key not in seen:
            seen.add(key)
            out.append(item)
    return out


def build_report(session: ResearchSession, question: str, draft: ReportDraft) -> ReportData:
    """Turn the writer's draft into ReportData. Code, not the writer, decides what is a source:
    the source list is rendered from the registry, foreign links and ids are removed, and the state's
    assumptions, limitations and gaps are added."""
    t = RECORD_TEXT[session.language]
    h = HEADINGS[session.language]
    clean = _Sanitizer(session)
    summary = clean(draft.short_summary)
    findings, conclusions, limitations = clean(draft.findings_md), clean(draft.conclusions_md), clean(draft.limitations_md)
    follow_ups = clean.items(draft.follow_up_questions)

    used = list(dict.fromkeys(
        draft.cited_source_ids + SOURCE_MARKER.findall(summary + findings + conclusions + limitations)
    ))
    known = sorted((s for s in used if s in session.sources), key=lambda s: int(s[1:]))
    unknown = sorted(set(clean.dropped_ids) | {s for s in used if s not in session.sources})

    # assumptions: the approved plan's, the "continue with assumptions" choices, then the writer's
    plan = next((p for p in session.plans if p.version == session.approved_plan_version), None)
    assumptions = ([t["plan"].format(v=plan.version, topics=", ".join(plan.plan.topics))] if plan else [])
    assumptions += list(plan.plan.assumptions) if plan else []
    assumptions += [t["assumed"].format(qid=c.question_id, cp=c.checkpoint)
                    for c in session.clarifications if c.action == "assume"]
    assumptions = _dedupe(assumptions + clean.items(draft.assumptions))

    gaps = _dedupe(clean.items(draft.information_gaps) + [
        t["no_result"].format(q=r.query, status=r.status) for r in session.query_results if r.status != "ok"
    ])
    record = []
    if any(s.mock for s in session.sources.values()):
        record.append(t["mock"])
    if unknown:
        record.append(t["dropped_ids"].format(ids=", ".join(unknown)))
    if clean.dropped_urls:
        record.append(t["dropped_urls"].format(n=len(clean.dropped_urls)))
    limitations_md = "\n\n".join(part for part in (limitations, "\n".join(f"- {r}" for r in record)) if part)

    def bullets(items: list[str]) -> str:
        return "\n".join(f"- {i}" for i in items) if items else f"- {t['none']}"

    src_lines = []
    for sid in known:
        s = session.sources[sid]
        mock = " — MOCK" if s.mock else ""
        src_lines.append(f"- **[{sid}]** [{s.title}]({s.url}){mock} — {t['query']}: \"{s.query}\"")
    md = "\n\n".join([
        f"# {question}",
        f"## {h[0]}\n{summary}",
        f"## {h[1]}\n{findings}",
        f"## {h[2]}\n{conclusions}",
        f"## {h[3]}\n{limitations_md or '- ' + t['none']}",
        f"## {h[4]}\n{bullets(assumptions)}",
        f"## {h[5]}\n{bullets(gaps)}",
        f"## {h[6]}\n" + ("\n".join(src_lines) or f"- {t['none']}"),
        f"## {h[7]}\n{bullets(follow_ups)}",
    ])
    return ReportData(
        short_summary=summary, markdown_report=md, follow_up_questions=follow_ups,
        findings_md=findings, conclusions_md=conclusions, limitations_md=limitations_md,
        assumptions=assumptions, information_gaps=gaps, cited_source_ids=known,
        unknown_source_ids=unknown, removed_urls=clean.dropped_urls, language=session.language,
    )


async def write_report_impl(ctx: ManagerContext, rationale: str, research_question: str, guidance: str) -> str:
    session, services = ctx.session, ctx.services
    if (refused := _waiting_error(ctx, "write_report") or _agent_run_error(ctx, "write_report")) is not None:
        return refused
    if not any(r.status == "ok" for r in session.query_results):
        return _error(ctx, "write_report", "no_findings",
                      "No successful search results yet. Search first, or explain to the user why nothing was found.")
    ctx.events.append("Writing the report...")
    ctx.stage = "writing"
    session.counters.agent_runs += 1
    try:
        result = await Runner.run(
            services.writer, _writer_input(session, research_question, guidance),
            max_turns=services.settings.limits.inner_agent_max_turns,
        )
    finally:
        ctx.stage = "thinking"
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


def _checkpoint_error(session: ResearchSession, checkpoint: str) -> str | None:
    """Each checkpoint has its place in the research; the code refuses a question asked at the wrong stage."""
    plan = session.current_plan
    if checkpoint == "A" and plan is not None:
        return ("Checkpoint A is for missing details before the first plan. A plan exists: use B to get it "
                "approved, or C for a direction question after findings.")
    if checkpoint == "B":
        if plan is None:
            return "Checkpoint B presents a plan for approval, and there is no plan yet. Call plan_research first."
        if session.plan_approved:
            return f"Plan v{plan.version} is already approved by the user. Do not ask again: search."
    if checkpoint == "C" and not session.query_results:
        return "Checkpoint C comes after initial findings, and nothing was searched yet."
    return None


async def ask_user_impl(ctx: ManagerContext, rationale: str, request: ClarificationRequest) -> str:
    session = ctx.session
    plan = session.current_plan
    if (waiting := _waiting_error(ctx, "ask_user")) is not None:
        return waiting
    stage_error = _checkpoint_error(session, request.checkpoint)
    if stage_error is not None:
        return _error(ctx, "ask_user", "wrong_checkpoint", stage_error)
    limit = ctx.services.settings.limits.max_clarify_rounds
    if session.counters.clarify_rounds >= limit:
        nxt = ("Continue with explicit assumptions and state them in the report." if session.plan_approved else
               "The plan approval is mandatory and is not skipped because of the limit: nothing can be searched. "
               "End with a short message saying what was done and what is missing.")
        return _error(ctx, "ask_user", "clarify_limit_reached", f"All {limit} clarification rounds are used. {nxt}")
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
        queries: The queries to run now (1 to 6), each with the reason it is needed and the approved plan
            topic it belongs to. Runs only on a plan version the user approved.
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
    Must be the only tool call in its turn. Checkpoint A: before the first plan. B: present the current plan
    for approval (the plan itself is shown to the user from the state). C: after findings, only on a real
    choice of direction. Never use it to ask which of two conflicting facts is true.

    Args:
        rationale: One short operational reason for asking now.
        request: The checkpoint (A, B or C), a short context, and the questions with optional answer options.
    """
    return await ask_user_impl(ctx.context, rationale, request)


MANAGER_TOOLS = [plan_research, search_web, write_report, ask_user]


def pause_on_pending_question(
    ctx: RunContextWrapper[ManagerContext], results: list[FunctionToolResult]
) -> ToolsToFinalOutputResult:
    """The manager's tool_use_behavior (brief §3): end the run when ask_user opened a question.

    Like StopAtTools(["ask_user"]), the question becomes the run's final output and control returns to the
    UI. The difference: a refused ask_user (wrong checkpoint, see above) does not pause, the manager gets
    the error and decides again.
    """
    for result in results:
        if result.tool.name == PAUSE_TOOL and ctx.context.session.pending is not None:
            return ToolsToFinalOutputResult(is_final_output=True, final_output=result.output)
    return ToolsToFinalOutputResult(is_final_output=False)


def tool_output_json(raw: str) -> dict:
    """Helper for logs/tests: a tool's JSON string as a dict."""
    return json.loads(raw)
