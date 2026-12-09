"""Web search backends and the per-query search step.

The lab's Search Agent used OpenAI's hosted WebSearchTool. With Claude we call Anthropic's server-side
web search instead, with the lab's search instructions. Titles and URLs are read from the API's
search-result blocks and citations, never from the model's text, so every source in the registry was
really returned during the research (brief §4).

MockSearchBackend returns clearly labelled fake results (title "[MOCK] ...", host "mock.invalid") for tests
and for the failure / separation scenarios the brief allows to simulate (§5).
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from typing import Protocol

import anthropic
from anthropic import AsyncAnthropic

from .config import Limits, read_prompt
from .schemas import QueryResult, SearchRequest
from .state import ResearchSession

# The basic variant always returns `web_search_tool_result` blocks (the dynamic-filtering variant may route
# results through code execution instead), which keeps source extraction simple and reliable.
WEB_SEARCH_TOOL = {"type": "web_search_20250305", "name": "web_search", "max_uses": 2}
FALLBACK_SOURCES_PER_QUERY = 5  # when the summary carries no citations


@dataclass
class RawSearchOutcome:
    """What one search attempt produced, before sources get ids."""

    text_blocks: list[tuple[str, list[str]]] = field(default_factory=list)  # (text, cited urls)
    results: list[tuple[str, str]] = field(default_factory=list)  # (title, url) returned by search
    cited_titles: dict[str, str] = field(default_factory=dict)  # url -> title, from the API's citations
    error: str | None = None
    mock: bool = False


class SearchBackend(Protocol):
    async def search(self, query: str, reason: str) -> RawSearchOutcome: ...


class AnthropicSearchBackend:
    """Real search: Claude + the server-side web_search tool, summarised with the lab's instructions."""

    def __init__(self, model: str, client: AsyncAnthropic | None = None):
        self.model = model
        # SDK retries off: our own retry loop counts every retry (brief §3).
        self.client = client or AsyncAnthropic(max_retries=0, timeout=180)
        self.instructions = read_prompt("search_summarizer.md")

    async def search(self, query: str, reason: str) -> RawSearchOutcome:
        messages: list[dict] = [
            {"role": "user", "content": f"Search term: {query}\nReason for searching: {reason}"}
        ]
        outcome = RawSearchOutcome()
        try:
            for _ in range(3):  # pause_turn continuations
                msg = await self.client.messages.create(
                    model=self.model,
                    max_tokens=6000,
                    system=self.instructions,
                    output_config={"effort": "low"},
                    tools=[WEB_SEARCH_TOOL],
                    messages=messages,
                )
                self._collect(msg.content, outcome)
                if msg.stop_reason != "pause_turn":
                    break
                messages.append({"role": "assistant", "content": msg.content})
        except anthropic.APIError as exc:  # connection, timeout, status errors
            outcome.error = f"{type(exc).__name__}: {str(exc)[:200]}"
        return outcome

    @staticmethod
    def _collect(content: list, outcome: RawSearchOutcome) -> None:
        for block in content:
            if block.type == "web_search_tool_result":
                if isinstance(block.content, list):
                    outcome.results += [(r.title, r.url) for r in block.content]
                else:  # an error object, e.g. max_uses_exceeded / unavailable
                    outcome.error = f"web_search error: {getattr(block.content, 'error_code', 'unknown')}"
            elif block.type == "text" and block.text.strip():
                cites = [c for c in (block.citations or []) if getattr(c, "type", "") == "web_search_result_location"]
                cited = [c.url for c in cites]
                outcome.cited_titles.update({c.url: c.title for c in cites if getattr(c, "title", None)})
                outcome.text_blocks.append((block.text, cited))
        if outcome.results and outcome.error and outcome.error.startswith("web_search error"):
            outcome.error = None  # one of several searches failed but others returned results


class MockSearchBackend:
    """Labelled fake search. `script` maps a query substring to ok | empty | fail | flaky (fails once)."""

    def __init__(self, script: dict[str, str] | None = None, delay: float = 0.0):
        self.script = script or {}
        self.delay = delay
        self.calls: list[str] = []
        self._flaky_seen: set[str] = set()

    def _mode(self, query: str) -> str:
        for key, mode in self.script.items():
            if key.lower() in query.lower():
                return mode
        return "ok"

    async def search(self, query: str, reason: str) -> RawSearchOutcome:
        self.calls.append(query)
        if self.delay:
            await asyncio.sleep(self.delay)
        mode = self._mode(query)
        if mode == "fail" or (mode == "flaky" and query not in self._flaky_seen):
            self._flaky_seen.add(query)
            return RawSearchOutcome(error="MockSearchError: simulated search failure", mock=True)
        if mode == "empty":
            return RawSearchOutcome(mock=True)
        slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")[:40] or "query"
        urls = [f"https://mock.invalid/{slug}/{i}" for i in (1, 2)]
        return RawSearchOutcome(
            text_blocks=[
                (f"[MOCK] Simulated finding 1 for '{query}'.", [urls[0]]),
                (f"[MOCK] Simulated finding 2 for '{query}'.", [urls[1]]),
            ],
            results=[(f"[MOCK] Source {i} for {query}", u) for i, u in enumerate(urls, 1)],
            mock=True,
        )


async def run_query(
    session: ResearchSession, backend: SearchBackend, request: SearchRequest, limits: Limits
) -> QueryResult:
    """One query with retries. Registers the sources it really received and returns the contract."""
    attempts = 0
    outcome = RawSearchOutcome()
    while True:
        attempts += 1
        outcome = await backend.search(request.query, request.reason)
        if outcome.error is None or attempts > limits.max_retries_per_query:
            break
        session.counters.retries += 1

    if outcome.error is not None:
        return QueryResult(
            query=request.query, status="failed", summary="", source_ids=[], attempts=attempts,
            error=outcome.error, mock=outcome.mock,
        )
    if not outcome.results and not outcome.text_blocks:
        return QueryResult(
            query=request.query, status="empty", summary="", source_ids=[], attempts=attempts, mock=outcome.mock
        )

    # Every URL below came from the API (search results or citations), never from the model's text.
    titles = {**outcome.cited_titles, **{url: title for title, url in outcome.results if title}}
    source_ids: list[str] = []

    def sid(url: str) -> str:
        ref = session.register_source(titles.get(url, url), url, request.query, mock=outcome.mock)
        if ref.source_id not in source_ids:
            source_ids.append(ref.source_id)
        return ref.source_id

    parts = []
    for text, cited in outcome.text_blocks:
        markers = "".join(f" [{sid(u)}]" for u in dict.fromkeys(cited))
        parts.append(text.rstrip() + markers)
    if not source_ids:  # no citations in the summary: keep the top results it was based on
        for _, url in outcome.results[:FALLBACK_SOURCES_PER_QUERY]:
            sid(url)

    return QueryResult(
        query=request.query, status="ok" if source_ids else "empty", summary="".join(parts).strip(),
        source_ids=source_ids, attempts=attempts, mock=outcome.mock,
    )


def make_backend(kind: str, model: str) -> SearchBackend:
    if kind == "mock":
        return MockSearchBackend()
    return AnthropicSearchBackend(model)
