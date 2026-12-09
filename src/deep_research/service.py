"""The research service (brief §3): several researches in one server run, each paused and resumed on its own.

The UI and the CLI only talk to this class. It keeps every research in memory by research_id (no recovery
after a server crash, as the brief allows), finds an answer by research_id + question_id, and holds one lock
per research so a second click cannot start a second run of the same research.

| call                          | when                         | refused when                                   |
|-------------------------------|------------------------------|------------------------------------------------|
| create(request, conv_id)      | a new research               | empty request                                  |
| start(research_id)            | first run of a new research  | already started / running                      |
| answer(research_id, qid, ...) | the research is waiting      | unknown id, running (busy), wrong/old question |
| cancel(research_id)           | waiting or working           | already finished                               |
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from agents import Agent

from .config import Settings, load_settings
from .conversation import AnswerAction, AnswerError, submit_answer
from .manager import build_manager, build_services, run_segment
from .state import ResearchSession, new_id
from .tools import ManagerContext, Services


@dataclass
class _Entry:
    ctx: ManagerContext
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    started: bool = False


class ResearchService:
    def __init__(self, settings: Settings | None = None, services: Services | None = None,
                 manager: Agent | None = None):
        self.settings = settings or load_settings()
        self.services = services or build_services(self.settings)
        self.manager = manager or build_manager(self.settings)
        self._entries: dict[str, _Entry] = {}

    # ---------------------------------------------------------------- lookup

    def get(self, research_id: str) -> ResearchSession:
        return self._entry(research_id).ctx.session

    def context(self, research_id: str) -> ManagerContext:
        return self._entry(research_id).ctx

    def is_running(self, research_id: str) -> bool:
        return self._entry(research_id).lock.locked()

    def list(self, conversation_id: str | None = None) -> list[ResearchSession]:
        """Newest first; one conversation's researches when conversation_id is given."""
        sessions = [e.ctx.session for e in self._entries.values()]
        if conversation_id is not None:
            sessions = [s for s in sessions if s.conversation_id == conversation_id]
        return sorted(sessions, key=lambda s: s.created_at, reverse=True)

    def _entry(self, research_id: str) -> _Entry:
        try:
            return self._entries[research_id]
        except KeyError:
            raise AnswerError("unknown_research", f"No research with id {research_id}.") from None

    # ---------------------------------------------------------------- actions

    def create(self, request: str, conversation_id: str | None = None) -> ResearchSession:
        request = (request or "").strip()
        if not request:
            raise AnswerError("empty_request", "Type a research request first.")
        session = ResearchSession(request, conversation_id=conversation_id or new_id("conv"))
        self._entries[session.research_id] = _Entry(ManagerContext(session=session, services=self.services))
        self.services.logbook.write(session, "research_created", input=request)
        return session

    async def start(self, research_id: str) -> ResearchSession:
        entry = self._entry(research_id)
        if entry.started:
            raise AnswerError("already_started", "This research has already started.")
        entry.started = True
        return await self._run(entry, entry.ctx.session.original_request)

    async def answer(self, research_id: str, question_id: str, action: AnswerAction, text: str = "") -> ResearchSession:
        """Answer the open question and resume the same manager. A second click while the first is still
        running is refused (busy); one that arrives after it is refused by the question id (it was answered)."""
        entry = self._entry(research_id)
        if entry.lock.locked():
            raise AnswerError("busy", "This research is already working on an answer. Wait for it.")
        async with entry.lock:
            message = submit_answer(entry.ctx.session, question_id, action, text, self.services.logbook)
            if message is None:  # the user cancelled
                return self._cancelled(entry)
            return await self._run_locked(entry, message)

    def cancel(self, research_id: str) -> ResearchSession:
        """Waiting: cancel now. Working: stop at the next manager step (the current tool call finishes)."""
        entry = self._entry(research_id)
        session = entry.ctx.session
        if session.finished:
            raise AnswerError("finished", f"This research is already {session.status}.")
        if session.status == "waiting" and not entry.lock.locked():
            submit_answer(session, session.pending.question_id, "cancel", "", self.services.logbook)
            self._cancelled(entry)
        else:
            session.cancel_requested = True
            entry.ctx.events.append("Cancel requested: stopping after the current step...")
        return session

    # ---------------------------------------------------------------- running

    async def _run(self, entry: _Entry, message: str) -> ResearchSession:
        if entry.lock.locked():
            raise AnswerError("busy", "This research is already running.")
        async with entry.lock:
            return await self._run_locked(entry, message)

    async def _run_locked(self, entry: _Entry, message: str) -> ResearchSession:
        await run_segment(self.manager, entry.ctx, message)
        session = entry.ctx.session
        if session.cancel_requested and session.status == "waiting":  # cancel arrived as the run paused
            submit_answer(session, session.pending.question_id, "cancel", "", self.services.logbook)
            self._cancelled(entry)
        return session

    def _cancelled(self, entry: _Entry) -> ResearchSession:
        session = entry.ctx.session
        session.end_note = "Cancelled by the user.\n" + session.progress_summary()
        self.services.logbook.write(session, "research_end", output=session.end_note)
        entry.ctx.events.append("Research cancelled by the user.")
        return session
