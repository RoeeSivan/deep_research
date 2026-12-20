# Deep Research with a manager agent

Assignment 2, AI Engineering course (Dr. Paul Avrahami). An upgrade of the Lab 4 research app: the fixed
plan → search → write → send sequence of `ResearchManager.run` is replaced by a **manager agent** that chooses
the next tool after every result, asks the user focused questions at three checkpoints, really pauses while it
waits, and resumes the same research from the same point.

- Explanation document (Hebrew, 4 pages): [`report/REPORT.pdf`](report/REPORT.pdf)
- Full submission document (explanation + scenario table, transcripts, both reports, tool-call log):
  [`report/SUBMISSION.pdf`](report/SUBMISSION.pdf)
- Demo video (2:40, real search, Hebrew narration over the captions): submitted inside the hand-in ZIP, `hw2_demo_narrated.mp4`
- Evidence per scenario: [`results/`](results/) · summary table: [`results/scenarios.md`](results/scenarios.md)

## Install

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/RoeeSivan/deep_research.git
cd deep_research
uv sync                      # creates .venv and installs the locked versions (uv.lock)
cp .env.example .env         # then put your key in ANTHROPIC_API_KEY
```

## Run

```bash
uv run python app.py           # Gradio UI with real web search  ->  http://127.0.0.1:7860
uv run python app.py --mock    # same UI with labelled MOCK search (no web calls; tests and failure demos)

uv run python scripts/run_cli.py "your request"      # one research in the terminal (/approve, /assume, /cancel)
uv run python scripts/run_scenarios.py               # the acceptance scenarios and both demo runs -> results/
uv run pytest                                        # 69 tests, scripted fake model, no API calls
```

The search backend is chosen only by the `--mock` flag, never by an environment variable, and the UI header
shows a badge (`Real web search` / `MOCK search`), so a mock run cannot be mistaken for a real one.

## Model and library versions

| | |
|---|---|
| Model | **Claude Opus 5.5** for every agent (manager, planner, search, writer) |
| Agent framework | OpenAI Agents SDK `openai-agents` 0.26.2, driving Claude through `litellm` 1.113.0 |
| Web search | Anthropic server tool `web_search_20250305` via `anthropic` 2.18.0 |
| UI | `gradio` 6.33.0 |
| Contracts | `pydantic` 2.14.4 |
| Other | `python-dotenv` 1.2.4 · tests: `pytest` 9.2.0, `pytest-asyncio` 1.5.0 |
| Python | 3.12 |

Exact versions of every dependency are pinned in `uv.lock`.

The lab used OpenAI models. This project keeps the OpenAI Agents SDK (agents, tools, `tool_use_behavior`, hooks)
and swaps only the model provider. Two consequences: the lab's hosted `WebSearchTool` is replaced by Anthropic's
web search, and the OpenAI trace viewer (which needs an OpenAI key) is replaced by our own tool-call log.

## Environment variables

| variable | required | default | meaning |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | yes | | API key (read by LiteLLM and by the Anthropic SDK) |
| `MANAGER_MODEL` | no | `anthropic/claude-opus-5-5` | manager agent (LiteLLM name) |
| `WORKER_MODEL` | no | `anthropic/claude-opus-5-5` | planner and writer agents (LiteLLM name) |
| `SEARCH_MODEL` | no | `claude-opus-5-5` | model of the web-search call (bare Anthropic id) |

`.env.example` is the template; `.env` is git-ignored.

## Run limits

All limits are enforced in code and can be overridden in `.env`. Counters belong to the research and only grow:
a pause and a resume never reset them.

| limit | variable | default |
|---|---|---|
| web searches per research | `MAX_SEARCH_QUERIES` | 15 |
| queries in one `search_web` batch | `MAX_QUERIES_PER_BATCH` | 6 |
| clarification rounds (plan approval included) | `MAX_CLARIFY_ROUNDS` | 4 |
| retries of a failed search | `MAX_RETRIES_PER_QUERY` | 2 |
| manager turns between two pauses | `MANAGER_MAX_TURNS_PER_SEGMENT` | 15 |
| manager turns per research | `MAX_MANAGER_TURNS_TOTAL` | 40 |
| turns of one planner / writer run | `INNER_AGENT_MAX_TURNS` | 3 |
| planner + writer runs per research | `MAX_INNER_AGENT_RUNS` | 10 |

When a limit is reached the tool returns a structured error and the manager writes with what it has; when the
research cannot continue it ends as `failed` with a "completed / missing" summary. A mandatory plan approval is
never skipped because a limit ran out.

## How it works

```
Gradio UI (app.py)  ── start / answer / approve / continue with assumptions / cancel
      │
