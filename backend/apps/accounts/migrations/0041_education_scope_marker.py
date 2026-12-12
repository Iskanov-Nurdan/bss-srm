"""Маркер `education.scope.all_groups`: роли с ним видят в своём филиале все группы, остальные - только свои."""

from django.db import migrations

from apps.accounts.catalog_sync import sync_catalog


def forwards(apps, schema_editor):
    sync_catalog(apps.get_model("accounts", "Role"), apps.get_model("accounts", "Permission"))


class Migration(migrations.Migration):
    dependencies = [("accounts", "0040_education_teaching_roles")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
