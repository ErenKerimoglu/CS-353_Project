"""Administrator endpoints (Part A, step A3, design report §3.1 "Administrator Accounts"). All need role admin.

GET  /api/admin/stats
GET  /api/admin/companies?status=pending|approved|rejected
POST /api/admin/companies/<id>/approve | /reject
GET  /api/admin/users?q=&role=&status=
POST /api/admin/users/<id>/suspend | /reactivate
POST /api/admin/admins                      only admin_level 3
GET  /api/admin/reviews?status=unmoderated|approved|hidden
POST /api/admin/reviews/<id>/moderate       {action: approved|hidden}
GET  /api/admin/reports/popular-routes
"""
from flask import Blueprint, jsonify

from ..auth import current_user, role
from ..db import q, q1, tx
from ..errors import ApiError
from ..validation import get_json, int_value, str_param
from .auth import _email_free, check_new_password, clean_email, clean_text, hash_password

bp = Blueprint("admin", __name__, url_prefix="/api")


def _me() -> int:
    return current_user()["user_id"]


def _notify(user_id: int, title: str, message: str):
    q1("insert_notification", user_id=user_id, title=title, message=message)


@bp.get("/admin/stats")
@role("admin")
def stats():
    return jsonify(q1("admin_stats"))


# ------------------------------------------------------------------ companies

@bp.get("/admin/companies")
@role("admin")
def companies():
    status = str_param("status", "pending", choices=["pending", "approved", "rejected"])
    return jsonify({"items": q("admin_companies", status=status)})


@bp.post("/admin/companies/<int:company_id>/approve")
@role("admin")
def approve_company(company_id):
    with tx():                                         # design report: approve_company
        row = q1("approve_company_row", company_id=company_id, admin_id=_me())
        if row is None:
            raise ApiError(404, "NOT_FOUND", "No pending company with this id.")
        q1("activate_user", target_user_id=company_id)
        _notify(company_id, "Company approved",
                f"{row['company_name']} has been approved. You can now publish routes and trips.")
    return jsonify({"user_id": company_id, "approval_status": "approved"})


@bp.post("/admin/companies/<int:company_id>/reject")
@role("admin")
def reject_company(company_id):
    with tx():
        if q1("reject_company_row", company_id=company_id, admin_id=_me()) is None:
            raise ApiError(404, "NOT_FOUND", "No pending company with this id.")
    return jsonify({"user_id": company_id, "approval_status": "rejected"})


# ------------------------------------------------------------------ users

@bp.get("/admin/users")
@role("admin")
def users():
    return jsonify({"items": q("all_users",
                               q=str_param("q"),
                               role=str_param("role", choices=["customer", "company", "admin"]),
                               status=str_param("status", choices=["active", "pending", "suspended"]))})


def _target(user_id: int) -> dict:
    t = q1("user_role_status", target_user_id=user_id)
    if t is None:
        raise ApiError(404, "NOT_FOUND", "User not found.")
    if user_id == _me():
        raise ApiError(400, "VALIDATION", "You cannot change the status of your own account.")
    if t["role"] == "admin" and q1("admin_level", user_id=_me())["admin_level"] < 3:
        raise ApiError(403, "FORBIDDEN", "Only level-3 administrators can change other administrators.")
    return t


@bp.post("/admin/users/<int:user_id>/suspend")
@role("admin")
def suspend(user_id):
    t = _target(user_id)
    if t["account_status"] == "pending":
        raise ApiError(400, "VALIDATION", "Pending companies are approved or rejected, not suspended.")
    q1("suspend_account", target_user_id=user_id)
    return jsonify({"user_id": user_id, "account_status": "suspended"})


@bp.post("/admin/users/<int:user_id>/reactivate")
@role("admin")
def reactivate(user_id):
    t = _target(user_id)
    if t["account_status"] != "suspended":
        raise ApiError(400, "VALIDATION", "Only suspended accounts can be reactivated.")
    q1("activate_user", target_user_id=user_id)
    return jsonify({"user_id": user_id, "account_status": "active"})


@bp.post("/admin/admins")
@role("admin")
def create_admin():
    if q1("admin_level", user_id=_me())["admin_level"] < 3:
        raise ApiError(403, "FORBIDDEN", "Only level-3 administrators can create administrators.")
    data = get_json()
    email = clean_email(data.get("email"))
    password = check_new_password(data.get("password"))
    first = clean_text(data, "first_name", "First name", 60)
    last = clean_text(data, "last_name", "Last name", 60)
    level = int_value(data.get("admin_level", 1), "admin_level", 1, 3)
    _email_free(email)
    with tx():                                         # design report: create_admin
        uid = q1("insert_app_user", email=email, password_hash=hash_password(password),
                 account_status="active")["user_id"]
        q1("insert_admin", user_id=uid, first_name=first, last_name=last, admin_level=level)
    return jsonify({"user_id": uid}), 201


# ------------------------------------------------------------------ reviews & reports

@bp.get("/admin/reviews")
@role("admin")
def reviews():
    status = str_param("status", "unmoderated", choices=["unmoderated", "approved", "hidden"])
    return jsonify({"items": q("admin_reviews", status=status)})


@bp.post("/admin/reviews/<int:review_id>/moderate")
@role("admin")
def moderate(review_id):
    action = get_json().get("action")
    if action not in ("approved", "hidden"):
        raise ApiError(400, "VALIDATION", "Action must be 'approved' or 'hidden'.")
    row = q1("moderate_review", review_id=review_id, admin_id=_me(), action=action)
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Review not found.")
    return jsonify(row)


@bp.get("/admin/reports/popular-routes")
@role("admin")
def popular_routes():
    return jsonify({"items": q("report_popular_routes")})
