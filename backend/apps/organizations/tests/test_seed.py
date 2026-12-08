import pytest
from django.core.management import call_command


@pytest.mark.django_db
def test_seed_demo_idempotent():
    from apps.accounts.models import User
    from apps.documents.models import Document
    from apps.tasks.models import Task

    call_command("seed_demo")
    counts = (User.objects.count(), Task.objects.count(), Document.objects.count())
    assert counts[0] >= 19 and counts[1] >= 24 and counts[2] == 5
    assert {s for s in Task.objects.values_list("status", flat=True)} >= {
        "new",
        "assigned",
        "in_progress",
        "on_review",
        "done",
        "paused",
        "rejected",
        "cancelled",
    }
    call_command("seed_demo")
    assert (User.objects.count(), Task.objects.count(), Document.objects.count()) == counts
