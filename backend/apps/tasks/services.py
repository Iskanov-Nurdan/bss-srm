"""Все мутации задачи. Каждая функция: transaction.atomic() + select_for_update на Task первым действием,
старые значения читаются внутри блокировки, затем проверки, изменения, TaskHistory, AuditLog, Notification.
WS-события и email - через on_commit."""

import datetime as dt

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.presenters import user_short
from apps.accounts.scopes import get_access_context
from apps.audit import services as audit
from apps.common.exceptions import ApiError, conflict, not_found, permission_denied, validation_error
from apps.notifications.services import department_managers_for_notify, notify
from apps.organizations.models import Department, Organization
from apps.organizations.working_time import compute_remind_at
from apps.platform_events import services as platform_events

from . import events
from .models import (
    HistoryEvent,
    MemberRole,
    ReminderKind,
    Task,
    TaskAttachment,
    TaskComment,
    TaskHistory,
    TaskMember,
    TaskReminder,
    TaskStatus,
)
from .state_machine import (
    ASSIGN_STATUSES,
    TERMINAL,
    TRANSITIONS,
    allowed_transitions,
    build_relation,
    is_applicable,
)

S = TaskStatus


# ---------------------------------------------------------------- helpers
def lock_task(task_id):
    try:
        return (
            Task.objects.select_for_update(of=("self",))
            .select_related("department", "assignee", "reviewer", "creator")
            .prefetch_related("members__user")
            .get(pk=getattr(task_id, "pk", task_id))
        )
    except Task.DoesNotExist:
        raise not_found()


def user_ref(u):
    return {"id": str(u.pk), "full_name": u.full_name} if u else None


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S.%fZ") if d else None


def add_history(
    task,
    actor,
    event,
    field=None,
    old=None,
    new=None,
    reason="",
    new_status=None,
    context=None,
    occurred_at=None,
):
    now = timezone.now()
    return TaskHistory.objects.create(
        task=task,
        actor=actor,
        event=event,
        field=field,
        old_value=old,
        new_value=new,
        reason=reason or "",
        new_status=new_status,
        context=context,
        occurred_at=occurred_at or now,
    )


def task_payload(task, **extra):
    return {"task_id": str(task.pk), "task_number": task.number, **extra}


def label(task):
    return f"T-{task.number}"


def _members(task, role):
    return [m.user for m in task.members.all() if m.role == role]


def _participants(task):
    users = {}
    for u in (task.assignee, task.reviewer, task.creator):
        if u:
            users[u.pk] = u
    for m in task.members.all():
        users[m.user_id] = m.user
    return list(users.values())


def _active_user(user_id, field):
    u = User.staff.select_related("profile").filter(pk=user_id, is_active=True).first()
    if u is None:
        raise validation_error({field: ["Пользователь не найден или неактивен."]})
    return u


def _active_users(ids, field):
    ids = list(dict.fromkeys(ids))
    users = {u.pk: u for u in User.staff.select_related("profile").filter(pk__in=ids, is_active=True)}
    errors = {}
    for i, uid in enumerate(ids):
        if uid not in users:
            errors[f"{field}.{i}"] = ["Пользователь не найден или неактивен."]
    if errors:
        raise validation_error(errors)
    return [users[i] for i in ids]


def _require_future(deadline, field="deadline"):
    if deadline is not None and deadline <= timezone.now():
        raise validation_error({field: ["Дедлайн не может быть в прошлом."]})


def _set_remind(task):
    task.remind_at = compute_remind_at(task.deadline, Organization.objects.get_solo())


def _rel(task, user):
    ctx = get_access_context(user)
    return ctx, build_relation(task, user, ctx)


def _invalid_transition(task, rel, action, msg):
    return ApiError(
        409,
        "invalid_transition",
        "Недопустимый переход статуса.",
        {"action": [msg], "allowed_transitions": allowed_transitions(task, rel)},
    )


def _check_expected_status(task, expected):
    if expected and task.status != expected:
        raise ApiError(409, "status_conflict", "Статус задачи уже изменился. Обновите данные.")


