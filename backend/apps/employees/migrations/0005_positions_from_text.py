"""Строки `EmployeeProfile.position` -> `Position` (должность отдела). Идемпотентно: берутся только профили
без `position_ref`, существующая должность подхватывается без учёта регистра и лишних пробелов."""

from collections import defaultdict

from django.db import migrations


def forwards(apps, schema_editor):
    EmployeeProfile = apps.get_model("employees", "EmployeeProfile")
    Position = apps.get_model("employees", "Position")
    groups = defaultdict(list)
    rows = (
        EmployeeProfile.objects.filter(position_ref__isnull=True)
        .exclude(position="")
        .exclude(user__account_type="portal")
        .order_by("pk")
        .values_list("pk", "department_id", "position", "user__is_active")
    )
    for pk, department_id, text, is_active in rows:
        title = " ".join(text.split())
        if title:
            groups[(department_id, title.casefold())].append((pk, title, is_active))
    existing = {
        (department_id, " ".join(title.split()).casefold()): pk
        for pk, department_id, title in Position.objects.filter(
            is_deleted=False, is_active=True, company__isnull=True
        ).values_list("pk", "department_id", "title")
    }
    for key, members in groups.items():
        position_id = existing.get(key)
        if position_id is None:
            title, department_id = members[0][1], key[0]
            # точное совпадение с неактивной должностью нарушило бы уникальность: такие профили не трогаем
            if Position.objects.filter(
                is_deleted=False, company__isnull=True, department_id=department_id, title=title
            ).exists():
                continue
            position_id = Position.objects.create(
                department_id=department_id,
                title=title,
                headcount=max(1, sum(active for _, _, active in members)),
            ).pk
        EmployeeProfile.objects.filter(pk__in=[m[0] for m in members]).update(position_ref_id=position_id)


class Migration(migrations.Migration):
    dependencies = [("employees", "0004_offboarding_approval"), ("accounts", "0060_hr_manager_permissions")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
