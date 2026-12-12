from celery import shared_task

from . import services


@shared_task(name="employees.process_due_offboarding")
def process_due_offboarding():
    return services.process_due_offboarding()
