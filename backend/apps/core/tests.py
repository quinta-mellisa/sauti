import pytest

from apps.core.models import Portal, RolePermission


@pytest.mark.django_db
def test_seed_creates_portal_and_matrix(settings):
    from django.core.management import call_command

    call_command("seed_sauti")
    call_command("seed_sauti")  # idempotent
    portal = Portal.objects.get(slug="greencom-business-portal")
    assert portal.origins() == ["http://localhost:5173"]
    assert not RolePermission.objects.filter(portal=portal, role="HR_MANAGER", agent="FINANCE").exists()
    assert RolePermission.objects.get(portal=portal, role="ACCOUNTANT", agent="FINANCE", tool="@write").mode == "APPROVAL_REQUIRED"
