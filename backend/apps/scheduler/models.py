from django.db import models


class SeenItem(models.Model):
    """Remembers what a daily job has already handled, so the same invoice/request is not queued twice."""

    kind = models.CharField(max_length=40)
    key = models.CharField(max_length=120)
    first_seen = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("kind", "key")


class Notification(models.Model):
    """A reminder for everyone holding a role in a portal (shown in the panel / admin)."""

    portal = models.CharField(max_length=80)
    role = models.CharField(max_length=40)
    message = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
