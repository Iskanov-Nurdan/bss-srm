"""Роли teacher и curator, разрешения преподавателей, представителей, аудиторий, расписания, занятий,
посещаемости и оценок. Для уже существующих разрешений новые роли добавляются явно."""

from django.db import migrations

from apps.accounts.catalog_sync import sync_catalog

EXISTING = {
    "education.students.view": ["teacher", "curator"],
    "education.courses.view": ["teacher", "curator"],
    "education.groups.view": ["teacher", "curator"],
    "education.enrollments.view": ["teacher", "curator"],
}


def forwards(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Permission = apps.get_model("accounts", "Permission")
    sync_catalog(Role, Permission)
    for codename, role_codes in EXISTING.items():
        perm = Permission.objects.get(codename=codename)
        for role in Role.objects.filter(code__in=role_codes):
            role.permissions.add(perm)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0051_enrollment_create_permission")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
