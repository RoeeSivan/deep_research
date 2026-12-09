"""Settings: models and run limits, read from the environment (.env) with safe defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = PROJECT_ROOT / "prompts"
LOGS_DIR = PROJECT_ROOT / "logs"
RUNS_DIR = PROJECT_ROOT / "runs"  # one folder per research: state.json, report.md, log.jsonl

load_dotenv(PROJECT_ROOT / ".env", override=True)


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw not in (None, "") else default


@dataclass(frozen=True)
class Limits:
    """Run limits (brief §3). Counters accumulate over the whole research, across pauses."""

    max_search_queries: int = 15  # web searches per research
    max_queries_per_batch: int = 6  # queries in one search_web call
    max_clarify_rounds: int = 4  # ask_user rounds, plan approval included
    max_retries_per_query: int = 2  # extra attempts after a failed search
    manager_max_turns_per_segment: int = 15  # manager turns between two pauses
    max_manager_turns_total: int = 40  # manager turns for the whole research
    inner_agent_max_turns: int = 3  # planner / writer turns per tool call
    max_inner_agent_runs: int = 10  # planner + writer runs for the whole research


@dataclass(frozen=True)
class Settings:
    manager_model: str  # LiteLLM name, e.g. "anthropic/claude-opus-5-5"
    worker_model: str  # LiteLLM name for planner and writer
    search_model: str  # bare Anthropic id for the web-search call
    search_backend: str  # "anthropic" (real) or "mock"; app.py and run_cli.py choose explicitly (--mock)
    limits: Limits


def load_settings() -> Settings:
    limits = Limits(
        max_search_queries=_int("MAX_SEARCH_QUERIES", Limits.max_search_queries),
        max_queries_per_batch=_int("MAX_QUERIES_PER_BATCH", Limits.max_queries_per_batch),
        max_clarify_rounds=_int("MAX_CLARIFY_ROUNDS", Limits.max_clarify_rounds),
        max_retries_per_query=_int("MAX_RETRIES_PER_QUERY", Limits.max_retries_per_query),
        manager_max_turns_per_segment=_int(
            "MANAGER_MAX_TURNS_PER_SEGMENT", Limits.manager_max_turns_per_segment
        ),
        max_manager_turns_total=_int("MAX_MANAGER_TURNS_TOTAL", Limits.max_manager_turns_total),
        inner_agent_max_turns=_int("INNER_AGENT_MAX_TURNS", Limits.inner_agent_max_turns),
        max_inner_agent_runs=_int("MAX_INNER_AGENT_RUNS", Limits.max_inner_agent_runs),
    )
    return Settings(
        manager_model=os.getenv("MANAGER_MODEL", "anthropic/claude-opus-5-5"),
        worker_model=os.getenv("WORKER_MODEL", "anthropic/claude-opus-5-5"),
        search_model=os.getenv("SEARCH_MODEL", "claude-opus-5-5"),
        search_backend=os.getenv("SEARCH_BACKEND", "anthropic"),
        limits=limits,
    )


def read_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")
