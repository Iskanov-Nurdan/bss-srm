from django.db import migrations

from apps.accounts.catalog_sync import sync_catalog


def forwards(apps, schema_editor):
    # "создать, если нет": новые разрешения рабочего времени получают матрицу по умолчанию (WORKFORCE §3.4)
    sync_catalog(apps.get_model("accounts", "Role"), apps.get_model("accounts", "Permission"))


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_seed_roles_permissions")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
