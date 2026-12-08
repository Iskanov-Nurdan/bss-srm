import datetime as dt
import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger(__name__)


def notification_link(n):
    p = n.payload or {}
    base = settings.FRONTEND_URL.rstrip("/")
    if p.get("task_id"):
        return f"{base}/tasks/task/{p['task_id']}"
    if p.get("document_id"):
        return f"{base}/documents/document/{p['document_id']}"
    if p.get("event_id"):
        return f"{base}/calendar"
    return base


@shared_task(
    name="notifications.send_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    max_retries=3,
)
def send_email_notification(notification_id):
    from .models import Notification

    n = Notification.objects.select_related("recipient").filter(pk=notification_id).first()
    if n is None or not n.recipient.is_active or not n.recipient.email_notifications:
        return False
    text = f"{n.body}\n\n{notification_link(n)}" if n.body else notification_link(n)
    send_mail(n.title, text, settings.DEFAULT_FROM_EMAIL, [n.recipient.email], fail_silently=False)
    return True


@shared_task(name="notifications.cleanup")
def cleanup():
    from .models import Notification

    cutoff = timezone.now() - dt.timedelta(days=180)
    deleted, _ = Notification.objects.filter(is_read=True, read_at__lt=cutoff).delete()
    return deleted
