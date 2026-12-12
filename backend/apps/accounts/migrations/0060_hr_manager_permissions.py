"""Роль hr_manager и разрешения кадров. Для существующих разрешений новая роль добавляется явно:
sync_catalog выдаёт матрицу только вновь созданным разрешениям."""

from django.db import migrations

from apps.accounts.catalog import DEFAULT_MATRIX, HR_MANAGER
from apps.accounts.catalog_sync import sync_catalog


def forwards(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Permission = apps.get_model("accounts", "Permission")
    sync_catalog(Role, Permission)
    role = Role.objects.get(code=HR_MANAGER)
    codes = [c for c, roles in DEFAULT_MATRIX.items() if HR_MANAGER in roles]
    role.permissions.add(*Permission.objects.filter(codename__in=codes))


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0041_education_scope_marker"),
        ("accounts", "0051_enrollment_create_permission"),
    ]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
