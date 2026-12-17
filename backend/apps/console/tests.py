import pytest
from django.contrib.auth.models import User

from apps.console import connection
from apps.core.models import Portal

pytestmark = pytest.mark.django_db

NEW = {"name": "Client Portal", "allowed_origins": "http://localhost:3000/login", "enabled_agents": ["FINANCE", "HR"],
       "theme_colour": "#0f6cbd"}
BC = {"BC_BASE_URL": "http://localhost:7048/BC280/api/greencom/sauti/v1.0",
      "BC_STANDARD_API_URL": "http://localhost:7048/BC280/api/v2.0", "BC_COMPANY_NAME": "CRONUS International Ltd.",
      "BC_LOCAL_CURRENCY": "GBP", "BC_AUTH_MODE": "sspi"}


@pytest.fixture
def admin(client):
    client.force_login(User.objects.create_superuser("boss", password="x"))
    return client


@pytest.mark.parametrize("url", ["/console/", "/console/portals/", "/console/business-central/"])
def test_console_needs_a_superuser(client, url):
    assert client.get(url).status_code == 302
    client.force_login(User.objects.create_user("staff", password="x", is_staff=True))
    assert client.get(url).status_code == 302


def test_add_portal_gets_key_permissions_and_guide_without_key(admin):
    assert admin.post("/console/portals/", NEW).status_code == 302
    p = Portal.objects.get(slug="client-portal")
    assert p.origins() == ["http://localhost:3000"]
    assert set(p.permissions.values_list("agent", flat=True)) == {"FINANCE", "HR"}
    assert p.signing_secret in admin.get("/console/portals/client-portal/").content.decode()
    guide = admin.get("/console/portals/client-portal/guide/").content.decode()
    assert "client-portal" in guide and p.signing_secret not in guide


@pytest.mark.parametrize("bad", ["portal.example.com", "ftp://x", "http://*"])
def test_bad_portal_address_is_refused(admin, bad):
    admin.post("/console/portals/", {**NEW, "allowed_origins": bad})
    assert not Portal.objects.exists()


def test_new_key_replaces_old_one(admin):
    admin.post("/console/portals/", NEW)
    old = Portal.objects.get().signing_secret
    assert admin.get("/console/portals/client-portal/new-key/").status_code == 405
    admin.post("/console/portals/client-portal/new-key/")
    assert Portal.objects.get().signing_secret != old


def test_connection_is_saved_only_when_the_test_passes(admin, monkeypatch):
    saved = []
    monkeypatch.setattr(connection, "save", saved.append)

    def fail(values):
        raise RuntimeError("no route")
    monkeypatch.setattr(connection, "test", fail)
    admin.post("/console/business-central/", BC)
    assert saved == []
    monkeypatch.setattr(connection, "test", lambda values: None)
    admin.post("/console/business-central/", BC)
    assert saved[0]["BC_COMPANY_NAME"] == "CRONUS International Ltd."


def test_saved_password_is_never_sent_to_a_new_server(admin, monkeypatch):
    monkeypatch.setenv("BC_BASE_URL", "https://old.example/api")
    monkeypatch.setenv("BC_PASSWORD", "old-secret")
    tried = []
    monkeypatch.setattr(connection, "test", tried.append)
    admin.post("/console/business-central/",
               {**BC, "BC_AUTH_MODE": "basic", "BC_USERNAME": "u", "BC_BASE_URL": "https://new.example/api"})
    assert tried == []


def test_console_chat_signs_a_token_that_opens_a_session(admin):
    assert admin.get("/console/chat/?role=EMPLOYEE").status_code == 200
    token = admin.get("/console/chat/token/?role=EMPLOYEE").json()["token"]
    r = admin.post("/api/v1/session", {"token": token, "host_origin": "http://testserver"},
                   content_type="application/json")
    assert r.status_code == 200 and r.json()["user"]["role"] == "EMPLOYEE"


def test_chat_token_needs_a_superuser(client):
    assert client.get("/console/chat/token/").status_code == 302
