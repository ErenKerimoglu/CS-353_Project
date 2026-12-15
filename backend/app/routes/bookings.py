"""Booking, my reservations, refund preview, cancellation.

OWNER: Part C. Endpoints are listed in docs/implementation/PART_C_booking_reservations.md.
This module is only the HTTP layer: business rules live in app/services/c_booking_rules.py (pure)
and app/services/c_booking.py (booking transaction).
"""
from flask import Blueprint, jsonify

from ..auth import current_user, role
from ..services import c_booking
from ..services.c_booking_rules import parse_booking_request
from ..validation import get_json

bp = Blueprint("bookings", __name__, url_prefix="/api")


def _customer_id() -> int:
    return current_user()["user_id"]


@bp.post("/bookings/quote")
@role("customer")
def quote_booking():
    """Price summary while the customer fills the booking form; nothing is written."""
    req = parse_booking_request(get_json(), require_payment=False)
    return jsonify(c_booking.quote(req))


@bp.post("/bookings")
@role("customer")
def create_booking():
    req = parse_booking_request(get_json(), require_payment=True)
    return jsonify(c_booking.create_booking(req, _customer_id())), 201
