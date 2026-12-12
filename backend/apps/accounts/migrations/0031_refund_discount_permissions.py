"""Права возвратов и скидок. Главный бухгалтер согласует их через движок: права согласований уже существуют,
поэтому sync_catalog ему их не добавит - добавляем явно."""

from django.db import migrations

from apps.accounts.catalog_sync import sync_catalog


def forwards(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Permission = apps.get_model("accounts", "Permission")
    sync_catalog(Role, Permission)
    chief = Role.objects.get(code="chief_accountant")
    codes = ["management.approvals.view", "management.approvals.approve"]
    chief.permissions.add(*Permission.objects.filter(codename__in=codes))


class Migration(migrations.Migration):
    dependencies = [("accounts", "0041_education_scope_marker")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
