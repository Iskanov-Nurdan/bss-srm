from django.db import migrations

from apps.accounts.catalog_sync import sync_catalog


def forwards(apps, schema_editor):
    # новое разрешение absences.approve получает матрицу по умолчанию (WORKFORCE §3.7)
    sync_catalog(apps.get_model("accounts", "Role"), apps.get_model("accounts", "Permission"))


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_seed_workforce_permissions")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