ResearchService (service.py)      one entry per research_id, one asyncio.Lock per research
      │  run_segment(): Runner.run(manager, saved history + the new user message)
      ▼
Research Manager agent (prompts/manager.md)       chooses one tool per turn
      ├─ plan_research  → Planner Agent  → PlanResult (versioned WebSearchPlan)
      ├─ search_web     → Search Agent, one call per query, in parallel → SearchBatchResult
      ├─ write_report   → Writer Agent   → ReportData (findings / conclusions / limitations)
      └─ ask_user       → no agent: stores a PendingQuestion and ends the run (the pause)
```

| tool | input | output | code-enforced rule |
|---|---|---|---|
| `plan_research` | updated request, clarifications, constraints, change request | `PlanResult`: plan version, research question, topics, queries with reasons | every new version needs a new approval |
| `search_web` | a batch of 1 to 6 queries, each with a reason and an approved topic | `SearchBatchResult`: per query `ok / empty / failed`, summary with `[S#]`, new sources | refused unless the user approved the current plan version; a topic outside the plan is refused |
| `write_report` | updated research question, guidance from the answers | `WriteResult`; the stored `ReportData` | sources rendered from the registry; unknown ids and links are removed |
| `ask_user` | `ClarificationRequest`: checkpoint A / B / C, context, 1 to 3 questions | `PendingQuestion` with a question id | checkpoint must fit the stage; the run stops until the user answers |

The order of the calls is not written anywhere in the code: there is no fixed sequence and no `if` chain.
The code runs the SDK, keeps the state, validates input and enforces approvals and limits.

**Clarification checkpoints.** A: before the plan, only when details that change the search are missing.
B: after the plan and before the first search, always; only a user action (`conversation.submit_answer`) sets
`approved_plan_version`. C: after initial findings, only when they force a choice the user can make.

**Pause and resume.** `ask_user` stores the question and sets the status to `waiting`; the manager's
`tool_use_behavior` (`pause_on_pending_question`, same idea as `StopAtTools`) ends the run. The answer is matched
by research id + question id, appended to the same manager history, and the same manager continues. A second
click is refused (`busy`, then `wrong_question`), and a search sent in the same model response as a question is
refused by the same-turn guard.

## Project layout

```
app.py                      Gradio UI (English / Hebrew, RTL)
prompts/                    manager.md, planner.md, search_summarizer.md, writer.md
src/deep_research/
  config.py                 models and limits
  schemas.py                Pydantic contracts for every tool input and output
  state.py                  ResearchSession: requests, clarifications, plans + approval, findings, sources, counters
  lab_agents.py             the lab's planner and writer agents, reused with extended contracts
  web_search.py             real search (Anthropic), labelled mock search, retries, source registry
  tools.py                  the four tools, the approval gate, the same-turn guard, build_report
  manager.py                the manager agent, hooks (turn counting, cancel), run_segment
  conversation.py           submit_answer: answer / approve / assume / cancel
  service.py                ResearchService: store, lock, start / answer / cancel
  logbook.py, records.py    tool-call log (JSONL) and the per-research record
scripts/                    run_cli.py, run_scenarios.py, build_report.py
tests/                      69 tests (scripted fake model, mock search)
results/                    evidence of the acceptance scenarios and the two demo runs
report/                     explanation document, architecture diagram, submission document
```

## Evidence (brief §5 and §6)

Each folder in `results/` holds the saved state of one research: `state.json` (requests, answers, every plan
version and its approval, query results, sources, decisions, counters), `report.md`, `log.jsonl` (raw tool-call
log), `trace.md` (the same log as a table), `transcript.md` (questions, answers and plan versions) and
`checks.json` (what the scenario script verified on the saved state).

| folder | scenario | search |
|---|---|---|
| `run1_vague_request` | demo run 1 · scenarios 1 and 2 | real |
| `run2_detailed_request` | demo run 2 · scenario 4 | real |
| `scenario3_direction_change` | scenario 3 | real |
| `scenario5_two_conversations` | scenario 5 | mock (labelled) |
| `scenario6_failures_and_limits` | scenario 6 | mock (labelled) |

Every UI research is also exported to `runs/<research_id>/` (git-ignored) and can be downloaded as a zip from
the UI.

## Notes

- Email sending from the lab was removed. The brief makes it optional; the report is shown in the UI and can be
  downloaded as Markdown.
- State is kept in memory for the life of the server process, as the brief allows.
