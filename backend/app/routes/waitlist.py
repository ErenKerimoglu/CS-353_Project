"""Waiting list + expire-offers job.

OWNER: Part C. Endpoints are listed in docs/implementation/PART_C_booking_reservations.md.
Only the HTTP layer; the logic is in app/services/c_waitlist.py.
"""
from flask import Blueprint, jsonify

from ..auth import current_user, role
from ..jobs import register_job
from ..services import c_waitlist
from ..validation import get_json

bp = Blueprint("waitlist", __name__, url_prefix="/api")

# every minute: unanswered offers expire and the next customers in the queue get an offer
register_job(c_waitlist.expire_and_reoffer, every_minutes=1)


def _customer_id() -> int:
    return current_user()["user_id"]


@bp.post("/waitlist")
@role("customer")
def join_waitlist():
    return jsonify(c_waitlist.join(_customer_id(), get_json())), 201


@bp.get("/waitlist")
@role("customer")
def my_waitlist():
    return jsonify({"items": c_waitlist.list_entries(_customer_id())})


@bp.get("/waitlist/offers")
@role("customer")
def waitlist_offers():
    return jsonify({"items": c_waitlist.open_offers(_customer_id())})


@bp.post("/waitlist/<int:entry_id>/leave")
@role("customer")
def leave_waitlist(entry_id):
    c_waitlist.leave(_customer_id(), entry_id)
    return "", 204
