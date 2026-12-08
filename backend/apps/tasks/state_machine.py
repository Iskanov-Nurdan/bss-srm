"""Декларативная таблица переходов задачи (ARCHITECTURE §6.2). Политики - чистые функции без SQL."""

from collections.abc import Callable
from dataclasses import dataclass

from .models import TaskStatus as S

TERMINAL = (S.DONE, S.CANCELLED, S.REJECTED)


@dataclass
class Relation:
    """Роль актора относительно задачи (вычисляется один раз, без запросов)."""

    user_id: object
    role_code: str
    manager: bool = False
    assignee: bool = False
    co_assignee: bool = False
    reviewer: bool = False
    creator: bool = False
    watcher: bool = False

    @property
    def participant(self):
        return self.assignee or self.co_assignee or self.reviewer or self.creator or self.watcher


def build_relation(task, user, ctx):
    members = list(task.members.all())
    return Relation(
        user_id=user.pk,
        role_code=ctx.role_code,
        manager=ctx.has_perm("tasks.manage") and task.department_id in ctx.managed,
        assignee=task.assignee_id == user.pk,
        co_assignee=any(m.user_id == user.pk and m.role == "co_assignee" for m in members),
        reviewer=task.reviewer_id == user.pk,
        creator=task.creator_id == user.pk,
        watcher=any(m.user_id == user.pk and m.role == "watcher" for m in members),
    )


@dataclass(frozen=True)
class Transition:
    action: str
    from_statuses: tuple
    to: Callable  # task -> status
    policy: Callable  # (task, rel) -> bool
    requires_reason: bool = False
    accepts_quality_score: bool = False
    condition: Callable = lambda task: True  # состояние задачи, не зависящее от актора


def _start(t, r):
    return r.assignee or r.manager


def _submit(t, r):
    return r.assignee or r.co_assignee


def _complete(t, r):
    return r.assignee or r.manager


def _approve(t, r):
    if not (r.reviewer or r.manager):
        return False
    if r.assignee and r.role_code not in ("director", "super_admin"):
        return False
    return True


def _return(t, r):
    return r.reviewer or r.manager


def _manager(t, r):
    return r.manager


def _cancel(t, r):
    return r.manager or (r.creator and t.status == S.NEW)


TRANSITIONS = {
    "start": Transition("start", (S.ASSIGNED,), lambda t: S.IN_PROGRESS, _start),
    "submit": Transition("submit", (S.IN_PROGRESS,), lambda t: S.ON_REVIEW, _submit),
    "complete": Transition(
        "complete", (S.IN_PROGRESS,), lambda t: S.DONE, _complete, condition=lambda t: not t.requires_review
    ),
    "approve": Transition("approve", (S.ON_REVIEW,), lambda t: S.DONE, _approve, accepts_quality_score=True),
    "return": Transition("return", (S.ON_REVIEW,), lambda t: S.IN_PROGRESS, _return, requires_reason=True),
    "pause": Transition(
        "pause", (S.ASSIGNED, S.IN_PROGRESS), lambda t: S.PAUSED, _manager, requires_reason=True
    ),
    "resume": Transition("resume", (S.PAUSED,), lambda t: t.status_before_pause or S.IN_PROGRESS, _manager),
    "reject": Transition("reject", (S.NEW, S.ASSIGNED), lambda t: S.REJECTED, _manager, requires_reason=True),
    "cancel": Transition(
        "cancel",
        (S.NEW, S.ASSIGNED, S.IN_PROGRESS, S.ON_REVIEW, S.PAUSED),
        lambda t: S.CANCELLED,
        _cancel,
        requires_reason=True,
    ),
    "reopen": Transition(
        "reopen",
        (S.DONE, S.REJECTED),
        lambda t: S.IN_PROGRESS if t.status == S.DONE else S.NEW,
        _manager,
        requires_reason=True,
    ),
}
ACTION_ORDER = list(TRANSITIONS)
ASSIGN_STATUSES = (S.NEW, S.ASSIGNED, S.IN_PROGRESS, S.PAUSED)


def is_applicable(spec, task):
    return task.status in spec.from_statuses and spec.condition(task)


def option(spec, task):
    return {
        "action": spec.action,
        "to_status": str(spec.to(task)),
        "requires_reason": spec.requires_reason,
        "accepts_quality_score": spec.accepts_quality_score,
    }


def allowed_transitions(task, rel):
    return [
        option(spec, task)
        for spec in (TRANSITIONS[a] for a in ACTION_ORDER)
        if is_applicable(spec, task) and spec.policy(task, rel)
    ]
