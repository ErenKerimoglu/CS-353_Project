"""Authentication endpoints (Part A, design report §3.1).

POST /api/auth/login    {email, password}  -> current user
POST /api/auth/logout                      -> 204
GET  /api/auth/me                          -> current user | 401
GET  /api/health                           -> {"status": "ok", "db": true}
(registration endpoints follow in step A1)
"""
import bcrypt
from flask import Blueprint, jsonify

from ..auth import current_user, end_session, login_required, start_session
from ..db import q1
from ..errors import ApiError
from ..validation import get_json, require

bp = Blueprint("auth", __name__, url_prefix="/api")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()


def check_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:              # malformed hash in the database
        return False


@bp.get("/health")
def health():
    return jsonify({"status": "ok", "db": q1("health")["ok"] == 1})


@bp.post("/auth/login")
def login():
    data = get_json()
    require(data, "email", "password")
    user = q1("login", email=str(data["email"]).strip().lower())
    if user is None or user["role"] is None or not check_password(str(data["password"]), user["password_hash"]):
        raise ApiError(401, "INVALID_CREDENTIALS", "E-mail or password is wrong.")
    if user["account_status"] == "pending":
        raise ApiError(403, "ACCOUNT_PENDING", "Your company account is waiting for administrator approval.")
    if user["account_status"] == "suspended":
        raise ApiError(403, "ACCOUNT_SUSPENDED", "Your account has been suspended. Please contact the administrator.")
    name = q1("login_display_name", user_id=user["user_id"])["display_name"]
    start_session({"user_id": user["user_id"], "role": user["role"], "email": user["email"], "display_name": name})
    return jsonify(current_user())


@bp.post("/auth/logout")
def logout():
    end_session()
    return "", 204


@bp.get("/auth/me")
@login_required
def me():
    return jsonify(current_user())
