from datetime import timedelta

from django.db import models
from django.utils import timezone

EXPIRY = timedelta(minutes=5)


class PendingAction(models.Model):
    """A write that Sauti PREPARED and a human must approve. Sauti only ever creates drafts/requests."""

    class Status(models.TextChoices):
        PENDING = "PENDING"
        CONFIRMED = "CONFIRMED"
        CANCELLED = "CANCELLED"
        EXPIRED = "EXPIRED"
        FAILED = "FAILED"

    portal = models.CharField(max_length=80)
    user_ref = models.CharField(max_length=120)          # who asked (chat) or "system" (scheduled job)
    role = models.CharField(max_length=40)
    tool = models.CharField(max_length=80)
    payload = models.JSONField(help_text="Exactly what will be created if approved")
    summary = models.CharField(max_length=300)
    display = models.JSONField(default=dict, blank=True, help_text="Facts for rendering the approval card in either language")
    language = models.CharField(max_length=2, default="en")
    original_request = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    # Chat actions expire after 5 minutes. Scheduled-job items sit in a queue (expires_at empty) for these roles:
    expires_at = models.DateTimeField(null=True, blank=True)
    queue_roles = models.CharField(max_length=200, blank=True, help_text="comma-separated roles that may decide a queued item")
    source = models.CharField(max_length=10, default="CHAT")   # CHAT | SCHEDULED
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.CharField(max_length=120, blank=True)
    decision_via = models.CharField(max_length=20, blank=True)  # button | typed | spoken | queue | timeout
    result = models.JSONField(default=dict, blank=True)

    def save(self, *args, **kwargs):
        if self.pk is None and self.source == "CHAT" and self.expires_at is None:
            self.expires_at = timezone.now() + EXPIRY
        super().save(*args, **kwargs)

    def is_expired(self):
        return self.status == self.Status.PENDING and self.expires_at is not None and timezone.now() > self.expires_at

    def __str__(self):
        return f"#{self.pk} {self.tool} {self.status}"


class ReminderDraft(models.Model):
    """Payment-reminder drafts stored in Sauti (nothing is sent to customers)."""

    portal = models.CharField(max_length=80)
    customer_no = models.CharField(max_length=20)
    customer_name = models.CharField(max_length=120)
    message = models.TextField()
    created_by = models.CharField(max_length=120)
    pending_action = models.ForeignKey(PendingAction, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
