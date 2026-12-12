"""SEC-03: QR выдаётся только киоску точки, поэтому право checkpoints.display больше ничего не открывает."""

from django.db import migrations


def forwards(apps, schema_editor):
    apps.get_model("accounts", "Permission").objects.filter(codename="checkpoints.display").delete()


def backwards(apps, schema_editor):
    perm, _ = apps.get_model("accounts", "Permission").objects.get_or_create(
        codename="checkpoints.display",
        defaults={"name": "Показ QR у входа", "description": "Экран с QR-кодом для отметки"},
    )
    roles = apps.get_model("accounts", "Role").objects.filter(
        code__in=["super_admin", "director", "deputy_director", "department_head"]
    )
    for role in roles:
        role.permissions.add(perm)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0012_education_roles_permissions")]
    operations = [migrations.RunPython(forwards, backwards)]
