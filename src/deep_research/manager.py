"""The Research Manager agent and one run segment (start or resume until the next pause or the end)."""

from __future__ import annotations

from typing import Any

from agents import Agent, MaxTurnsExceeded, ModelSettings, RunContextWrapper, RunHooks, Runner, set_tracing_disabled
from agents.items import ModelResponse
from agents.result import RunResult

from .config import RUNS_DIR, Settings, load_settings, read_prompt
from .lab_agents import build_planner, build_writer, litellm
from .logbook import Logbook
from .state import LANGUAGE_NAMES, ResearchSession
from .tools import MANAGER_TOOLS, PAUSE_TOOL, ManagerContext, Services, pause_on_pending_question
from .web_search import SearchBackend, make_backend

# Traces would be exported to OpenAI, which needs an OpenAI key; our JSONL logbook replaces them.
set_tracing_disabled(True)

MANAGER_NAME = "Research Manager"


def manager_instructions(ctx: RunContextWrapper[ManagerContext], agent: Agent) -> str:
    """The manager prompt plus the research language, which the code knows (detected from the request)."""
    name = LANGUAGE_NAMES[ctx.context.session.language]
    return (read_prompt("manager.md") + f"\n\n## Research language\n{name}. Write every question, option, context "
            f"and your closing message in {name}. The user's answers may come in any language.")


def build_manager(settings: Settings, model: Any = None) -> Agent[ManagerContext]:
    """`model` can be a scripted fake model in tests; by default Claude through LiteLLM."""
    return Agent[ManagerContext](
        name=MANAGER_NAME,
        instructions=manager_instructions,
        model=model or litellm(settings.manager_model),
        tools=MANAGER_TOOLS,
        # An open ask_user question ends the run: control returns to the UI / CLI until the user answers.
        tool_use_behavior=pause_on_pending_question,
        model_settings=ModelSettings(parallel_tool_calls=False, max_tokens=8000),
    )


def build_services(
    settings: Settings | None = None, search_backend: SearchBackend | None = None, logbook: Logbook | None = None,
    planner: Agent | None = None, writer: Agent | None = None,
) -> Services:
    settings = settings or load_settings()
    return Services(
        settings=settings,
        planner=planner or build_planner(settings),
        writer=writer or build_writer(settings),
        search_backend=search_backend or make_backend(settings.search_backend, settings.search_model),
        logbook=logbook or Logbook(),
        runs_dir=RUNS_DIR,
    )


class ResearchStopped(Exception):
    """Raised from the hooks to end a run between two steps: the user cancelled, or the turn limit is used."""

    def __init__(self, status: str, code: str, reason: str):
        super().__init__(reason)
        self.status = status
        self.code = code
        self.reason = reason


class ManagerHooks(RunHooks[ManagerContext]):
    """Runs around every manager step: counts turns, enforces the total turn limit and a cancel request,
    logs the chosen tools, and arms the same-turn guard before the tools of a response execute."""

    async def on_llm_start(self, context: RunContextWrapper[ManagerContext], agent, system_prompt, input_items):
        if agent.name != MANAGER_NAME:
            return
        session = context.context.session
        limit = context.context.services.settings.limits.max_manager_turns_total
        if session.cancel_requested:
            raise ResearchStopped("cancelled", "cancelled", "Cancelled by the user while the research was working.")
        if session.counters.manager_turns >= limit:
            raise ResearchStopped("failed", "turn_limit", f"The manager turn limit ({limit} for the whole research) was reached.")
        session.counters.manager_turns += 1

    async def on_llm_end(self, context: RunContextWrapper[ManagerContext], agent, response: ModelResponse):
        if agent.name != MANAGER_NAME:
            return
        calls = [getattr(item, "name", None) for item in response.output if getattr(item, "type", "") == "function_call"]
        ctx = context.context
        # on_llm_end runs before the response's tools execute: if ask_user is among several calls, the
        # others are refused (tools._waiting_error), whatever order the SDK runs them in.
        ctx.question_in_turn = PAUSE_TOOL in calls and len(calls) > 1
        ctx.services.logbook.write(ctx.session, "manager_turn", chose=calls or ["(final message)"],
                                   same_turn_guard=ctx.question_in_turn)

    async def on_tool_start(self, context: RunContextWrapper[ManagerContext], agent, tool):
        if context.context.session.cancel_requested:
            raise ResearchStopped("cancelled", "cancelled", "Cancelled by the user while the research was working.")


def _stop_inside(exc: BaseException) -> ResearchStopped | None:
    """A stop raised from on_tool_start reaches us wrapped by the SDK ("Error running tool ..."): find it in
    the exception chain, so a cancel ends as cancelled and not as a technical failure."""
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        if isinstance(exc, ResearchStopped):
            return exc
        seen.add(id(exc))
        exc = exc.__cause__ or exc.__context__
    return None


def _end(ctx: ManagerContext, status: str, code: str, reason: str) -> None:
    session = ctx.session
    session.status = status
    session.end_code = code
    session.pending = None if status != "waiting" else session.pending
    session.end_note = f"{reason}\n{session.progress_summary()}"
    ctx.services.logbook.write(session, "research_end", output=session.end_note)
    ctx.events.append(f"Research {status}: {reason}")


async def run_segment(
    manager: Agent[ManagerContext], ctx: ManagerContext, new_input: str
) -> RunResult | None:
    """Run the manager from its saved history plus one new user message, until it pauses or finishes.

    The history is the same manager conversation every time (brief §3: continue the same manager, do not
    restart the sequence). The counters live in the session and only grow. A limit, a cancel or an error
    ends the research with an explanation of what was done and what is missing; None is returned then.
    The lock and the status checks around this are in service.py.
    """
    session = ctx.session
    if session.finished:
        raise ValueError(f"Research {session.research_id} is {session.status}; it cannot run again.")
    items = list(session.history) + [{"role": "user", "content": new_input}]
    session.status = "working"
    ctx.question_in_turn = False
    ctx.services.logbook.write(session, "segment_start", input=new_input)
    try:
        result = await Runner.run(
            manager, items, context=ctx, hooks=ManagerHooks(),
            max_turns=ctx.services.settings.limits.manager_max_turns_per_segment,
        )
    except ResearchStopped as stop:
        _end(ctx, stop.status, stop.code, stop.reason)
        return None
    except MaxTurnsExceeded:
        limit = ctx.services.settings.limits.manager_max_turns_per_segment
        _end(ctx, "failed", "segment_limit", f"The manager used {limit} turns without reaching a pause or an end.")
        return None
    except Exception as exc:
        stop = _stop_inside(exc)
        if stop is None and session.cancel_requested:  # the cancel surfaced as another error type
            stop = ResearchStopped("cancelled", "cancelled", "Cancelled by the user while the research was working.")
        if stop is not None:
            _end(ctx, stop.status, stop.code, stop.reason)
        else:  # model/API failure: end explained instead of crashing the UI
            _end(ctx, "failed", "error", f"The run failed: {type(exc).__name__}: {str(exc)[:300]}")
        return None
    finally:
        ctx.question_in_turn = False

    session.history = result.to_input_list()
    ctx.services.logbook.write(session, "segment_end", output=str(result.final_output))
    if session.status == "waiting":  # ask_user opened a question
        return result
    session.final_message = str(result.final_output or "")
    if session.report:
        _end(ctx, "done", "report_ready", "The report is ready.")
    else:
        _end(ctx, "failed", "no_report", "The manager ended without a report. Its last message: " + session.final_message[:500])
    return result
