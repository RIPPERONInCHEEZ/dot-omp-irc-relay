"""Optional, transport-neutral Dotline routing rules. No I/O or dependencies."""
from dataclasses import dataclass
from enum import Enum
import re


class Priority(str, Enum):
    UPDATE = "UPDATE"
    ACTION = "ACTION"
    URGENT = "URGENT"


_HEADER = re.compile(
    r"(UPDATE|ACTION|URGENT) \| ([A-Za-z0-9][A-Za-z0-9 ._/-]{0,39}) \| ([!-~][ -~]*)\Z",
    re.ASCII,
)


@dataclass(frozen=True)
class Notice:
    text: str
    declared: Priority | None = None
    project_hint: str | None = None
    detail: str | None = None


def parse_notice(text: str) -> Notice:
    """A missing or malformed label leaves an ordinary, unlabelled notice."""
    if not isinstance(text, str):
        raise TypeError("notice must be text")
    if len(text) <= 220 and (match := _HEADER.fullmatch(text)):
        label, project, detail = match.groups()
        if project == project.strip() and detail == detail.strip():
            return Notice(text, Priority(label), project, detail)
    return Notice(text)


@dataclass(frozen=True)
class Assessment:
    """Receiver's assessment of current impact, never data from a sender."""
    major_blocker: bool = False
    credible_risk: bool = False
    time_critical_decision: bool = False
    actionable_by_owner: bool = False

    def __post_init__(self):
        if any(type(v) is not bool for v in (
            self.major_blocker, self.credible_risk, self.time_critical_decision,
            self.actionable_by_owner,
        )):
            raise TypeError("assessment flags must be actual booleans")


def delivery_priority(assessment: Assessment) -> Priority:
    """The declared hint deliberately cannot grant a priority."""
    if assessment.major_blocker or assessment.credible_risk or assessment.time_critical_decision:
        return Priority.URGENT
    if assessment.actionable_by_owner:
        return Priority.ACTION
    return Priority.UPDATE


def plan_delivery(entries, *, fast_wake: bool):
    """Separate urgent alerts, actionable notes, and updates; preserve order.

    The caller supplies only validated notices with independent assessments.
    On a fast wake, actions and updates stay pending for the scheduled digest.
    This function does not send, read, acknowledge or deduplicate notices.
    """
    urgent, actions, updates = [], [], []
    for receipt_id, assessment in entries:
        priority = delivery_priority(assessment)
        if priority is Priority.URGENT:
            urgent.append(receipt_id)
        elif not fast_wake and priority is Priority.ACTION:
            actions.append(receipt_id)
        elif not fast_wake:
            updates.append(receipt_id)
    return tuple(urgent), tuple(actions), tuple(updates)
