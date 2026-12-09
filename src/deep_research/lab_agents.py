"""The lab's specialist agents, reused with extended instructions and output types.

- Planner Agent  (lab planner_agent.py) -> output_type WebSearchPlan (extended)
- Writer Agent   (lab writer_agent.py)  -> output_type ReportDraft (lab ReportData fields + sections)
- Search Agent   (lab search_agent.py)  -> runs as an Anthropic web-search call, see web_search.py

Models run on Claude through LiteLLM. Opus 5.5 rejects a forced tool_choice, so no agent sets one.
"""

from __future__ import annotations

from agents import Agent, ModelSettings
from agents.extensions.models.litellm_model import LitellmModel

from .config import Settings, read_prompt
from .schemas import ReportDraft, WebSearchPlan


def litellm(model_name: str) -> LitellmModel:
    return LitellmModel(model=model_name)  # the API key comes from ANTHROPIC_API_KEY


def build_planner(settings: Settings) -> Agent:
    instructions = read_prompt("planner.md").replace(
        "{max_searches}", str(settings.limits.max_queries_per_batch)
    )
    return Agent(
        name="Planner Agent",
        instructions=instructions,
        model=litellm(settings.worker_model),
        model_settings=ModelSettings(max_tokens=8000),
        output_type=WebSearchPlan,
    )


def build_writer(settings: Settings) -> Agent:
    return Agent(
        name="Writer Agent",
        instructions=read_prompt("writer.md"),
        model=litellm(settings.worker_model),
        model_settings=ModelSettings(max_tokens=16000),
        output_type=ReportDraft,
    )
