"""Trip details, fares, seat map, company reviews of a trip (Part B).

All endpoints are public. Part C's booking page uses the first three, so their fields are fixed
(docs/implementation/PART_B_search_trips_reviews.md, section B2).
"""
from flask import Blueprint, jsonify

from ..db import q, q1
from ..errors import ApiError

bp = Blueprint("trips", __name__, url_prefix="/api")


def _not_found():
    return ApiError(404, "NOT_FOUND", "Trip not found.")


def _items_of_trip(query_id, trip_id):
    """Rows of a trip; an empty list only if the trip exists, otherwise 404."""
    rows = q(query_id, trip_id=trip_id)
    if not rows and q1("trip_exists", trip_id=trip_id) is None:
        raise _not_found()
    return jsonify({"items": rows})


@bp.get("/trips/<int:trip_id>")
def trip_detail(trip_id):
    trip = q1("trip_header", trip_id=trip_id)
    if trip is None:
        raise _not_found()
    trip["amenities"] = trip["amenities"].split(", ") if trip["amenities"] else []
    trip["policy_rules"] = q("policy_rules_of_trip", trip_id=trip_id)
    trip["schedule"] = q("trip_schedule", trip_id=trip_id)
    return jsonify(trip)


@bp.get("/trips/<int:trip_id>/fares")
def trip_fares(trip_id):
    return _items_of_trip("trip_fares", trip_id)


@bp.get("/trips/<int:trip_id>/seats")
def trip_seats(trip_id):
    return _items_of_trip("seat_map", trip_id)


@bp.get("/trips/<int:trip_id>/reviews")
def trip_reviews(trip_id):
    return _items_of_trip("trip_company_reviews", trip_id)
