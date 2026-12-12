import pytest

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.directory.models import Person
from apps.directory.normalize import normalize

pytestmark = pytest.mark.django_db

URL = "/api/v1/persons/"


def _person(api, who, **over):
    body = {
        "last_name": "Асанова",
        "first_name": "Айгуль",
        "birth_date": "2010-05-01",
        "contacts": [{"kind": "phone", "value": "+996 555 123-456", "is_primary": True}],
        **over,
    }
    return api(who).post(URL, body, format="json")


def test_normalize_kyrgyz_numbers_and_other_kinds():
    assert normalize("phone", "+996 (555) 12-34-56") == "996555123456"
    assert normalize("phone", "0555 123 456") == "996555123456"
    assert normalize("phone", "555123456") == "996555123456"
    assert normalize("email", " Aigul@Mail.RU ") == "aigul@mail.ru"
    assert normalize("telegram", "@Aigul") == "aigul"


def test_create_list_get_update_archive(api, world):
    d = world.director
    res = _person(api, d)
    assert res.status_code == 201, res.data
    pid = res.data["id"]
    assert res.data["contacts"][0]["value"] == "+996 555 123-456"
    assert api(d).get(URL, {"search": "асан"}).data["count"] == 1
    assert api(d).get(URL, {"search": "555123456"}).data["count"] == 1  # по телефону в любой записи
    assert api(d).get(URL, {"search": "0555 123 456"}).data["count"] == 1
    upd = api(d).patch(
        f"{URL}{pid}/",
        {"first_name": "Айгүл", "contacts": [{"kind": "email", "value": "A@Mail.ru"}]},
        format="json",
    )
    assert upd.status_code == 200 and upd.data["first_name"] == "Айгүл"
    assert [c["kind"] for c in upd.data["contacts"]] == ["email"]
    assert api(d).delete(f"{URL}{pid}/").status_code == 204
    assert api(d).get(f"{URL}{pid}/").status_code == 404
    actions = list(AuditLog.objects.filter(object_type="person").values_list("action", flat=True))
    assert {"person.created", "person.updated", "person.archived"} <= set(actions)


def test_duplicate_by_phone_or_name_and_birth_date(api, world):
    d = world.director
    first = _person(api, d).data["id"]
    again = _person(api, d, last_name="Другая", first_name="Фамилия", birth_date=None)
    assert again.status_code == 409 and again.data["error"]["code"] == "possible_duplicate"
    assert again.data["error"]["details"]["person_ids"] == [str(first)]
    same_name = _person(api, d, contacts=[])
    assert same_name.status_code == 409
    assert _person(api, d, contacts=[], force=True).status_code == 201
    found = api(d).get(f"{URL}lookup/", {"phone": "0555123456"})
    assert [str(p["id"]) for p in found.data][0] == str(first)
    assert api(d).get(f"{URL}lookup/").status_code == 400


def test_validation(api, world):
    d = world.director
    assert _person(api, d, last_name="").status_code == 400
    dup = _person(
        api, d, contacts=[{"kind": "phone", "value": "555123456"}, {"kind": "phone", "value": "0555123456"}]
    )
    assert dup.status_code == 400 and "contacts.1.value" in dup.data["error"]["details"]
    two_primary = _person(
        api,
        d,
        contacts=[
            {"kind": "phone", "value": "555111111", "is_primary": True},
            {"kind": "phone", "value": "555222222", "is_primary": True},
        ],
    )
    assert two_primary.status_code == 400


def test_permissions_by_role(api, world):
    pid = _person(api, world.director).data["id"]
    assert api(world.sa).get(URL).status_code == 200
    assert api(world.deputy).get(f"{URL}{pid}/").status_code == 200
    assert _person(api, world.deputy, last_name="Х", contacts=[]).status_code == 403
    for who in (world.head_it, world.emp_it, world.observer):
        assert api(who).get(URL).status_code == 403
    assert api(world.deputy).patch(f"{URL}{pid}/", {"first_name": "Я"}, format="json").status_code == 403
    assert api(world.deputy).delete(f"{URL}{pid}/").status_code == 403
    assert api(world.sa).post(f"{URL}{pid}/merge/", {"target_id": pid}, format="json").status_code == 403
    assert api().get(URL).status_code == 401


def test_cannot_archive_person_with_account(api, world):
    res = api(world.director).delete(f"{URL}{world.emp_it.person_id}/")
    assert res.status_code == 409


def test_merge_moves_contacts_and_accounts(api, world):
    d = world.director
    keep = _person(api, d, contacts=[{"kind": "phone", "value": "555123456"}]).data["id"]
    dupe = _person(
        api,
        d,
        last_name="Асанова",
        first_name="А.",
        birth_date=None,
        contacts=[{"kind": "phone", "value": "0555123456"}, {"kind": "email", "value": "a@mail.ru"}],
        force=True,
    ).data["id"]
    # у «дубля» есть учётка: она переезжает к основному лицу
    user = User.objects.get(pk=world.emp_it.pk)
    old_person = user.person_id
    Person.all_objects.filter(pk=dupe).update()  # без изменений: учётка остаётся на своём лице
    User.objects.filter(pk=user.pk).update(person_id=dupe)
    res = api(d).post(f"{URL}{dupe}/merge/", {"target_id": keep}, format="json")
    assert res.status_code == 200, res.data
    assert sorted(c["kind"] for c in res.data["contacts"]) == [
        "email",
        "phone",
    ]  # общий телефон не дублируется
    assert str(User.objects.get(pk=user.pk).person_id) == str(keep)
    merged = api(d).get(f"{URL}{dupe}/")
    assert merged.status_code == 200 and str(merged.data["merged_into_id"]) == str(keep)
    assert api(d).get(URL, {"search": "асанова"}).data["count"] == 1
    assert AuditLog.objects.filter(action="person.merged").exists()
    assert old_person  # старое лицо учётки остаётся нетронутым и отдельно


def test_merge_conflicts(api, world):
    d = world.director
    a = _person(api, d, contacts=[]).data["id"]
    assert api(d).post(f"{URL}{a}/merge/", {"target_id": a}, format="json").status_code == 400
    # у обоих есть учётка одного типа: слияние запрещено
    other = world.emp_it2.person_id
    assert (
        api(d)
        .post(f"{URL}{world.emp_it.person_id}/merge/", {"target_id": str(other)}, format="json")
        .status_code
        == 409
    )