# ---------------------------------------------------------------- create
def create_task(actor, data):
    ctx = get_access_context(actor)
    dept = Department.objects.filter(pk=data["department_id"], is_active=True).first()
    if dept is None:
        raise validation_error({"department_id": ["Отдел не найден."]})
    is_mgr = ctx.has_perm("tasks.manage") and dept.pk in ctx.managed
    own_dept_id = getattr(getattr(actor, "profile", None), "department_id", None)
    assignee = None
    deadline = data.get("deadline")
    _require_future(deadline)
    if data.get("assignee_id"):
        assignee = _active_user(data["assignee_id"], "assignee_id")
        if deadline is None:
            raise validation_error({"deadline": ["Для назначения исполнителя нужен дедлайн."]})
        if is_mgr:
            if getattr(assignee.profile, "department_id", None) != dept.pk:
                raise validation_error({"assignee_id": ["Исполнитель должен быть сотрудником этого отдела."]})
        elif assignee.pk == actor.pk and own_dept_id == dept.pk:
            pass
        else:
            raise permission_denied("Назначить исполнителя может только менеджер отдела.")
    personal = assignee is not None and assignee.pk == actor.pk
    requires_review = data.get("requires_review")
    if requires_review is None:
        requires_review = not personal
    if personal and not is_mgr:
        requires_review = False
    reviewer = None
    if data.get("reviewer_id"):
        reviewer = _active_user(data["reviewer_id"], "reviewer_id")
    elif requires_review:
        if is_mgr:
            reviewer = actor
        elif dept.head_id:
            reviewer = User.staff.filter(pk=dept.head_id, is_active=True).first()
        if reviewer is not None and assignee is not None and reviewer.pk == assignee.pk:
            reviewer = None
    if requires_review and reviewer and assignee and reviewer.pk == assignee.pk:
        raise validation_error({"reviewer_id": ["Проверяющий не может совпадать с исполнителем."]})
    co = _active_users(data.get("co_assignee_ids") or [], "co_assignee_ids")
    if assignee and any(u.pk == assignee.pk for u in co):
        raise validation_error({"co_assignee_ids": ["Исполнитель не может быть соисполнителем."]})
    watchers = _active_users(data.get("watcher_ids") or [], "watcher_ids")
    source = actor.profile.department if own_dept_id else None
    is_request = bool(source is not None and source.pk != dept.pk and not is_mgr)
    if assignee is None and not is_mgr:
        if not any(w.pk == actor.pk for w in watchers):
            watchers.append(actor)
    docs = []
    if data.get("document_ids"):
        from apps.documents.access import editable_documents

        docs = editable_documents(actor, data["document_ids"])
    now = timezone.now()
    with transaction.atomic():
        task = Task(
            title=data["title"],
            description=data.get("description") or "",
            department=dept,
            source_department=source,
            is_request=is_request,
            creator=actor,
            assignee=assignee,
            reviewer=reviewer,
            requires_review=requires_review,
            priority=data.get("priority") or "medium",
            status=S.ASSIGNED if assignee else S.NEW,
            deadline=deadline,
            complexity=data.get("complexity"),
            first_assigned_at=now if assignee else None,
        )
        _set_remind(task)
        task.save()
        task = Task.objects.select_related("department", "assignee", "reviewer", "creator").get(pk=task.pk)
        add_history(task, actor, HistoryEvent.CREATED, new=task.status, new_status=task.status)
        if assignee:
            add_history(task, actor, HistoryEvent.ASSIGNED, "assignee", None, user_ref(assignee))
        member_rows = []
        for u in co:
            member_rows.append(TaskMember(task=task, user=u, role=MemberRole.CO_ASSIGNEE, added_by=actor))
        seen = set()
        for u in watchers:
            if u.pk in seen:
                continue
            seen.add(u.pk)
            member_rows.append(TaskMember(task=task, user=u, role=MemberRole.WATCHER, added_by=actor))
        TaskMember.objects.bulk_create(member_rows)
        for m in member_rows:
            add_history(task, actor, HistoryEvent.MEMBER_ADDED, m.role, None, user_ref(m.user))
        if docs:
            from apps.documents.models import DocumentTaskLink

            for d in docs:
                DocumentTaskLink.objects.create(document=d, task=task, linked_by=actor)
                add_history(
                    task,
                    actor,
                    HistoryEvent.DOCUMENT_LINKED,
                    "document",
                    None,
                    {"id": str(d.pk), "title": d.title},
                )
        audit.log("task.created", task, actor, {"title": task.title, "status": task.status})
        payload = task_payload(task)
        if assignee:
            notify(
                [assignee],
                "task_assigned",
                f"Вам назначена задача {label(task)}",
                task.title,
                payload,
                actor=actor,
            )
        if co:
            notify(
                co,
                "task_assigned",
                f"Вы соисполнитель задачи {label(task)}",
                task.title,
                payload,
                actor=actor,
            )
        if assignee is None and not (dept.head_id and dept.head_id == actor.pk):
            notify(
                department_managers_for_notify(dept),
                "request_received",
                f"Новая задача {label(task)} без исполнителя",
                f"{actor.full_name}: {task.title}",
                payload,
                actor=actor,
            )
        events.publish(task, "created")
        platform_events.publish(
            "task.created",
            {"task_id": str(task.pk), "department_id": str(dept.pk), "creator_id": str(actor.pk)},
            aggregate_type="task",
            aggregate_id=task.pk,
        )
    return task


