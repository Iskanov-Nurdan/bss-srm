"""Перечисления AuditAction и AuditObjectType (контракт §0.7)."""

OBJECT_TYPES = [
    "user",
    "role",
    "department",
    "organization",
    "task",
    "document",
    "category",
    "report",
    "auth",
    "company",
    "branch",
    "checkpoint",
    "schedule",
    "shift",
    "attendance",
    "timesheet",
    "overtime",
    "swap",
    "absence",
    "person",
]

ACTIONS = [
    "auth.login", "auth.login_failed", "auth.logout", "auth.password_changed", "auth.password_reset_by_admin",
    "user.created", "user.updated", "user.role_changed", "user.scope_changed", "user.assignment_added", "user.assignment_removed",
    "person.created", "person.updated", "person.archived", "person.merged", "user.deactivated", "user.activated",
    "role.permissions_changed", "department.created", "department.updated", "org.updated", "holidays.updated",
    "task.created", "task.updated", "task.assigned", "task.status_changed", "task.deleted",
    "task.attachment_downloaded",
    "document.created", "document.version_uploaded", "document.updated", "document.confidentiality_changed",
    "document.viewed", "document.downloaded", "document.access_changed", "document.archived",
    "document.unarchived", "document.deleted",
    "category.created", "category.updated", "category.access_changed",
    "report.exported",
    "company.created", "company.updated", "branch.created", "branch.updated",
    "checkpoint.created", "checkpoint.updated", "checkpoint.secret_rotated",
    "schedule.created", "schedule.updated", "schedule.assigned", "schedule.unassigned",
    "shift.created", "shift.updated", "shift.cancelled", "shift.generated", "shift.imported", "shift.exported",
    "attendance.manual_mark", "timesheet.adjusted", "timesheet.period_closed", "timesheet.period_reopened",
    "timesheet.exported",
    "overtime.decided", "swap.decided",
    "absence.created", "absence.decided", "absence.cancelled", "absence.balance_updated",
]  # fmt: skip

_PREFIX_TYPE = {
    "auth": "auth",
    "user": "user",
    "role": "role",
    "department": "department",
    "org": "organization",
    "holidays": "organization",
    "task": "task",
    "document": "document",
    "category": "category",
    "report": "report",
    "company": "company",
    "branch": "branch",
    "checkpoint": "checkpoint",
    "schedule": "schedule",
    "shift": "shift",
    "attendance": "attendance",
    "timesheet": "timesheet",
    "overtime": "overtime",
    "swap": "swap",
    "absence": "absence",
}


def object_type_for(action):
    return _PREFIX_TYPE[action.split(".")[0]]
