import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class NotificationType(models.TextChoices):
    TASK_ASSIGNED = "task_assigned"
    TASK_UNASSIGNED = "task_unassigned"
    REQUEST_RECEIVED = "request_received"
    TASK_DEADLINE_CHANGED = "task_deadline_changed"
    TASK_COMMENT = "task_comment"
    TASK_DEADLINE_SOON = "task_deadline_soon"
    TASK_OVERDUE = "task_overdue"
    TASK_REVIEW_REQUESTED = "task_review_requested"
    TASK_RETURNED = "task_returned"
    TASK_STATUS_CHANGED = "task_status_changed"
    DOCUMENT_UPLOADED = "document_uploaded"
    EVENT_INVITED = "event_invited"
    EVENT_REMINDER = "event_reminder"
    SHIFT_ASSIGNED = "shift_assigned"
    SHIFT_CHANGED = "shift_changed"
    SWAP_REQUESTED = "swap_requested"
    SWAP_PEER_ACCEPTED = "swap_peer_accepted"
    SWAP_DECIDED = "swap_decided"
    OVERTIME_REQUESTED = "overtime_requested"
    OVERTIME_DECIDED = "overtime_decided"
    ATTENDANCE_MISSING = "attendance_missing"
    ABSENCE_REQUESTED = "absence_requested"
    ABSENCE_DECIDED = "absence_decided"
    ABSENCE_CANCELLED = "absence_cancelled"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_DECIDED = "approval_decided"
    APPROVAL_OVERDUE = "approval_overdue"
    APPROVAL_ESCALATED = "approval_escalated"
    LESSON_CANCELLED = "lesson_cancelled"
    LESSON_RESCHEDULED = "lesson_rescheduled"
    LESSON_SUBSTITUTED = "lesson_substituted"


# Типы, которые дублируются на email (ARCHITECTURE §8.1)
EMAIL_TYPES = {
    "task_assigned",
    "request_received",
    "task_deadline_changed",
    "task_deadline_soon",
    "task_overdue",
    "task_review_requested",
    "task_returned",
    "event_invited",
    "swap_decided",
    "overtime_decided",
    "absence_decided",
    "absence_cancelled",
    "approval_requested",
    "approval_decided",
    "approval_escalated",
}


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=40, choices=NotificationType.choices)
    title = models.CharField(max_length=255)
    body = models.TextField(blank=True, default="")
    payload = models.JSONField(default=dict)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    dedup_key = models.CharField(max_length=200, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"], name="notif_recipient_read_idx")
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "dedup_key"],
                condition=Q(dedup_key__isnull=False),
                name="uniq_notification_dedup",
            )
        ]
