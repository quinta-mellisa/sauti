import json
import time

import jwt
import pytest
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.core.management import call_command

from apps.core import ratelimit
from apps.core.models import Portal
from apps.core.tokens import TokenError, verify
from apps.widget.models import ChatSession
from sauti.asgi import application

SLUG = "greencom-business-portal"
ORIGIN = "http://localhost:5173"


@pytest.fixture
def portal(db):
    call_command("seed_sauti")
    ratelimit.reset()
    return Portal.objects.get(slug=SLUG)


def token(pt, secret=None, **over):
    claims = {"portal": SLUG, "sub": "42", "username": "amina", "role": "FINANCE_MANAGER", "bc_employee_no": "E0010",
              "lang": "sw", "exp": int(time.time()) + 600, **over}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, secret or pt.signing_secret, algorithm="HS256")


def test_valid_token(portal):
    p, c = verify(token(portal))
    assert p.slug == SLUG and c["role"] == "FINANCE_MANAGER" and c["bc_employee_no"] == "E0010"


@pytest.mark.parametrize("make,msg", [
    (lambda p: token(p, exp=int(time.time()) - 5), "expired"),
    (lambda p: token(p, secret="wrong-secret-wrong-secret-wrong-1234"), "Invalid"),
    (lambda p: token(p, portal="no-such-portal"), "Unknown portal"),
    (lambda p: token(p, role="SUPERUSER"), "Unknown role"),
    (lambda p: token(p, exp=int(time.time()) + 86400), "too long"),
    (lambda p: token(p, sub=None), "Invalid"),
    (lambda p: "not.a.jwt", "Malformed"),
    (lambda p: jwt.encode({"portal": SLUG, "sub": "1", "role": "ADMIN", "exp": int(time.time()) + 60}, None, algorithm="none"), "Invalid"),
])
def test_bad_tokens_rejected(portal, make, msg):
    with pytest.raises(TokenError, match=msg):
        verify(make(portal))


def test_tampered_payload_rejected(portal):
    head, payload, sig = token(portal, role="EMPLOYEE").split(".")
    import base64
    fake = base64.urlsafe_b64encode(json.dumps({"portal": SLUG, "sub": "42", "role": "ADMIN", "exp": int(time.time()) + 600}).encode()).rstrip(b"=").decode()
    with pytest.raises(TokenError):
        verify(f"{head}.{fake}.{sig}")


def post(client, path, data, session=None, origin=ORIGIN):
    h = {"HTTP_ORIGIN": origin, "HTTP_HOST": "localhost"}
    if session:
        h["HTTP_X_SAUTI_SESSION"] = session
    return client.post(path, json.dumps(data), content_type="application/json", **h)


def test_session_created_from_token_identity_only(client, portal):
    r = post(client, "/api/v1/session", {"token": token(portal, role="EMPLOYEE", username="peter")})
    assert r.status_code == 200
    s = ChatSession.objects.get(pk=r.json()["session_id"])
    assert (s.role, s.employee_no, s.lang) == ("EMPLOYEE", "E0010", "sw")
    assert r.json()["portal"]["enabled_agents"] == ["FINANCE", "PROCUREMENT", "HR"]


def test_invalid_token_and_unregistered_page_blocked(client, portal):
    assert post(client, "/api/v1/session", {"token": "garbage"}).status_code == 401
    assert post(client, "/api/v1/session", {"token": token(portal)}, origin="http://evil.example").status_code == 403


def test_iframe_host_origin_is_checked(client, portal):
    ok = post(client, "/api/v1/session", {"token": token(portal), "host_origin": ORIGIN}, origin="http://localhost:8765")
    assert ok.status_code == 200
    evil = post(client, "/api/v1/session", {"token": token(portal), "host_origin": "http://evil.example"}, origin="http://localhost:8765")
    assert evil.status_code == 403


def test_message_requires_valid_session_and_origin(client, portal):
    assert post(client, "/api/v1/message", {"text": "hi"}).status_code == 401
    sid = post(client, "/api/v1/session", {"token": token(portal)}).json()["session_id"]
    assert post(client, "/api/v1/message", {"text": "hi"}, session=sid, origin="http://evil.example").status_code == 403


def test_message_rest_fallback_and_rate_limit(client, portal, monkeypatch):
    sid = post(client, "/api/v1/session", {"token": token(portal)}).json()["session_id"]
    monkeypatch.setattr("apps.widget.views.chat.handle_message", lambda ctx, text: {"type": "reply", "reply": f"{ctx.role}:{text}", "tables": []})
    assert post(client, "/api/v1/message", {"text": "hello"}, session=sid).json()["reply"] == "FINANCE_MANAGER:hello"
    codes = [post(client, "/api/v1/message", {"text": "x"}, session=sid).status_code for _ in range(25)]
    assert 429 in codes


