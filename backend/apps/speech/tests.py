import json

import httpx
import pytest

from apps.evals.wer import wer
from apps.speech import client
from apps.speech.client import STTUnavailable


def test_wer():
    assert wer("nionyeshe wateja ambao hawajalipa", "nionyeshe wateja ambao hawajalipa") == 0
    assert wer("a b c d", "a x c") == pytest.approx(0.5)       # 1 substitution + 1 deletion
    assert wer("Show me INVOICES!", "show me invoices") == 0     # case and punctuation ignored
    assert wer("", "") == 0 and wer("", "x") == 1


def test_stt_not_configured(settings):
    settings.STT_BASE_URL = ""
    with pytest.raises(STTUnavailable):
        client.transcribe(b"x")


def test_stt_unreachable_message(settings, monkeypatch):
    settings.STT_BASE_URL = "http://sauti-ai:8001"

    def boom(*a, **k):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(httpx, "post", boom)
    with pytest.raises(STTUnavailable, match="not reachable"):
        client.transcribe(b"x")


def test_transcribe_endpoint_needs_session_and_audio(client, db, monkeypatch, settings):
    from django.core.management import call_command
    from apps.widget.models import ChatSession
    call_command("seed_sauti")
    s = ChatSession.objects.create(portal="greencom-business-portal", user_ref="1", role="ACCOUNTANT")
    monkeypatch.setattr("apps.speech.client.transcribe", lambda audio, ct, **k: {"text": "nionyeshe wateja", "language": "sw", "model": "sauti-asr"})
    assert client_post(client, None, b"abc").status_code == 401
    assert client_post(client, str(s.id), b"").status_code == 400
    r = client_post(client, str(s.id), b"abc")
    assert r.status_code == 200 and r.json() == {"text": "nionyeshe wateja", "language": "sw", "model": "sauti-asr"}


def client_post(client, sid, data):
    h = {"HTTP_HOST": "localhost"}
    if sid:
        h["HTTP_X_SAUTI_SESSION"] = sid
    return client.post("/api/v1/transcribe", data=data, content_type="audio/webm", **h)