# ---------------------------------------------------------------- update
UPDATABLE = (
    "title",
    "description",
    "priority",
    "deadline",
    "complexity",
    "requires_review",
    "reviewer_id",
    "department_id",
)


def update_task(actor, task_id, data):
    with transaction.atomic():
        task = lock_task(task_id)
        ctx, rel = _rel(task, actor)
        if not (rel.manager or (rel.creator and task.status == S.NEW)):
            raise permission_denied()
        if task.status in TERMINAL:
            raise conflict("Задачу в этом статусе изменить нельзя.")
        expected = data.get("expected_updated_at")
        if expected is not None and expected != task.updated_at:
            raise ApiError(
                409, "stale_data", "Задачу изменили. Обновите данные.", {"updated_at": [iso(task.updated_at)]}
            )
        if rel.assignee and ("requires_review" in data or "reviewer_id" in data):
            raise permission_denied("Исполнитель не может менять настройки проверки своей задачи.")
        now = timezone.now()
        changes = []  # (event, field, old, new, reason)
        errors = {}
        for f in ("title", "description", "priority", "complexity"):
            if f in data and data[f] != getattr(task, f):
                changes.append((HistoryEvent.UPDATED, f, getattr(task, f), data[f], ""))
                setattr(task, f, data[f])
        if "deadline" in data and data["deadline"] != task.deadline:
            new_dl = data["deadline"]
            if new_dl is None and task.status not in (S.NEW, S.REJECTED, S.CANCELLED):
                errors["deadline"] = ["Для этого статуса дедлайн обязателен."]
            elif new_dl is not None and new_dl <= now:
                errors["deadline"] = ["Дедлайн не может быть в прошлом."]
            reason = (data.get("deadline_change_reason") or "").strip()
            if task.deadline is not None and not reason:
                errors["deadline_change_reason"] = ["Укажите причину изменения дедлайна."]
            if not errors:
                changes.append(
                    (HistoryEvent.DEADLINE_CHANGED, "deadline", iso(task.deadline), iso(new_dl), reason)
                )
                task.deadline = new_dl
                _set_remind(task)
        if "requires_review" in data and data["requires_review"] != task.requires_review:
            changes.append(
                (HistoryEvent.UPDATED, "requires_review", task.requires_review, data["requires_review"], "")
            )
            task.requires_review = data["requires_review"]
        if "reviewer_id" in data:
            new_rev = _active_user(data["reviewer_id"], "reviewer_id") if data["reviewer_id"] else None
            if (new_rev.pk if new_rev else None) != task.reviewer_id:
                changes.append(
                    (HistoryEvent.UPDATED, "reviewer", user_ref(task.reviewer), user_ref(new_rev), "")
                )
                task.reviewer = new_rev
        if task.requires_review and task.reviewer_id and task.reviewer_id == task.assignee_id:
            errors["reviewer_id"] = ["Проверяющий не может совпадать с исполнителем."]
        if "department_id" in data and data["department_id"] != task.department_id:
            new_dept = Department.objects.filter(pk=data["department_id"], is_active=True).first()
            if new_dept is None:
                errors["department_id"] = ["Отдел не найден."]
            elif not (rel.manager and new_dept.pk in ctx.managed) or task.status != S.NEW:
                raise permission_denied(
                    "Сменить отдел может менеджер обоих отделов, пока задача в статусе «Новая»."
                )
            elif task.assignee_id and getattr(task.assignee.profile, "department_id", None) != new_dept.pk:
                errors["department_id"] = ["Исполнитель не из нового отдела."]
            else:
                old_dept = task.department
                changes.append(
                    (
                        HistoryEvent.UPDATED,
                        "department",
                        {"id": str(old_dept.pk), "title": old_dept.name},
                        {"id": str(new_dept.pk), "title": new_dept.name},
                        "",
                    )
                )
                task.department = new_dept
        if errors:
            raise validation_error(errors)
        if not changes:
            return task
        old_dept_id = Task.objects.filter(pk=task.pk).values_list("department_id", flat=True).first()
        task.save()
        for ev, field, old, new, reason in changes:
            add_history(task, actor, ev, field, old, new, reason)
        audit.log("task.updated", task, actor, {c[1]: [c[2], c[3]] for c in changes})
        deadline_change = next((c for c in changes if c[0] == HistoryEvent.DEADLINE_CHANGED), None)
        if deadline_change:
            targets = [u for u in ([task.assignee] if task.assignee else []) + _members(task, "co_assignee")]
            notify(
                targets,
                "task_deadline_changed",
                f"Изменён срок задачи {label(task)}",
                f"Новый срок: {deadline_change[3]}. Причина: {deadline_change[4]}",
                task_payload(task),
                actor=actor,
            )
        events.publish(
            task, "updated", extra_depts=[old_dept_id] if old_dept_id != task.department_id else ()
        )
    return task


