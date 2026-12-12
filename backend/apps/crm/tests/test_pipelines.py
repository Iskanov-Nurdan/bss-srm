import pytest

from apps.audit.models import AuditLog

from .conftest import STAGES, make_pipeline

pytestmark = pytest.mark.django_db
URL = "/api/v1/pipelines/"


def test_create_and_read(api, sales):
    r = make_pipeline(api, sales.director)
    assert r.status_code == 201, r.data
    st = r.data["stages"]
    assert [s["title"] for s in st] == ["Новая", "Переговоры", "Выиграна", "Проиграна"]
    assert [s["order"] for s in st] == [1, 2, 3, 4]
    assert st[2]["probability"] == 100 and st[3]["probability"] == 0
    assert r.data["stats"]["deals"] == 0 and r.data["stats"]["win_rate"] is None
    assert AuditLog.objects.filter(action="pipeline.created").count() == 1


def test_roles(api, sales):
    assert make_pipeline(api, sales.sm_a, sales.a).status_code == 403
    assert make_pipeline(api, sales.op_a, sales.a).status_code == 403
    assert api(sales.op_a).get(URL).status_code == 403
    pid = make_pipeline(api, sales.director, sales.a).data["id"]
    assert api(sales.sm_a).get(f"{URL}{pid}/").status_code == 200
    assert api(sales.sm_a).patch(f"{URL}{pid}/", {"title": "Новое"}, format="json").status_code == 200
    assert api(sales.sm_a).delete(f"{URL}{pid}/").status_code == 403


def test_scope(api, sales):
    org = make_pipeline(api, sales.director, title="Общая").data["id"]
    pa = make_pipeline(api, sales.director, sales.a, title="Бишкек").data["id"]
    pb = make_pipeline(api, sales.director, sales.b, title="Ош").data["id"]
    seen = {x["id"] for x in api(sales.sm_a).get(URL).data["results"]}
    assert seen == {org, pa}
    assert api(sales.sm_a).get(f"{URL}{pb}/").status_code == 404
    assert api(sales.sm_a).patch(f"{URL}{pb}/", {"title": "x"}, format="json").status_code == 404
    # общую воронку филиальный менеджер менять не может: он видит её, но права в организации у него нет
    assert api(sales.sm_a).patch(f"{URL}{org}/", {"title": "x"}, format="json").status_code == 403
    assert {x["id"] for x in api(sales.director).get(URL).data["results"]} == {org, pa, pb}


@pytest.mark.parametrize(
    "stages",
    [
        [],
        [{"title": "A"}, {"title": "Won", "is_won": True}],
        [
            {"title": "A"},
            {"title": "W", "is_won": True},
            {"title": "L1", "is_lost": True},
            {"title": "L2", "is_lost": True},
        ],
        [{"title": "W", "is_won": True}, {"title": "L", "is_lost": True}],
        [{"title": "A", "probability": 150}, {"title": "W", "is_won": True}, {"title": "L", "is_lost": True}],
    ],
)
def test_validation(api, sales, stages):
    assert make_pipeline(api, sales.director, stages=stages).status_code == 400


def test_final_stages_sorted_last(api, sales):
    stages = [{"title": "L", "is_lost": True}, {"title": "A"}, {"title": "W", "is_won": True}, {"title": "B"}]
    r = make_pipeline(api, sales.director, stages=stages)
    assert [s["title"] for s in r.data["stages"]] == ["A", "B", "W", "L"]


def test_patch_stages(api, sales):
    r = make_pipeline(api, sales.director)
    pid, st = r.data["id"], r.data["stages"]
    new = [
        {"id": st[1]["id"], "title": "Договор", "probability": 60},
        {"title": "Звонок", "probability": 20},
        {"id": st[0]["id"], "title": "Новая", "probability": 5},
        {"id": st[2]["id"], "title": "Выиграна"},
        {"id": st[3]["id"], "title": "Проиграна"},
    ]
    out = api(sales.director).patch(f"{URL}{pid}/", {"stages": new}, format="json")
    assert out.status_code == 200, out.data
    assert [s["title"] for s in out.data["stages"]] == ["Договор", "Звонок", "Новая", "Выиграна", "Проиграна"]
    assert [s["order"] for s in out.data["stages"]] == [1, 2, 3, 4, 5]
    assert out.data["stages"][3]["is_won"] is True
    # удаление рабочего этапа без сделок
    keep = [s for s in out.data["stages"] if s["title"] != "Звонок"]
    out = api(sales.director).patch(f"{URL}{pid}/", {"stages": keep}, format="json")
    assert out.status_code == 200 and len(out.data["stages"]) == 4
    # финальные этапы удалять нельзя
    bad = [s for s in out.data["stages"] if not s["is_lost"]]
    assert api(sales.director).patch(f"{URL}{pid}/", {"stages": bad}, format="json").status_code == 400
    assert AuditLog.objects.filter(action="pipeline.updated").count() == 2


def test_stage_with_deals_cannot_be_removed(api, sales):
    from apps.crm.models import Customer, Deal
    from apps.legal.models import Counterparty

    r = make_pipeline(api, sales.director)
    pid, st = r.data["id"], r.data["stages"]
    cp = Counterparty.objects.create(kind="company", name="К")
    cu = Customer.objects.create(counterparty=cp, branch=sales.a)
    Deal.objects.create(
        number="D-000001",
        pipeline_id=pid,
        stage_id=st[0]["id"],
        customer=cu,
        title="t",
        owner=sales.sm_a,
        branch=sales.a,
    )
    rest = [s for s in st if s["id"] != st[0]["id"]]
    out = api(sales.director).patch(f"{URL}{pid}/", {"stages": rest}, format="json")
    assert out.status_code == 409 and out.data["error"]["code"] == "stage_in_use"
    # состояние не изменилось
    assert len(api(sales.director).get(f"{URL}{pid}/").data["stages"]) == 4
    assert api(sales.director).delete(f"{URL}{pid}/").status_code == 409
    got = api(sales.director).get(f"{URL}{pid}/").data
    assert got["stats"]["open"] == 1 and got["stages"][0]["deals"] == 1


def test_archive_and_list_queries(api, sales, django_assert_max_num_queries):
    for i in range(3):
        make_pipeline(api, sales.director, title=f"P{i}")
    with django_assert_max_num_queries(10):
        r = api(sales.sm_a).get(URL)
    assert r.data["count"] == 3
    pid = r.data["results"][0]["id"]
    assert api(sales.director).delete(f"{URL}{pid}/").status_code == 204
    assert api(sales.director).get(f"{URL}{pid}/").status_code == 404
    assert api(sales.director).get(URL, {"is_active": "true"}).data["count"] == 2


def test_stages_constant_is_valid():
    assert len(STAGES) == 4