def test_cors_only_for_registered_origins(client, portal):
    ok = client.options("/api/v1/session", HTTP_ORIGIN=ORIGIN, HTTP_HOST="localhost")
    assert ok["Access-Control-Allow-Origin"] == ORIGIN
    bad = client.options("/api/v1/session", HTTP_ORIGIN="http://evil.example", HTTP_HOST="localhost")
    assert "Access-Control-Allow-Origin" not in bad


def test_two_portals_have_different_agents_and_theme(portal):
    haki = Portal.objects.get(slug="haki-client-portal")
    assert haki.enabled_agents == ["FINANCE", "HR"] and haki.theme_colour != portal.theme_colour
    assert not haki.permissions.filter(agent="PROCUREMENT").exists()


@pytest.mark.django_db(transaction=True)
def test_websocket_flow_streams_events(portal, monkeypatch):
    s = ChatSession.objects.create(portal=SLUG, user_ref="42", role="FINANCE_MANAGER", employee_no="E0010")

    def fake(ctx, text, provider=None, on_step=None):
        on_step({"label": "customers_with_unpaid_invoices", "status": "running"})
        on_step({"label": "customers_with_unpaid_invoices", "status": "done"})
        return {"type": "reply", "reply": "Wateja 2 wanadaiwa 1800 GBP.", "language": "sw", "intent": {"module": "FINANCE", "intent": "unpaid_customers"},
                "tables": [{"tool": "customers_with_unpaid_invoices", "rows": [{"customer": "Twiga"}], "currency": "GBP"}],
                "pending_action": {"id": 7, "summary": "Hifadhi rasimu"}}
    monkeypatch.setattr("apps.widget.consumers.chat.handle_message", fake)

    async def go():
        ok = WebsocketCommunicator(application, f"/ws/sauti/{s.id}/", headers=[(b"origin", ORIGIN.encode())])
        connected, _ = await ok.connect()
        assert connected
        await ok.receive_json_from()                      # state: ready
        await ok.send_json_to({"type": "message", "text": "nionyeshe"})
        types = []
        while True:
            ev = await ok.receive_json_from(timeout=10)
            types.append(ev["type"])
            if ev["type"] == "step" and ev["status"] == "waiting":
                break
        await ok.disconnect()
        return types
    types = async_to_sync(go)()
    for needed in ("state", "step", "agent", "table", "reply_delta", "reply_done", "pending_action"):
        assert needed in types, types
    assert types.index("table") < types.index("reply_delta") < types.index("reply_done") < types.index("pending_action")


@pytest.mark.django_db(transaction=True)
def test_websocket_stop_discards_the_request_and_runs_no_tool(portal, monkeypatch):
    s = ChatSession.objects.create(portal=SLUG, user_ref="42", role="FINANCE_MANAGER")
    ran_tool = []

    def slow(ctx, text, provider=None, on_step=None):
        assert provider.stop.wait(10)                      # "thinking" until the user presses Stop
        on_step({"label": "aging_summary", "status": "running"})   # must raise, before the tool runs
        ran_tool.append(True)
    monkeypatch.setattr("apps.widget.consumers.chat.handle_message", slow)

    async def go():
        ws = WebsocketCommunicator(application, f"/ws/sauti/{s.id}/", headers=[(b"origin", ORIGIN.encode())])
        await ws.connect()
        await ws.receive_json_from()                       # ready
        await ws.send_json_to({"type": "message", "text": "aging"})
        assert (await ws.receive_json_from(timeout=10))["state"] == "thinking"
        await ws.send_json_to({"type": "stop"})
        assert (await ws.receive_json_from(timeout=10))["state"] == "stopped"
        assert await ws.receive_nothing(timeout=1)
        await ws.disconnect()
    async_to_sync(go)()
    assert ran_tool == []


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("path_session,origin", [("real", b"http://evil.example"), ("00000000-0000-0000-0000-000000000000", ORIGIN.encode()),
                                                  ("real", b"")])
def test_websocket_rejects_unregistered_page_and_invalid_session(portal, path_session, origin):
    s = ChatSession.objects.create(portal=SLUG, user_ref="42", role="EMPLOYEE")
    sid = str(s.id) if path_session == "real" else path_session

    async def go():
        comm = WebsocketCommunicator(application, f"/ws/sauti/{sid}/", headers=[(b"origin", origin)])
        connected, _ = await comm.connect()
        return connected
    assert async_to_sync(go)() is False


def test_loader_and_panel_are_served_with_frame_ancestors(client, portal):
    r = client.get("/widget/loader.js", HTTP_HOST="localhost")
    assert r.status_code == 200 and b"sauti:need-token" in b"".join(r.streaming_content)
    ok = client.get(f"/widget/panel/?portal={SLUG}", HTTP_HOST="localhost")
    assert ok.status_code == 200 and ok["Content-Security-Policy"] == f"frame-ancestors {ORIGIN}"
    unknown = client.get("/widget/panel/?portal=nope", HTTP_HOST="localhost")
    assert unknown["Content-Security-Policy"] == "frame-ancestors 'none'"       # unregistered portal: cannot be framed
