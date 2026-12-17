"""python manage.py export_portal_secret <slug> <file>  - write SAUTI_SIGNING_SECRET=... to a host app's .env.

The secret goes straight into the file and is never printed, so it does not end up in a terminal log or chat."""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.core.models import Portal


class Command(BaseCommand):
    help = "Write a portal's signing secret into a host app's .env file (never printed)."

    def add_arguments(self, p):
        p.add_argument("slug")
        p.add_argument("file")

    def handle(self, *a, **o):
        portal = Portal.objects.filter(slug=o["slug"]).first()
        if not portal:
            raise CommandError(f"No portal '{o['slug']}'. Run seed_sauti first.")
        path = Path(o["file"])
        lines = [l for l in (path.read_text().splitlines() if path.exists() else []) if not l.startswith("SAUTI_SIGNING_SECRET=")]
        path.write_text("\n".join(lines + [f"SAUTI_SIGNING_SECRET={portal.signing_secret}"]) + "\n")
        self.stdout.write(self.style.SUCCESS(f"Secret for {portal.slug} written to {path} (not shown)."))