# ---------------------------------------------------------------- delete
def delete_task(actor, task_id):
    with transaction.atomic():
        task = lock_task(task_id)
        _, rel = _rel(task, actor)
        if not rel.manager:
            raise permission_denied()
        task.soft_delete(actor)
        audit.log("task.deleted", task, actor, {"title": task.title})
        events.publish(task, "deleted")


# ---------------------------------------------------------------- assign
def assign_task(actor, task_id, data):
    with transaction.atomic():
        task = lock_task(task_id)
        ctx, rel = _rel(task, actor)
        if not rel.manager:
            raise permission_denied()
        _check_expected_status(task, data.get("expected_status"))
        if task.status not in ASSIGN_STATUSES:
            raise _invalid_transition(
                task, rel, "assign", f"Из статуса «{task.get_status_display()}» назначение недоступно."
            )
        assignee = _active_user(data["assignee_id"], "assignee_id")
        if getattr(assignee.profile, "department_id", None) != task.department_id:
            raise validation_error({"assignee_id": ["Исполнитель должен быть сотрудником отдела задачи."]})
        errors = {}
        now = timezone.now()
        new_deadline = data.get("deadline") or task.deadline
        deadline_changed = bool(data.get("deadline")) and data["deadline"] != task.deadline
        if new_deadline is None:
            errors["deadline"] = ["Укажите дедлайн."]
        elif data.get("deadline") and new_deadline <= now:
            errors["deadline"] = ["Дедлайн не может быть в прошлом."]
        reason = (data.get("deadline_change_reason") or "").strip()
        if deadline_changed and task.deadline is not None and not reason:
            errors["deadline_change_reason"] = ["Укажите причину изменения дедлайна."]
        co_ids = data.get("co_assignee_ids")
        co_users = None
        if co_ids is not None:
            co_users = _active_users(co_ids, "co_assignee_ids")
            if any(u.pk == assignee.pk for u in co_users):
                errors["co_assignee_ids"] = ["Исполнитель не может быть соисполнителем."]
        if task.requires_review and task.reviewer_id == assignee.pk:
            errors["assignee_id"] = ["Проверяющий не может быть исполнителем задачи с проверкой."]
        if errors:
            raise validation_error(errors)
        old_assignee = task.assignee
        task.assignee = assignee
        if task.status == S.NEW:
            task.status = S.ASSIGNED
            add_history(
                task, actor, HistoryEvent.STATUS_CHANGED, "status", S.NEW, S.ASSIGNED, new_status=S.ASSIGNED
            )
        if task.first_assigned_at is None:
            task.first_assigned_at = now
        if deadline_changed or task.deadline is None:
            old_dl = task.deadline
            task.deadline = new_deadline
            _set_remind(task)
            if old_dl is not None:
                add_history(
                    task,
                    actor,
                    HistoryEvent.DEADLINE_CHANGED,
                    "deadline",
                    iso(old_dl),
                    iso(new_deadline),
                    reason,
                )
        task.save()
        add_history(
            task,
            actor,
            HistoryEvent.ASSIGNED,
            "assignee",
            user_ref(old_assignee),
            user_ref(assignee),
            reason=data.get("comment") or "",
        )
        newly_co = []
        if co_users is not None:
            existing = {m.user_id: m for m in task.members.all() if m.role == "co_assignee"}
            wanted = {u.pk: u for u in co_users}
            for uid, m in existing.items():
                if uid not in wanted:
                    m.delete()
                    add_history(
                        task, actor, HistoryEvent.MEMBER_REMOVED, "co_assignee", user_ref(m.user), None
                    )
            for uid, u in wanted.items():
                if uid not in existing:
                    TaskMember.objects.create(task=task, user=u, role="co_assignee", added_by=actor)
                    add_history(task, actor, HistoryEvent.MEMBER_ADDED, "co_assignee", None, user_ref(u))
                    newly_co.append(u)
        audit.log(
            "task.assigned",
            task,
            actor,
            {"assignee": [str(old_assignee.pk) if old_assignee else None, str(assignee.pk)]},
        )
        payload = task_payload(task)
        if old_assignee is None or old_assignee.pk != assignee.pk:
            notify(
                [assignee],
                "task_assigned",
                f"Вам назначена задача {label(task)}",
                task.title,
                payload,
                actor=actor,
            )
            if old_assignee:
                notify(
                    [old_assignee],
                    "task_unassigned",
                    f"Вы больше не исполнитель задачи {label(task)}",
                    task.title,
                    payload,
                    actor=actor,
                )
        if newly_co:
            notify(
                newly_co,
                "task_assigned",
                f"Вы соисполнитель задачи {label(task)}",
                task.title,
                payload,
                actor=actor,
            )
        if deadline_changed and old_assignee and old_assignee.pk == assignee.pk:
            notify(
                [assignee],
                "task_deadline_changed",
                f"Изменён срок задачи {label(task)}",
                task.title,
                payload,
                actor=actor,
            )
        events.publish(task, "assigned")
    return Task.objects.get(pk=task.pk)


