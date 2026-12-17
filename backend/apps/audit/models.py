from django.db import models

from .masking import mask, mask_obj


class AuditLog(models.Model):
    """One row per tool call, permission decision or approval. Append-only and masked."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    portal = models.CharField(max_length=80)
    user_ref = models.CharField(max_length=120)
    role = models.CharField(max_length=40)
    tool = models.CharField(max_length=80)
    arguments = models.JSONField(default=dict)
    outcome = models.CharField(max_length=30)  # ok | denied | error | pending_approval | approved | cancelled | expired
    detail = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("The audit log is append-only.")
        self.arguments, self.detail = mask_obj(self.arguments), mask(self.detail)   # mask BEFORE storing
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("The audit log is append-only. Use `manage.py purge_audit` for retention.")

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.user_ref} {self.tool} {self.outcome}"


class ToolValue(models.Model):
    """Manual minutes a person would spend on this task without Sauti. These are ESTIMATES: edit them in the admin."""

    tool = models.CharField(max_length=80, unique=True)
    manual_minutes = models.PositiveIntegerField(default=5)

    def __str__(self):
        return f"{self.tool}: {self.manual_minutes} min"


class UsageEvent(models.Model):
    """One user request handled by Sauti (for usage counts and the hours-saved page)."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    portal = models.CharField(max_length=80)
    user_ref = models.CharField(max_length=120)
    role = models.CharField(max_length=40)
    agent = models.CharField(max_length=20, blank=True)
    intent = models.CharField(max_length=40, blank=True)
    tool = models.CharField(max_length=80, blank=True)        # main tool used
    language = models.CharField(max_length=2, blank=True)
    completed = models.BooleanField(default=False)
    minutes_saved = models.PositiveIntegerField(default=0)   # frozen at the time, so later edits don't rewrite history
    seconds = models.FloatField(default=0)
