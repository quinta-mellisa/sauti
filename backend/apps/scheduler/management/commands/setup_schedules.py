"""python manage.py setup_schedules  - register the daily jobs with django-q2 (run `manage.py qcluster` to execute them)."""
import datetime
import zoneinfo

from django.core.management.base import BaseCommand
from django.utils import timezone
from django_q.models import Schedule

NAIROBI = zoneinfo.ZoneInfo("Africa/Nairobi")


def next_run(hour):
    now = datetime.datetime.now(NAIROBI)
    run = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    return run if run > now else run + datetime.timedelta(days=1)


class Command(BaseCommand):
    help = "Create/update the daily schedules (07:00 Nairobi)."

    def handle(self, *a, **o):
        for name, hour in (("overdue_reminders", 7), ("low_stock_requisitions", 7), ("leave_waiting_reminders", 7)):
            Schedule.objects.update_or_create(
                name=f"sauti-{name}", defaults={"func": f"apps.scheduler.jobs.{name}", "schedule_type": Schedule.DAILY,
                                                "next_run": next_run(hour), "repeats": -1})
            self.stdout.write(f"scheduled {name} daily at {hour:02d}:00 Africa/Nairobi")