# ---------------------------------------------------------------- transition
def _record_overdue_if_needed(task, now, actor):
    """Синхронная фиксация просрочки (ARCHITECTURE §6.4)."""
    if not task.deadline or now <= task.deadline:
        return
    if TaskReminder.objects.filter(
        task=task, kind=ReminderKind.OVERDUE, deadline_snapshot=task.deadline
    ).exists():
        return
    TaskReminder.objects.create(task=task, kind=ReminderKind.OVERDUE, deadline_snapshot=task.deadline)
    add_history(
        task,
        None,
        HistoryEvent.OVERDUE,
        "deadline",
        None,
        iso(task.deadline),
        context={
            "assignee_id": str(task.assignee_id) if task.assignee_id else None,
            "deadline": iso(task.deadline),
        },
        occurred_at=task.deadline,
    )
    if task.first_overdue_at is None:
        task.first_overdue_at = task.deadline


def transition(task, action, actor, *, reason="", comment="", quality_score=None, expected_status=None):
    spec = TRANSITIONS.get(action)
    if spec is None:
        raise validation_error({"action": ["Неизвестное действие."]})
    reason = (reason or "").strip()
    comment = (comment or "").strip()
    with transaction.atomic():
        t = lock_task(task)
        ctx, rel = _rel(t, actor)
        _check_expected_status(t, expected_status)
        if t.status not in spec.from_statuses:
            raise _invalid_transition(
                t, rel, action, f"Из статуса «{t.get_status_display()}» действие недоступно."
            )
        if not spec.condition(t):
            raise _invalid_transition(
                t, rel, action, "Задача требует проверки: сначала передайте её на проверку."
            )
        if not spec.policy(t, rel):
            raise permission_denied()
        if spec.requires_reason and not reason:
            raise validation_error({"reason": ["Укажите причину."]})
        if quality_score is not None and not spec.accepts_quality_score:
            raise validation_error({"quality_score": ["Оценка качества указывается только при утверждении."]})
        now = timezone.now()
        old_status = t.status
        new_status = spec.to(t)
        t.status = new_status
        if action == "start":
            t.started_at = now
        elif action == "submit":
            t.submitted_at = now
        elif action in ("complete", "approve"):
            t.completed_at = now
            if action == "approve" and quality_score is not None:
                t.quality_score = quality_score
        elif action == "pause":
            t.status_before_pause = old_status
        elif action == "resume":
            t.status_before_pause = None
        elif action == "reopen" and old_status == S.DONE:
            t.completed_at = None
            t.quality_score = None
        if action in ("submit", "complete", "approve"):
            _record_overdue_if_needed(t, now, actor)
        t.save()
        context = None
        if new_status == S.DONE:
            context = {
                "assignee_id": str(t.assignee_id) if t.assignee_id else None,
                "deadline": iso(t.deadline),
                "complexity": t.complexity,
                "quality_score": t.quality_score,
                "on_time": t.deadline is None or now <= t.deadline,
            }
        add_history(
            t,
            actor,
            HistoryEvent.STATUS_CHANGED,
            "status",
            old_status,
            new_status,
            reason=reason or comment,
            new_status=new_status,
            context=context,
            occurred_at=now,
        )
        audit.log("task.status_changed", t, actor, {"status": [old_status, new_status], "action": action})
        payload = task_payload(t)
        if action == "submit":
            if t.reviewer and t.reviewer.is_active:
                targets = [t.reviewer]
            else:
                targets = [u for u in department_managers_for_notify(t.department) if u.pk != t.assignee_id]
            notify(
                targets,
                "task_review_requested",
                f"Задача {label(t)} отправлена на проверку",
                f"{actor.full_name} передал результат по задаче «{t.title}»",
                payload,
                actor=actor,
            )
        elif action == "return":
            notify(
                [t.assignee] if t.assignee else [],
                "task_returned",
                f"Задача {label(t)} возвращена на доработку",
                reason,
                payload,
                actor=actor,
            )
        elif action in ("approve", "reject", "cancel", "pause", "resume", "reopen"):
            targets = _participants_for_status(t)
            notify(
                targets,
                "task_status_changed",
                f"Задача {label(t)}: статус «{t.get_status_display()}»",
                reason or comment,
                payload,
                actor=actor,
            )
        events.publish(t, "status_changed")
    return Task.objects.get(pk=t.pk)


