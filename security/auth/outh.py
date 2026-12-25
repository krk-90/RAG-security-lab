"""Supabase email verification helpers.

Email verification is initiated by Supabase Auth when a user signs up. Keep
this module focused on handling the confirmation callback and checking the
verified status of the authenticated user.
"""

from typing import Any
from urllib.parse import parse_qs, urlparse

from fastapi import HTTPException
from supabase import Client


def verify_email_callback(client: Client, callback_url: str) -> dict[str, Any]:
    """Exchange a Supabase email confirmation callback URL for an auth session.

    Configure the Supabase confirmation redirect to point to the frontend, and
    pass its callback URL here if the backend handles the redirect.
    """
    params = parse_qs(urlparse(callback_url).query)
    token_hash = (params.get("token_hash") or [None])[0]
    token_type = (params.get("type") or ["email"])[0]

    if not token_hash:
        raise HTTPException(status_code=400, detail="Missing email verification token.")

    try:
        response = client.auth.verify_otp(
            {"token_hash": token_hash, "type": token_type}
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail="Email verification link is invalid or expired."
        ) from exc

    return {"verified": True, "user": response.user, "session": response.session}


def require_verified_email(user: Any) -> None:
    """Reject an authenticated Supabase user whose email is not verified."""
    if not getattr(user, "email_confirmed_at", None):
        raise HTTPException(
            status_code=403, detail="Verify your email before continuing."
        )
