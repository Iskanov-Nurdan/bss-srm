from celery import shared_task

from . import services


@shared_task(name="platform_events.dispatch")
def dispatch():
    total = 0
    while True:
        n = services.dispatch_pending()
        total += n
        if n < services.BATCH_SIZE:
            return total


@shared_task(name="platform_events.cleanup")
def cleanup():
    return services.cleanup()