def _participants_for_status(t):
    users = {}
    for u in [t.assignee, t.creator] + _members(t, "watcher"):
        if u:
            users[u.pk] = u
    return list(users.values())


# ---------------------------------------------------------------- comments
def add_comment(actor, task_id, body):
    with transaction.atomic():
        task = lock_task(task_id)
        ctx, rel = _rel(task, actor)
        from .permissions import task_permissions

        if not task_permissions(task, actor, ctx, rel)["can_comment"]:
            raise permission_denied()
        comment = TaskComment.objects.create(task=task, author=actor, body=body)
        notify(
            _participants(task),
            "task_comment",
            f"Новый комментарий к задаче {label(task)}",
            f"{actor.full_name}: {body[:200]}",
            task_payload(task, comment_id=str(comment.pk)),
            actor=actor,
        )
        events.publish(task, "comment")
    return comment


def delete_comment(actor, task_id, comment_id):
    with transaction.atomic():
        task = lock_task(task_id)
        _, rel = _rel(task, actor)
        comment = TaskComment.objects.filter(pk=comment_id, task=task).first()
        if comment is None:
            raise not_found()
        if comment.author_id != actor.pk and not rel.manager:
            raise permission_denied()
        comment.soft_delete(actor)
        add_history(task, actor, HistoryEvent.COMMENT_DELETED, "comment", {"id": str(comment.pk)}, None)
        events.publish(task, "comment")


# ---------------------------------------------------------------- attachments
def add_attachment(actor, task_id, *, attachment_id, storage_key, info):
    with transaction.atomic():
        task = lock_task(task_id)
        ctx, rel = _rel(task, actor)
        from .permissions import task_permissions

        perms = task_permissions(task, actor, ctx, rel)
        if task.status in TERMINAL:
            raise conflict("В этом статусе добавлять вложения нельзя.")
        if not perms["can_attach"]:
            raise permission_denied()
        att = TaskAttachment.objects.create(
            id=attachment_id,
            task=task,
            uploaded_by=actor,
            storage_key=storage_key,
            original_filename=info.filename,
            mime_type=info.mime,
            size=info.size,
            sha256=info.sha256,
        )
        add_history(
            task,
            actor,
            HistoryEvent.ATTACHMENT_ADDED,
            "attachment",
            None,
            {"id": str(att.pk), "title": att.original_filename},
        )
        events.publish(task, "attachment")
    return att


