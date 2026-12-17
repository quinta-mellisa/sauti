"""python manage.py purge_audit --days 365  - retention cleanup (the only way audit rows are ever removed)."""
import datetime

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.audit.models import AuditLog, UsageEvent


class Command(BaseCommand):
    help = "Delete audit and usage rows older than N days."

    def add_arguments(self, p):
        p.add_argument("--days", type=int, default=365)

    def handle(self, *a, **o):
        cutoff = timezone.now() - datetime.timedelta(days=o["days"])
        old = AuditLog.objects.filter(created_at__lt=cutoff)
        n1 = old._raw_delete(old.db)   # raw delete bypasses the append-only guard: only retention may remove rows
        n2 = UsageEvent.objects.filter(created_at__lt=cutoff).delete()[0]
        self.stdout.write(f"Deleted {n1} audit rows and {n2} usage rows older than {o['days']} days.")
