"""Notifications (Part A, step A2). Notifications are created by triggers and by other parts;
this module only lists them and marks them as read.

GET  /api/notifications?unread=1          latest 50 (newest first)
GET  /api/notifications/unread-count      {"count": n}   (polled by the bell in the nav bar)
POST /api/notifications/<id>/read         204 | 404
POST /api/notifications/read-all          204
"""
from flask import Blueprint, jsonify, request

from ..auth import current_user, login_required
from ..db import q, q1
from ..errors import ApiError

bp = Blueprint("notifications", __name__, url_prefix="/api")


@bp.get("/notifications")
@login_required
def list_notifications():
    unread_only = request.args.get("unread") in ("1", "true")
    rows = q("my_notifications", user_id=current_user()["user_id"], unread_only=unread_only)
    return jsonify({"items": rows})


@bp.get("/notifications/unread-count")
@login_required
def unread_count():
    return jsonify(q1("unread_count", user_id=current_user()["user_id"]))


@bp.post("/notifications/<int:notification_id>/read")
@login_required
def mark_read(notification_id):
    if q1("mark_read", notification_id=notification_id, user_id=current_user()["user_id"]) is None:
        raise ApiError(404, "NOT_FOUND", "Notification not found.")
    return "", 204


@bp.post("/notifications/read-all")
@login_required
def mark_all_read():
    q("mark_all_read", user_id=current_user()["user_id"])
    return "", 204
