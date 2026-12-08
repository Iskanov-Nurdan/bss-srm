from .models import TaskStatus
from .state_machine import ASSIGN_STATUSES, TERMINAL


def task_permissions(task, user, ctx, rel):
    terminal = task.status in TERMINAL
    can_edit = (rel.manager or (rel.creator and task.status == TaskStatus.NEW)) and not terminal
    observer = ctx.role_code == "observer"
    non_observer_participant = (rel.participant and not observer) or (observer and rel.watcher)
    return {
        "can_edit": bool(can_edit),
        "can_edit_review_settings": bool(can_edit and not rel.assignee),
        "can_assign": bool(rel.manager and task.status in ASSIGN_STATUSES),
        "can_delete": bool(rel.manager),
        "can_comment": bool(
            rel.participant if observer else (rel.participant or task.department_id in ctx.visible)
        ),
        "can_attach": bool((non_observer_participant or rel.manager) and not terminal),
        "can_manage_watchers": bool(rel.manager or rel.creator),
        "can_link_documents": bool(non_observer_participant or rel.manager),
    }
