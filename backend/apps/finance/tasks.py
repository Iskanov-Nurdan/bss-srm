from celery import shared_task

from . import services


@shared_task(name="finance.mark_overdue")
def mark_overdue():
    return services.mark_overdue()
