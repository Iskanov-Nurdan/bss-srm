"""Представления вложенных объектов (UserShort, DepartmentShort и т.п.) - обычные функции, без N+1:
список должен быть загружен с select_related("profile__department")."""

from django.conf import settings


def _profile(user):
    try:
        return user.profile
    except Exception:  # noqa: BLE001 - нет профиля
        return None


def avatar_url(user):
    p = _profile(user)
    if p is None or not p.avatar_key:
        return None
    ts = int(p.avatar_updated_at.timestamp()) if p.avatar_updated_at else 0
    return f"/api/v1/users/{user.pk}/avatar/?v={ts}"


def dept_short(d):
    if d is None:
        return None
    return {"id": d.pk, "name": d.name, "code": d.code}


def user_department(user):
    p = _profile(user)
    return dept_short(p.department) if p and p.department_id else None


def user_short(u):
    if u is None:
        return None
    p = _profile(u)
    return {
        "id": u.pk,
        "full_name": u.full_name,
        "email": u.email,
        "avatar_url": avatar_url(u),
        "position": p.position if p else "",
        "department": user_department(u),
        "is_active": u.is_active,
    }


def org_payload(org):
    return {
        "id": org.pk,
        "name": org.name,
        "timezone": org.timezone,
        "working_days": list(org.working_days),
        "workday_start": org.workday_start.strftime("%H:%M"),
        "workday_end": org.workday_end.strftime("%H:%M"),
    }


def org_settings_payload(org):
    from apps.common.files import PREVIEWABLE_MIME, allowed_extensions

    data = org_payload(org)
    data.update(
        file_max_size_mb=settings.FILE_MAX_SIZE_MB,
        avatar_max_size_mb=settings.AVATAR_MAX_SIZE_MB,
        preview_max_size_mb=settings.PREVIEW_MAX_SIZE_MB,
        allowed_extensions=allowed_extensions(),
        previewable_mime_types=sorted(PREVIEWABLE_MIME),
    )
    return data
