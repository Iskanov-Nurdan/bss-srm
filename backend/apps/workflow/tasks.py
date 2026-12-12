from celery import shared_task

from . import services


@shared_task(name="workflow.check_deadlines")
def check_deadlines():
    return services.check_deadlines()
