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
]

ACTIONS = [
    "auth.login", "auth.login_failed", "auth.logout", "auth.password_changed", "auth.password_reset_by_admin",
    "user.created", "user.updated", "user.role_changed", "user.scope_changed", "user.deactivated", "user.activated",
    "role.permissions_changed", "department.created", "department.updated", "org.updated", "holidays.updated",
    "task.created", "task.updated", "task.assigned", "task.status_changed", "task.deleted",
    "task.attachment_downloaded",
    "document.created", "document.version_uploaded", "document.updated", "document.confidentiality_changed",
    "document.viewed", "document.downloaded", "document.access_changed", "document.archived",
    "document.unarchived", "document.deleted",
    "category.created", "category.updated", "category.access_changed",
    "report.exported",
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
}


def object_type_for(action):
    return _PREFIX_TYPE[action.split(".")[0]]
