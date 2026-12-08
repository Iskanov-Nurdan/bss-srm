"""WS-подсказки задач: task.changed и dashboard.invalidate. Вызываются через transaction.on_commit."""

from django.db import transaction

from apps.notifications import ws
from apps.reports import dashboard_cache


def participant_ids(task_id):
    from .models import Task, TaskMember

    t = Task.all_objects.filter(pk=task_id).values("creator_id", "assignee_id", "reviewer_id").first()
    ids = set()
    if t:
        ids.update(i for i in t.values() if i)
    ids.update(TaskMember.objects.filter(task_id=task_id).values_list("user_id", flat=True))
    return ids


def _send(task_id, department_id, change, extra_depts=()):
    users = participant_ids(task_id)
    data = {"task_id": str(task_id), "department_id": str(department_id), "change": change}
    ws.send_to_department(department_id, "task.changed", data)
    for uid in users:
        ws.send_to_user(uid, "task.changed", data)
    depts = {department_id, *extra_depts}
    dashboard_cache.bump(depts)
    for d in depts:
        ws.send_to_department(d, "dashboard.invalidate", {"department_ids": [str(x) for x in depts]})


def publish(task, change, extra_depts=()):
    """Регистрирует отправку после коммита; получатели вычисляются в момент отправки."""
    task_id, dept_id = task.pk, task.department_id
    transaction.on_commit(lambda: _send(task_id, dept_id, change, extra_depts))
