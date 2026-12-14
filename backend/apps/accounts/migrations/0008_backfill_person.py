"""Каждой существующей учётке - своя запись Person. Дубли объединяются позже вручную."""

from django.db import migrations


def forwards(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Person = apps.get_model("directory", "Person")
    for user in User.objects.filter(person__isnull=True).iterator():
        person = Person.objects.create(
            last_name=user.last_name, first_name=user.first_name, middle_name=user.middle_name
        )
        User.objects.filter(pk=user.pk).update(person=person)


def backwards(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Person = apps.get_model("directory", "Person")
    ids = list(User.objects.exclude(person=None).values_list("person_id", flat=True))
    User.objects.update(person=None)
    Person.objects.filter(pk__in=ids).delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0007_user_person")]
    operations = [migrations.RunPython(forwards, backwards)]
