"""The user's side of a pause (brief §2, conversation rules).

The manager asks with `ask_user`; the research then waits. This module is the only way back in:
`submit_answer` checks the answer against the pending question, records it, and builds the message the
manager is resumed with. It is also the only place that sets `approved_plan_version`, so a plan is approved
by a user action, never by the model.

Actions the user can take on a pending question:

| action  | allowed at | effect                                                                    |
|---------|------------|---------------------------------------------------------------------------|
| answer  | A, B, C    | free text (or a picked option). At B this is a change request.            |
| approve | B          | approves exactly the plan version that was shown (optional note)          |
| assume  | A, C       | "continue with explicit assumptions" instead of answering                 |
| cancel  | A, B, C    | ends the research as cancelled; the manager is not resumed               |
"""

from __future__ import annotations

from typing import Literal

from .logbook import Logbook
from .state import ResearchSession, now_iso

AnswerAction = Literal["answer", "approve", "assume", "cancel"]
ACTIONS: tuple[str, ...] = ("answer", "approve", "assume", "cancel")


class AnswerError(ValueError):
    """The answer was refused. `code` is stable for the UI and the tests; the message explains it."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def submit_answer(
    session: ResearchSession, question_id: str, action: AnswerAction, text: str = "",
    logbook: Logbook | None = None,
) -> str | None:
    """Record the user's answer to the pending question.

    Returns the message to resume the manager with, or None when the user cancelled (nothing to resume).
    Raises AnswerError when the answer does not fit the pending question; the state is then unchanged.
    """
    pending = session.pending
    text = (text or "").strip()
    if session.status != "waiting" or pending is None:
        raise AnswerError("no_pending_question", "This research is not waiting for an answer.")
    if question_id != pending.question_id:
        raise AnswerError("wrong_question",
                          f"The open question is {pending.question_id}, not {question_id}.")
    if action not in ACTIONS:
        raise AnswerError("invalid_action", f"Unknown action {action!r}; use one of {', '.join(ACTIONS)}.")
    if action == "answer" and not text:
        raise AnswerError("empty_answer",
                          "An empty answer is not consent. Answer, approve, continue with assumptions, or cancel.")
    if action == "approve":
        if pending.checkpoint != "B":
            raise AnswerError("nothing_to_approve", "Only a plan (checkpoint B) can be approved.")
        current = session.current_plan
        if current is None or pending.plan_version != current.version:
            raise AnswerError("stale_plan", "The plan changed since it was shown; approve the current version.")
    if action == "assume" and pending.checkpoint == "B":
        raise AnswerError("approval_needed",
                          "A plan cannot be accepted by assumption: approve it, ask for a change, or cancel.")

    clarification = next(c for c in session.clarifications if c.question_id == pending.question_id)
    clarification.answer = text or f"({action})"
    clarification.action = action
    clarification.answered_at = now_iso()
    session.pending = None
    head = f"[Answer to {pending.question_id} / checkpoint {pending.checkpoint}]"

    if action == "cancel":
        session.status = "cancelled"
        session.log_decision("cancel", f"cancelled by the user at {pending.question_id}")
        message = None
    elif action == "approve":
        session.approved_plan_version = pending.plan_version
        session.log_decision("approve_plan", f"plan v{pending.plan_version} approved by the user")
        message = f"{head} The user APPROVED plan v{pending.plan_version}." + (f" Note: {text}" if text else "")
    elif action == "assume":
        message = (f"{head} The user chose not to answer and to continue with explicit assumptions. Pick reasonable "
                   "assumptions, state them in the plan and the report, and do not ask about this point again."
                   + (f" Note: {text}" if text else ""))
    else:
        message = f"{head} {text}"
    if action != "cancel":
        session.status = "working"

    if logbook is not None:
        logbook.write(session, "user_answer", question_id=pending.question_id, checkpoint=pending.checkpoint,
                      action=action, input=text, output=message or "")
    return message


def allowed_actions(session: ResearchSession) -> list[str]:
    """The actions the UI should offer for the pending question."""
    pending = session.pending
    if pending is None:
        return []
    if pending.checkpoint == "B":
        return ["approve", "answer", "cancel"]
    return ["answer", "assume", "cancel"]


def format_pending(session: ResearchSession) -> str:
    """The pending question as the user sees it. At B the plan is rendered from the stored version, so the
    user approves what was really planned, not the manager's paraphrase of it."""
    p = session.pending
    if p is None:
        return ""
    lines = [f"{p.question_id} · checkpoint {p.checkpoint}" + (f" · plan v{p.plan_version}" if p.plan_version else ""),
             p.context]
    if p.checkpoint == "B" and p.plan_version:
        plan = session.plans[p.plan_version - 1].plan
        lines += ["", f"Research question: {plan.research_question}", f"Scope: {plan.scope_note}"]
        for topic in plan.topics:
            lines.append(f"Topic: {topic}")
            lines += [f"    - {s.query}  ({s.reason})" for s in plan.searches if s.topic == topic]
        if plan.assumptions:
            lines.append("Assumptions: " + "; ".join(plan.assumptions))
    lines.append("")
    for i, q in enumerate(p.questions, 1):
        lines.append(f"{i}. {q.text}" + (f"   options: {' / '.join(q.options)}" if q.options else ""))
    return "\n".join(lines)