def check_can_attach(actor, task_id):
    """Предварительная проверка до записи файла в S3 (без блокировки)."""
    task = Task.objects.select_related("department").prefetch_related("members").filter(pk=task_id).first()
    if task is None:
        raise not_found()
    ctx, rel = _rel(task, actor)
    from .permissions import task_permissions

    if task.status in TERMINAL:
        raise conflict("В этом статусе добавлять вложения нельзя.")
    if not task_permissions(task, actor, ctx, rel)["can_attach"]:
        raise permission_denied()


def delete_attachment(actor, task_id, attachment_id):
    with transaction.atomic():
        task = lock_task(task_id)
        _, rel = _rel(task, actor)
        att = TaskAttachment.objects.filter(pk=attachment_id, task=task).first()
        if att is None:
            raise not_found()
        if att.uploaded_by_id != actor.pk and not rel.manager:
            raise permission_denied()
        att.soft_delete(actor)
        add_history(
            task,
            actor,
            HistoryEvent.ATTACHMENT_REMOVED,
            "attachment",
            {"id": str(att.pk), "title": att.original_filename},
            None,
        )
        events.publish(task, "attachment")


# ---------------------------------------------------------------- watchers
def add_watchers(actor, task_id, user_ids):
    with transaction.atomic():
        task = lock_task(task_id)
        _, rel = _rel(task, actor)
        only_self = set(user_ids) == {actor.pk}
        if not (rel.manager or rel.creator or only_self):
            raise permission_denied()
        users = _active_users(user_ids, "user_ids")
        existing = {m.user_id for m in task.members.all() if m.role == "watcher"}
        changed = False
        for u in users:
            if u.pk in existing:
                continue
            TaskMember.objects.create(task=task, user=u, role="watcher", added_by=actor)
            add_history(task, actor, HistoryEvent.MEMBER_ADDED, "watcher", None, user_ref(u))
            changed = True
        if changed:
            events.publish(task, "members")
        watchers = [
            m.user
            for m in TaskMember.objects.filter(task=task, role="watcher").select_related(
                "user__profile__department"
            )
        ]
    return watchers


def remove_watcher(actor, task_id, user_id):
    with transaction.atomic():
        task = lock_task(task_id)
        _, rel = _rel(task, actor)
        if not (rel.manager or rel.creator or user_id == actor.pk):
            raise permission_denied()
        m = (
            TaskMember.objects.select_related("user")
            .filter(task=task, user_id=user_id, role="watcher")
            .first()
        )
        if m is None:
            raise not_found()
        u = m.user
        m.delete()
        add_history(task, actor, HistoryEvent.MEMBER_REMOVED, "watcher", user_ref(u), None)
        events.publish(task, "members")


# ---------------------------------------------------------------- documents
def link_document(actor, task_id, document_id):
    from apps.documents.access import editable_documents
    from apps.documents.models import DocumentTaskLink

    with transaction.atomic():
        task = lock_task(task_id)
        ctx, rel = _rel(task, actor)
        from .permissions import task_permissions

        if not task_permissions(task, actor, ctx, rel)["can_link_documents"]:
            raise permission_denied()
        docs = editable_documents(actor, [document_id], strict=False)
        if not docs:
            raise not_found()
        doc = docs[0]
        try:
            with transaction.atomic():
                DocumentTaskLink.objects.create(document=doc, task=task, linked_by=actor)
        except IntegrityError:
            raise validation_error({"document_id": ["Документ уже привязан к задаче."]})
        add_history(
            task,
            actor,
            HistoryEvent.DOCUMENT_LINKED,
            "document",
            None,
            {"id": str(doc.pk), "title": doc.title},
        )
        events.publish(task, "documents")
    return task


def unlink_document(actor, task_id, document_id):
    from apps.documents.access import editable_documents
    from apps.documents.models import DocumentTaskLink

    with transaction.atomic():
        task = lock_task(task_id)
        ctx, rel = _rel(task, actor)
        from .permissions import task_permissions

        if not task_permissions(task, actor, ctx, rel)["can_link_documents"]:
            raise permission_denied()
        docs = editable_documents(actor, [document_id], strict=False)
        if not docs:
            raise not_found()
        link = DocumentTaskLink.objects.filter(task=task, document=docs[0]).first()
        if link is None:
            raise not_found()
        link.delete()
        add_history(
            task,
            actor,
            HistoryEvent.DOCUMENT_UNLINKED,
            "document",
            {"id": str(docs[0].pk), "title": docs[0].title},
            None,
        )
        events.publish(task, "documents")


__all__ = ["dt", "is_applicable", "user_short"]
