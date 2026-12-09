"""The Research Manager agent and one run segment (start or resume until the next pause or the end)."""

from __future__ import annotations

from typing import Any

from agents import Agent, ModelSettings, RunContextWrapper, RunHooks, Runner, set_tracing_disabled
from agents.agent import StopAtTools
from agents.items import ModelResponse
from agents.result import RunResult

from .config import Settings, load_settings, read_prompt
from .lab_agents import build_planner, build_writer, litellm
from .logbook import Logbook
from .state import ResearchSession
from .tools import MANAGER_TOOLS, STOP_TOOLS, ManagerContext, Services
from .web_search import SearchBackend, make_backend

# Traces would be exported to OpenAI, which needs an OpenAI key; our JSONL logbook replaces them.
set_tracing_disabled(True)

MANAGER_NAME = "Research Manager"


def build_manager(settings: Settings, model: Any = None) -> Agent[ManagerContext]:
    """`model` can be a scripted fake model in tests; by default Claude through LiteLLM."""
    return Agent[ManagerContext](
        name=MANAGER_NAME,
        instructions=read_prompt("manager.md"),
        model=model or litellm(settings.manager_model),
        tools=MANAGER_TOOLS,
        # ask_user ends the run: control returns to the caller (UI / CLI) until the user answers.
        tool_use_behavior=StopAtTools(stop_at_tool_names=STOP_TOOLS),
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
    )


class ManagerHooks(RunHooks[ManagerContext]):
    """Counts manager turns and logs which tool the manager chose in each turn."""

    async def on_llm_start(self, context: RunContextWrapper[ManagerContext], agent, system_prompt, input_items):
        if agent.name == MANAGER_NAME:
            context.context.session.counters.manager_turns += 1

    async def on_llm_end(self, context: RunContextWrapper[ManagerContext], agent, response: ModelResponse):
        if agent.name != MANAGER_NAME:
            return
        calls = [getattr(item, "name", None) for item in response.output if getattr(item, "type", "") == "function_call"]
        ctx = context.context
        ctx.services.logbook.write(ctx.session, "manager_turn", chose=calls or ["(final message)"])


async def run_segment(
    manager: Agent[ManagerContext], ctx: ManagerContext, new_input: str
) -> RunResult:
    """Run the manager from its saved history plus one new user message, until it pauses or finishes.

    The history is the same manager conversation every time (brief §3: continue the same manager, do not
    restart the sequence). Part 3 adds locking, status transitions and the total-turn limit around this.
    """
    session = ctx.session
    items = list(session.history) + [{"role": "user", "content": new_input}]
    session.status = "working"
    ctx.services.logbook.write(session, "segment_start", input=new_input)
    result = await Runner.run(
        manager, items, context=ctx, hooks=ManagerHooks(),
        max_turns=ctx.services.settings.limits.manager_max_turns_per_segment,
    )
    session.history = result.to_input_list()
    if session.status != "waiting":  # ask_user sets waiting; otherwise the manager finished
        session.status = "done" if session.report else "failed"
    ctx.services.logbook.write(session, "segment_end", output=str(result.final_output))
    return result
