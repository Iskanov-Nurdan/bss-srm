"""Запись аудита. Пишется в той же транзакции, что и действие."""

from .actions import ACTIONS, object_type_for
from .middleware import current_request_context
from .models import AuditLog

SECRET_MARKERS = ("password", "token", "secret")


def mask_secrets(value):
    """Пароли и токены в аудит не попадают: заменяются на '***'."""
    if isinstance(value, dict):
        return {
            k: ("***" if any(m in str(k).lower() for m in SECRET_MARKERS) else mask_secrets(v))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [mask_secrets(v) for v in value]
    return value


def _json_safe(value):
    import datetime as dt
    import uuid

    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


def log(
    action,
    obj=None,
    actor=None,
    changes=None,
    *,
    target_user=None,
    is_confidential=False,
    object_type=None,
    object_id=None,
    object_repr=None,
):
    assert action in ACTIONS, f"unknown audit action {action}"
    ctx = current_request_context()
    if obj is not None:
        object_id = object_id or str(getattr(obj, "pk", ""))
        object_repr = object_repr or str(obj)
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        actor_email=getattr(actor, "email", "") or "",
        action=action,
        object_type=object_type or object_type_for(action),
        object_id=str(object_id) if object_id else None,
        object_repr=(object_repr or "")[:255],
        changes=_json_safe(mask_secrets(changes or {})),
        target_user=target_user,
        is_confidential=is_confidential,
        ip=ctx["ip"],
        user_agent=ctx["user_agent"],
    )
