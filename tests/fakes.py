"""Test doubles: a scripted model (plays the manager / planner / writer without any API call)."""

from __future__ import annotations

import itertools
import json
from typing import Any

from agents.items import ModelResponse
from agents.models.interface import Model
from agents.usage import Usage
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

from deep_research.config import Limits, Settings
from deep_research.logbook import Logbook
from deep_research.schemas import ReportDraft, WebSearchItem, WebSearchPlan
from deep_research.tools import ManagerContext, Services
from deep_research.web_search import MockSearchBackend

_ids = itertools.count(1)


def tool_call(name: str, **args: Any) -> list:
    n = next(_ids)
    return [ResponseFunctionToolCall(
        id=f"fc_{n}", call_id=f"call_{n}", name=name, arguments=json.dumps(args), type="function_call",
        status="completed",
    )]


def message(text: str) -> list:
    return [ResponseOutputMessage(
        id=f"msg_{next(_ids)}", content=[ResponseOutputText(text=text, type="output_text", annotations=[])],
        role="assistant", status="completed", type="message",
    )]


class ScriptedModel(Model):
    """Returns the scripted outputs in order. Each step is a list of output items (see tool_call / message)."""

    def __init__(self, steps: list[list]):
        self.steps = list(steps)
        self.inputs: list = []  # what the model was sent each turn

    async def get_response(self, system_instructions, input, model_settings, tools, output_schema, handoffs,
                           tracing, **kwargs) -> ModelResponse:
        self.inputs.append(input)
        if not self.steps:
            raise AssertionError("ScriptedModel ran out of steps")
        return ModelResponse(output=self.steps.pop(0), usage=Usage(), response_id=None)

    def stream_response(self, *args, **kwargs):  # pragma: no cover - not used
        raise NotImplementedError


TOPICS = ["teaching", "assessment"]


def sample_plan(n: int = 3) -> WebSearchPlan:
    return WebSearchPlan(
        research_question="AI agents in higher education: measurable outcomes",
        topics=list(TOPICS),
        searches=[WebSearchItem(reason=f"reason {i}", query=f"query {i}", topic=TOPICS[i % 2])
                  for i in range(1, n + 1)],
        assumptions=[],
        scope_note="Higher education only.",
    )


def sample_draft(cited: list[str]) -> ReportDraft:
    marks = " ".join(f"[{c}]" for c in cited)
    return ReportDraft(
        short_summary="Summary.", findings_md=f"Finding {marks}", conclusions_md="Conclusion.",
        limitations_md="Limited.", assumptions=["a1"], information_gaps=["g1"], cited_source_ids=cited,
        follow_up_questions=["f1"],
    )


def fake_settings(**limit_overrides: int) -> Settings:
    return Settings(manager_model="fake", worker_model="fake", search_model="fake", search_backend="mock",
                    limits=Limits(**limit_overrides))


def make_context(session, *, planner_steps=None, writer_steps=None, backend=None, **limit_overrides) -> ManagerContext:
    from agents import Agent
    from deep_research.schemas import ReportDraft as RD, WebSearchPlan as WSP

    settings = fake_settings(**limit_overrides)
    planner = Agent(name="Planner Agent", instructions="x", model=ScriptedModel(planner_steps or []), output_type=WSP)
    writer = Agent(name="Writer Agent", instructions="x", model=ScriptedModel(writer_steps or []), output_type=RD)
    services = Services(settings=settings, planner=planner, writer=writer,
                        search_backend=backend or MockSearchBackend(), logbook=Logbook(directory=None))
    return ManagerContext(session=session, services=services)


def approved(session, plan: WebSearchPlan | None = None):
    """Test shortcut: a session whose current plan the user already approved (see conversation.submit_answer)."""
    session.add_plan(plan or sample_plan())
    session.approved_plan_version = session.current_plan.version
    return session
