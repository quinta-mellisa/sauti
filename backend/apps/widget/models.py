import uuid
from datetime import timedelta

from django.db import models
from django.utils import timezone


def _expiry():
    return timezone.now() + timedelta(hours=2)


class ChatSession(models.Model):
    """Created from a verified portal token. The random id is the only thing the browser holds."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    portal = models.CharField(max_length=80)
    user_ref = models.CharField(max_length=120)
    username = models.CharField(max_length=120, blank=True)
    role = models.CharField(max_length=40)
    employee_no = models.CharField(max_length=20, blank=True)
    lang = models.CharField(max_length=2, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=_expiry)

    def valid(self):
        return timezone.now() < self.expires_at

    def context(self):
        from apps.tools.context import UserContext
        return UserContext(portal=self.portal, user_ref=self.user_ref, role=self.role, employee_no=self.employee_no,
                           display_name=self.username, lang=self.lang)
