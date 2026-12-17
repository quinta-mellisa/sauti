"""Authentication for Business Central, kept separate from the API client.

Each class is a `requests` auth handler: requests calls it for every request and it
adds the right credentials. The client never sees passwords or tokens.

There is deliberately NO fallback: if the chosen mode fails, we raise an error.
"""
import logging
import threading
import time

import requests
from requests.auth import AuthBase, HTTPBasicAuth

from .config import BCSettings
from .errors import BCAuthError, BCConfigError, BCConnectionError, BCTimeoutError

logger = logging.getLogger(__name__)


class SSPIAuth(AuthBase):
    """Windows Integrated Authentication (local development; runs as the Windows user)."""

    def __init__(self):
        from requests_negotiate_sspi import HttpNegotiateAuth

        self._auth = HttpNegotiateAuth()

    def __call__(self, request):
        return self._auth(request)


class BasicAuth(HTTPBasicAuth):
    """Username + web service access key. Only where the BC environment allows it."""


class OAuthClientCredentialsAuth(AuthBase):
    """Microsoft Entra ID OAuth 2.0 client-credentials flow.

    The access token is kept in memory only, reused until shortly before it expires,
    then refreshed automatically. A lock stops two threads refreshing at once.
    """

    EXPIRY_MARGIN_SECONDS = 120  # refresh this long before the token really expires

    def __init__(self, settings: BCSettings):
        self._token_url = f"https://login.microsoftonline.com/{settings.tenant_id}/oauth2/v2.0/token"
        self._client_id = settings.client_id
        self._client_secret = settings.client_secret
        self._scope = settings.oauth_scope
        self._timeout = settings.timeout
        self._token = None
        self._expires_at = 0.0
        self._lock = threading.Lock()

    def invalidate(self):
        """Forget the cached token (the client calls this after a 401 to force a refresh)."""
        with self._lock:
            self._token = None
            self._expires_at = 0.0

    def _get_token(self):
        with self._lock:
            if self._token and time.time() < self._expires_at - self.EXPIRY_MARGIN_SECONDS:
                return self._token
            try:
                response = requests.post(
                    self._token_url,
                    data={
                        "grant_type": "client_credentials",
                        "client_id": self._client_id,
                        "client_secret": self._client_secret,
                        "scope": self._scope,
                    },
                    timeout=self._timeout,
                )
            except requests.Timeout:
                raise BCTimeoutError("Timed out requesting an OAuth token.")
            except requests.RequestException:
                raise BCConnectionError("Could not reach the Microsoft login service.")
            if not response.ok:
                # Log only the status and Entra's error code, never the request or secrets.
                code = ""
                try:
                    code = response.json().get("error", "")
                except ValueError:
                    pass
                logger.error("OAuth token request failed: HTTP %s %s", response.status_code, code)
                raise BCAuthError(f"OAuth token request was rejected (HTTP {response.status_code}).")
            body = response.json()
            self._token = body["access_token"]
            self._expires_at = time.time() + int(body.get("expires_in", 3600))
            return self._token

    def __call__(self, request):
        request.headers["Authorization"] = f"Bearer {self._get_token()}"
        return request


def build_auth(settings: BCSettings) -> AuthBase:
    """Pick the authentication handler from BC_AUTH_MODE."""
    if settings.auth_mode == "sspi":
        return SSPIAuth()
    if settings.auth_mode == "basic":
        return BasicAuth(settings.username, settings.password)
    if settings.auth_mode == "oauth":
        return OAuthClientCredentialsAuth(settings)
    raise BCConfigError(f"Unsupported BC_AUTH_MODE '{settings.auth_mode}'.")
