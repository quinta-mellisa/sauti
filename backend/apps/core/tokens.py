"""Verify the portal-signed HS256 JWT. Identity and role come ONLY from here."""
import time

import jwt

from .models import Portal

ROLES = {"ADMIN", "FINANCE_MANAGER", "ACCOUNTANT", "PROCUREMENT_OFFICER", "HR_MANAGER", "EMPLOYEE"}
MAX_LIFETIME = 15 * 60      # tokens are meant to live ~10 minutes; refuse anything much longer-lived


class TokenError(Exception):
    """Invalid token. The message is safe to show; it never reveals secrets."""


def verify(token: str):
    """Returns (portal, claims). Rejects expired, tampered, wrong-algorithm, unknown-portal and unknown-role tokens."""
    try:
        unverified = jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError:
        raise TokenError("Malformed token.")
    slug = unverified.get("portal")
    portal = Portal.objects.filter(slug=slug, enabled=True).first() if isinstance(slug, str) else None
    if portal is None:
        raise TokenError("Unknown portal.")
    try:
        claims = jwt.decode(token, portal.signing_secret, algorithms=["HS256"],     # 'none' and RS256 tricks are refused
                            options={"require": ["exp", "sub", "portal", "role"]})
    except jwt.ExpiredSignatureError:
        raise TokenError("Token expired.")
    except jwt.PyJWTError:
        raise TokenError("Invalid token.")
    if claims["exp"] - time.time() > MAX_LIFETIME:
        raise TokenError("Token lifetime is too long.")
    if claims["role"] not in ROLES:
        raise TokenError("Unknown role.")
    return portal, claims
