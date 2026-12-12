"""Роли education_manager и operator, разрешения обучения. Для разрешений справочника лиц, созданных
в 0011, новые роли добавляются явно: sync_catalog выдаёт матрицу только вновь созданным разрешениям."""

from django.db import migrations

from apps.accounts.catalog_sync import sync_catalog

IDENTITY = {
    "platform.identity.view": ["education_manager", "operator"],
    "platform.identity.create": ["education_manager", "operator"],
    "platform.identity.update": ["education_manager"],
}


def forwards(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Permission = apps.get_model("accounts", "Permission")
    sync_catalog(Role, Permission)
    for codename, role_codes in IDENTITY.items():
        perm = Permission.objects.get(codename=codename)
        for role in Role.objects.filter(code__in=role_codes):
            role.permissions.add(perm)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0011_seed_identity_permissions")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
