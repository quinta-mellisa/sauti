"""Business Central API client shared by the portal and Sauti.

Reads use get_json/get_all. Writes (post/patch/post_action) exist for Sauti's approved drafts
and requests ONLY; callers must check approval first. DELETE is deliberately not implemented.
"""
import logging
import re
import threading
import time

import requests

from .auth import OAuthClientCredentialsAuth, build_auth
from .config import BCSettings, get_bc_settings
from .errors import (
    BCAuthError,
    BCConnectionError,
    BCResponseError,
    BCTimeoutError,
)

logger = logging.getLogger(__name__)

GUID_RE = re.compile(r"^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$")


class BCClient:
    def __init__(self, settings: BCSettings = None, auth=None):
        self.settings = settings or get_bc_settings()
        self._auth = auth or build_auth(self.settings)
        self._session = requests.Session()
        self._session.headers["Accept"] = "application/json"
        self._cache = {}
        self._cache_lock = threading.Lock()
        self._company_id = self.settings.company_id or None

    # ---- low level -------------------------------------------------------
    def _request(self, url, params=None, _retried=False, method="GET", json=None, headers=None):
        try:
            response = self._session.request(
                method, url, params=params, json=json, headers=headers,
                auth=self._auth, timeout=self.settings.timeout,
            )
        except requests.Timeout:
            raise BCTimeoutError("Business Central did not respond in time.")
        except requests.ConnectionError:
            raise BCConnectionError("Could not connect to Business Central.")
        except requests.RequestException:
            raise BCConnectionError("Request to Business Central failed.")

        if response.status_code == 401:
            # OAuth: the cached token may have been revoked; refresh once with the SAME method.
            if isinstance(self._auth, OAuthClientCredentialsAuth) and not _retried:
                self._auth.invalidate()
                return self._request(url, params, True, method, json, headers)
            raise BCAuthError("Business Central rejected the credentials (HTTP 401).")
        if response.status_code == 403:
            raise BCAuthError("The BC account is not permitted to read this data (HTTP 403).")
        if not response.ok:
            # Log status + path only; the body could contain data.
            logger.error("BC %s %s -> HTTP %s", method, url.split("?")[0], response.status_code)
            raise BCResponseError(
                f"Business Central returned HTTP {response.status_code}{self._error_detail(response)}.",
                response.status_code,
            )
        if not response.content:  # bound actions return an empty 200/204
            return {}
        try:
            return response.json()
        except ValueError:
            raise BCResponseError("Business Central returned an invalid response.", response.status_code)

    @staticmethod
    def _error_detail(response):
        """BC validation errors ('Not enough leave...') are safe, useful text for the user."""
        try:
            return ": " + str(response.json()["error"]["message"])[:300]
        except (ValueError, KeyError, TypeError):
            return ""

    def _url(self, path):
        return f"{self.settings.base_url}/{path.lstrip('/')}"

    # ---- public helpers --------------------------------------------------
    def get_json(self, path, params=None):
        return self._request(self._url(path), params)

    # Writes: only Sauti's approval layer should call these.
    def post(self, path, payload):
        return self._request(self._url(path), method="POST", json=payload)

    def patch(self, path, payload):
        return self._request(self._url(path), method="PATCH", json=payload, headers={"If-Match": "*"})

    def post_action(self, path, action):
        """Call an OData bound action, e.g. post_action('leaveRequests(<id>)', 'Approve')."""
        return self._request(self._url(f"{path}/Microsoft.NAV.{action}"), method="POST", json={})

    def get_all(self, path, params=None, max_pages=100):
        """Follow @odata.nextLink until every page has been read."""
        rows, url, page = [], self._url(path), 0
        while url and page < max_pages:
            data = self._request(url, params if page == 0 else None)
            value = data.get("value")
            if not isinstance(value, list):
                raise BCResponseError("Unexpected response shape from Business Central (no 'value' list).")
            rows.extend(value)
            url = data.get("@odata.nextLink")
            page += 1
        return rows

    def cached(self, key, loader):
        """Tiny TTL cache so repeated dashboard refreshes don't hammer BC."""
        ttl = self.settings.cache_seconds
        now = time.time()
        with self._cache_lock:
            hit = self._cache.get(key)
            if hit and now - hit[0] < ttl:
                return hit[1]
        value = loader()
        with self._cache_lock:
            self._cache[key] = (now, value)
        return value

    def clear_cache(self):
        with self._cache_lock:
            self._cache.clear()

    # ---- company ---------------------------------------------------------
    @property
    def company_id(self):
        if not self._company_id:
            name = self.settings.company_name
            companies = self.get_all("companies")
            match = next((c for c in companies if c.get("name") == name), None)
            if not match:
                raise BCResponseError(f"Company '{name}' was not found in Business Central.")
            self._company_id = match["id"]
        return self._company_id

    def company_path(self, path):
        return f"companies({self.company_id})/{path.lstrip('/')}"


_client = None
_client_lock = threading.Lock()


def get_client() -> BCClient:
    """One shared client per process (keeps the cache and OAuth token)."""
    global _client
    with _client_lock:
        if _client is None:
            _client = BCClient()
        return _client
