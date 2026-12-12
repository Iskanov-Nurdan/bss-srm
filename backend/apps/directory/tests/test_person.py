import pytest
from django.db import IntegrityError, transaction

from apps.accounts.models import AccountType, User
from apps.directory.models import Person

pytestmark = pytest.mark.django_db


def _portal_twin(user):
    return User.objects.create_user(
        email="twin@example.com",
        password="Str0ng-Pass-123",
        role="observer",
        first_name=user.first_name,
        last_name=user.last_name,
        person=user.person,
        account_type=AccountType.PORTAL,
    )


def test_every_user_gets_a_person(world):
    user = world.emp_it
    assert (user.person.last_name, user.person.first_name) == (user.last_name, user.first_name)
    assert Person.objects.count() == User.objects.count()


def test_rename_updates_person_and_second_account(world):
    twin = _portal_twin(world.emp_it)
    world.emp_it.last_name = "Новая"
    world.emp_it.save()
    world.emp_it.person.refresh_from_db()
    twin.refresh_from_db()
    assert world.emp_it.person.last_name == "Новая" == twin.last_name


def test_unrelated_update_does_not_touch_person(world):
    before = world.emp_it.person.updated_at
    world.emp_it.save(update_fields=["last_login"])
    world.emp_it.person.refresh_from_db()
    assert world.emp_it.person.updated_at == before


def test_one_account_per_type(world):
    _portal_twin(world.emp_it)
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(
            email="third@example.com",
            password="Str0ng-Pass-123",
            first_name="А",
            last_name="Б",
            person=world.emp_it.person,
        )
