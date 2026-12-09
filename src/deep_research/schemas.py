"""Input/output contracts for the agents and tools (brief §1, "Input and output contracts").

The lab's WebSearchItem / WebSearchPlan / ReportData are kept and extended. Search results and
clarification requests get their own models. Every tool returns one of these models as JSON, and
`validate_tool_output` checks a JSON string against its model, so free text never replaces a contract.
"""

from __future__ import annotations

from typing import Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------- planning (lab, extended)


class WebSearchItem(BaseModel):
    """Lab model plus `topic`, which ties every query to an approved scope area (brief §2, checkpoint B)."""

    reason: str = Field(description="Your reasoning for why this search is important to the query.")
    query: str = Field(description="The search term to use for the web search.")
    topic: str = Field(description="The topic from `topics` (copied verbatim) that this search covers.")


class WebSearchPlan(BaseModel):
    """Lab model plus the fields the manager and the user need to judge the plan."""

    research_question: str = Field(description="The research question as currently understood, in one or two sentences.")
    topics: list[str] = Field(description="The 2-5 topics (scope areas) the research covers.")
    searches: list[WebSearchItem] = Field(description="A list of web searches to perform to best answer the query.")
    assumptions: list[str] = Field(description="Assumptions made where the request is silent. Empty if none.")
    scope_note: str = Field(description="One sentence: what is in scope and what is deliberately left out.")


class PlanResult(BaseModel):
    """Output of the plan_research tool."""

    plan_version: int
    plan: WebSearchPlan
    approved: bool = Field(description="True only if the user has approved this exact plan version.")
    note: str


# ---------------------------------------------------------------- searching


class SourceRef(BaseModel):
    """A source actually returned by a web search. Ids are assigned by code (S1, S2, ...)."""

    source_id: str
    title: str
    url: str
    query: str
    mock: bool = False


class QueryResult(BaseModel):
    query: str
    status: Literal["ok", "empty", "failed"]
    summary: str = Field(description="2-3 paragraph summary with [S#] markers; empty when not ok.")
    source_ids: list[str]
    attempts: int
    error: str | None = None
    mock: bool = False


class SearchBatchResult(BaseModel):
    """Output of the search_web tool: one entry per query, plus the sources it added."""

    results: list[QueryResult]
    new_sources: list[SourceRef]
    searches_used: int
    searches_remaining: int


class SearchRequest(BaseModel):
    """One query the manager chose for a batch."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(description="The web search query.")
    reason: str = Field(description="Why this query is needed now.")
    topic: str = Field(
        description="The approved plan topic this query belongs to, copied verbatim. A query for a topic outside "
        "the approved plan is a scope change and is refused."
    )


# ---------------------------------------------------------------- clarification


class ClarifyQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(description="One short, focused question.")
    options: list[str] = Field(description="2-4 short suggested answers the user can pick; empty for a free-text "
                               "question. At checkpoint B never offer approval as an option: the UI has an Approve "
                               "button, so options there are concrete changes only.")
    multi_select: bool = Field(default=False, description="True when the user may pick several options.")


class ClarificationRequest(BaseModel):
    """Input of the ask_user tool."""

    model_config = ConfigDict(extra="forbid")

    checkpoint: Literal["A", "B", "C"] = Field(
        description="A = before planning, B = plan approval before searching, C = mid-research direction."
    )
    context: str = Field(description="One or two sentences the user needs to answer (e.g. what was found).")
    questions: list[ClarifyQuestion] = Field(min_length=1, max_length=3, description="1 to 3 focused questions.")


class PendingQuestion(BaseModel):
    """What the UI shows while the research waits. The answer must quote question_id."""

    question_id: str
    research_id: str
    checkpoint: Literal["A", "B", "C"]
    context: str
    questions: list[ClarifyQuestion]
    plan_version: int | None = None


# ---------------------------------------------------------------- report (lab, extended)


class ReportDraft(BaseModel):
    """What the writer agent produces. Code turns it into ReportData."""

    short_summary: str = Field(description="A short 2-3 sentence summary of the findings.")
    findings_md: str = Field(description="Markdown: what the sources say, each claim with [S#] markers.")
    conclusions_md: str = Field(description="Markdown: what follows from the findings for this request.")
    limitations_md: str = Field(description="Markdown: limits of the evidence and of this research.")
    assumptions: list[str] = Field(description="Assumptions the report relies on.")
    information_gaps: list[str] = Field(description="Questions the sources did not answer.")
    cited_source_ids: list[str] = Field(description="Every source id used, e.g. ['S1', 'S4'].")
    follow_up_questions: list[str] = Field(description="Suggested topics to research further")


class ReportData(BaseModel):
    """Lab model (short_summary, markdown_report, follow_up_questions) plus the structured sections."""

    short_summary: str
    markdown_report: str
    follow_up_questions: list[str]
    findings_md: str
    conclusions_md: str
    limitations_md: str
    assumptions: list[str]
    information_gaps: list[str]
    cited_source_ids: list[str]
    unknown_source_ids: list[str] = Field(default_factory=list, description="Cited ids not in the registry (removed).")
    removed_urls: list[str] = Field(default_factory=list, description="Links in the draft that no search returned (removed).")
    language: str = "en"


class WriteResult(BaseModel):
    """Output of the write_report tool (to the manager)."""

    report_version: int
    short_summary: str
    cited_sources: int
    unknown_source_ids: list[str]
    note: str


# ---------------------------------------------------------------- tool errors

class ToolError(BaseModel):
    """Returned instead of a normal result when a tool cannot run (limit, bad input, failure)."""

    error: str
    detail: str


M = TypeVar("M", bound=BaseModel)


def validate_tool_output(raw: str, model: type[M]) -> M:
    """Parse a tool's JSON string and check it against its contract. Raises pydantic.ValidationError."""
    return model.model_validate_json(raw)
