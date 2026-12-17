"""python manage.py run_jobs [overdue_reminders|low_stock_requisitions|leave_waiting_reminders]  - run jobs by hand."""
from django.core.management.base import BaseCommand

from apps.scheduler.jobs import JOBS


class Command(BaseCommand):
    help = "Run scheduled jobs manually (all of them if none is named)."

    def add_arguments(self, p):
        p.add_argument("jobs", nargs="*", choices=list(JOBS))

    def handle(self, *a, **o):
        for name in o["jobs"] or JOBS:
            self.stdout.write(f"{name}: {JOBS[name]()} item(s) queued")
