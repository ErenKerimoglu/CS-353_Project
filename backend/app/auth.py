"""Authentication helpers (contract §4.3).

    from app.auth import login_required, role, current_user

    @bp.get("/bookings")
    @role("customer")
    def my_bookings():
        uid = current_user()["user_id"]      # ALWAYS take the user id from the session

The session (signed cookie) holds user_id, role, email and display_name.
Every protected request re-checks that the account is still active.
"""
from functools import wraps

from flask import session

from .db import q1
from .errors import ApiError

ROLES = ("customer", "company", "admin")


def current_user() -> dict | None:
    """{"user_id", "role", "email", "display_name"} of the logged-in user, or None."""
    if "user_id" not in session:
        return None
    return {k: session.get(k) for k in ("user_id", "role", "email", "display_name")}


def start_session(user: dict):
    session.clear()
    session.permanent = True
    for k in ("user_id", "role", "email", "display_name"):
        session[k] = user[k]


def end_session():
    session.clear()


def _check_logged_in():
    user = current_user()
    if user is None:
        raise ApiError(401, "UNAUTHENTICATED", "Please log in.")
    row = q1("session_user_status", user_id=user["user_id"])
    if row is None or row["account_status"] != "active":
        end_session()
        raise ApiError(401, "UNAUTHENTICATED", "Your session is no longer valid. Please log in again.")
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        _check_logged_in()
        return fn(*args, **kwargs)
    return wrapper


def role(*roles: str):
    """@role("customer") or @role("company", "admin") – 401 if not logged in, 403 if wrong role."""
    for r in roles:
        assert r in ROLES, f"unknown role {r}"

    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = _check_logged_in()
            if user["role"] not in roles:
                raise ApiError(403, "FORBIDDEN", "You are not allowed to do this.")
            return fn(*args, **kwargs)
        return wrapper
    return deco
