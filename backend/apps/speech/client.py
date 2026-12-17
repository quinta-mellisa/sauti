"""Client for the STT service on the VM (STT_BASE_URL, Tailscale only)."""
import httpx
from django.conf import settings


class STTUnavailable(Exception):
    """Voice is not configured, or the VM/STT service is not reachable."""


def transcribe(audio: bytes, content_type: str = "audio/webm", model: str = "auto", language: str = "") -> dict:
    """Returns {text, language, model, audio_seconds, seconds}."""
    if not settings.STT_BASE_URL:
        raise STTUnavailable("Voice is not configured (STT_BASE_URL is empty).")
    try:
        r = httpx.post(f"{settings.STT_BASE_URL.rstrip('/')}/transcribe", files={"file": ("audio", audio, content_type)},
                       data={"model": model, "language": language}, timeout=300)
        r.raise_for_status()
        return r.json()
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        raise STTUnavailable("The speech service is not reachable (VM stopped or Tailscale down?).") from exc
    except httpx.HTTPStatusError as exc:
        raise STTUnavailable(f"The speech service returned an error ({exc.response.status_code}).") from exc
