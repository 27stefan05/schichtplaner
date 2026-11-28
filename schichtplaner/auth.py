"""Anmeldung mit zwei Passwörtern: admin (bearbeiten) und team (nur lesen)."""
from __future__ import annotations

import hashlib
import hmac

COOKIE = "sp_session"
MAX_AGE = 60 * 60 * 24 * 90


def _sign(secret: str, value: str) -> str:
    return hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()


def check_password(password: str, admin: str, team: str) -> str | None:
    if admin and hmac.compare_digest(password.encode(), admin.encode()):
        return "admin"
    if team and hmac.compare_digest(password.encode(), team.encode()):
        return "team"
    return None


def make_cookie(secret: str, access: str) -> str:
    return f"{COOKIE}={access}.{_sign(secret, access)}; Path=/; HttpOnly; SameSite=Lax; Max-Age={MAX_AGE}"


def clear_cookie() -> str:
    return f"{COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"


def read_access(secret: str, cookie_header: str | None) -> str | None:
    if not cookie_header:
        return None
    for part in cookie_header.split(";"):
        name, _, value = part.strip().partition("=")
        if name != COOKIE:
            continue
        access, _, sig = value.partition(".")
        if access in ("admin", "team") and hmac.compare_digest(sig, _sign(secret, access)):
            return access
    return None
