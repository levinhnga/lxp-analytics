from __future__ import annotations

import logging

logger = logging.getLogger("simzy.metabase")

DEFAULT_ADMIN_EMAIL = "admin@simzy.local"


def admin_email(settings) -> str:
    email = (settings.metabase_admin_email or "").strip()
    if not email or email.endswith("@localhost"):
        return DEFAULT_ADMIN_EMAIL
    return email


def open_session(client, settings, setup_token: str | None) -> str | None:
    email = admin_email(settings)
    if setup_token:
        session_id = _complete_setup(client, settings, setup_token, email)
        if session_id:
            return session_id
    return _login(client, settings, email)


def _complete_setup(client, settings, setup_token: str, email: str) -> str | None:
    response = client.post(
        "/api/setup",
        json={
            "token": setup_token,
            "user": {
                "email": email,
                "password": settings.metabase_admin_password,
                "first_name": "Simzy",
                "last_name": "Data",
                "site_name": "Simzy",
            },
            "prefs": {"site_name": "Simzy", "allow_tracking": False},
        },
        timeout=30.0,
    )
    payload = response.json() if response.status_code < 400 else {}
    session_id = payload.get("id")
    if session_id:
        return session_id
    logger.warning("Metabase setup returned %s", response.status_code)
    return None


def _login(client, settings, email: str) -> str | None:
    response = client.post(
        "/api/session",
        json={"username": email, "password": settings.metabase_admin_password},
    )
    if response.status_code >= 400:
        return None
    return response.json().get("id")
