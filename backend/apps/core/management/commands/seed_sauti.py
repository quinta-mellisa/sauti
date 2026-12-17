"""Create the demo organization, the portal and the role permission matrix. Safe to run repeatedly."""
from django.core.management.base import BaseCommand

from apps.core.models import (READ_ANY, WRITE_ANY, Agent, Mode, Organization, Portal,
                              RolePermission)

F, P, H = Agent.FINANCE, Agent.PROCUREMENT, Agent.HR
A, AR = Mode.ALLOW, Mode.APPROVAL_REQUIRED

# (role, agent, tool, mode). Anything not listed is denied.
MATRIX = [
    ("FINANCE_MANAGER", F, READ_ANY, A), ("FINANCE_MANAGER", F, WRITE_ANY, AR),
    ("FINANCE_MANAGER", P, READ_ANY, A),
    ("ACCOUNTANT", F, READ_ANY, A), ("ACCOUNTANT", F, WRITE_ANY, AR),
    ("PROCUREMENT_OFFICER", P, READ_ANY, A), ("PROCUREMENT_OFFICER", P, WRITE_ANY, AR),
    ("HR_MANAGER", H, READ_ANY, A), ("HR_MANAGER", H, WRITE_ANY, AR),
    # EMPLOYEE: only their own HR records. 'own records only' is enforced per tool (own_records_only).
    ("EMPLOYEE", H, READ_ANY, A), ("EMPLOYEE", H, WRITE_ANY, AR),
    # A specific row beats the wildcard: employees must not see the whole directory or approvals queue.
    ("EMPLOYEE", H, "employee_directory", Mode.DENY), ("EMPLOYEE", H, "pending_leave_approvals", Mode.DENY),
    # ADMIN starts with everything; narrow it in the admin if needed.
    *[("ADMIN", ag, READ_ANY, A) for ag in (F, P, H)],
    *[("ADMIN", ag, WRITE_ANY, AR) for ag in (F, P, H)],
]


PORTALS = [
    # (org, slug, name, origin, colour, enabled agents)
    ("Green Com Enterprise Solutions", "greencom-business-portal", "Green Com Business Portal",
     "http://localhost:5173", "#0f6cbd", ["FINANCE", "PROCUREMENT", "HR"]),
    # A second, made-up host page to show Sauti is pluggable. No real organisation's branding.
    ("Haki Client Services (demo)", "haki-client-portal", "Haki Client Services Portal",
     "http://localhost:5174", "#7a3e00", ["FINANCE", "HR"]),
]


class Command(BaseCommand):
    help = "Seed the demo organizations, portals and permission matrix."

    def handle(self, *args, **options):
        for org_name, slug, name, origin, colour, agents in PORTALS:
            org, _ = Organization.objects.get_or_create(name=org_name)
            portal, created = Portal.objects.get_or_create(
                slug=slug, defaults=dict(organization=org, name=name, allowed_origins=origin, theme_colour=colour,
                                         enabled_agents=agents))
            for role, agent, tool, mode in MATRIX:
                if agent in portal.enabled_agents:      # a portal only gets rows for the agents it enabled
                    RolePermission.objects.update_or_create(
                        portal=portal, role=role, agent=agent, tool=tool, defaults={"mode": mode})
            self.stdout.write(self.style.SUCCESS(
                f"Portal '{portal.slug}' {'created' if created else 'already existed'}; {portal.permissions.count()} permission rows."))
