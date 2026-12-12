"""Зачисление отделено от отчисления: менеджер по продажам зачисляет, но не отчисляет.
Роли, которым уже выдано управление зачислениями, получают новое право, чтобы ничего не потерять."""

from django.db import migrations

from apps.accounts.catalog_sync import sync_catalog


def forwards(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Permission = apps.get_model("accounts", "Permission")
    sync_catalog(Role, Permission)
    create = Permission.objects.get(codename="education.enrollments.create")
    for role in Role.objects.filter(permissions__codename="education.enrollments.manage"):
        role.permissions.add(create)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0050_sales_role_permissions")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
