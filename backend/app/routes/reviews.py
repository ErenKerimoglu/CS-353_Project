"""Writing and listing reviews (Part B). The public list of a trip is GET /api/trips/:id/reviews in trips.py."""
from flask import Blueprint, jsonify

from ..auth import current_user, role
from ..db import q, q1
from ..errors import ApiError
from ..validation import get_json, int_value, require

bp = Blueprint("reviews", __name__, url_prefix="/api")

MAX_COMMENT = 1000


@bp.post("/reviews")
@role("customer")
def create_review():
    data = get_json()
    require(data, "trip_id", "rating")
    trip_id = int_value(data["trip_id"], "trip_id", 1, 2**31 - 1)
    rating = data["rating"]
    if type(rating) is not int or not 1 <= rating <= 5:         # 4.5 or true must not be rounded silently
        raise ApiError(400, "VALIDATION", "'rating' must be a whole number from 1 to 5.")
    comment = data.get("comment") or ""
    if not isinstance(comment, str) or len(comment) > MAX_COMMENT:
        raise ApiError(400, "VALIDATION", f"'comment' must be a text of at most {MAX_COMMENT} characters.")

    user_id = current_user()["user_id"]
    if q1("trip_exists", trip_id=trip_id) is None:
        raise ApiError(404, "NOT_FOUND", "Trip not found.")
    if not q1("can_review", user_id=user_id, trip_id=trip_id)["can_review"]:
        raise ApiError(403, "NOT_ELIGIBLE", "You can only review a trip that you have travelled on.")
    # a second review of the same trip violates UNIQUE (customer_id, trip_id) -> 409 ALREADY_REVIEWED
    row = q1("insert_review", user_id=user_id, trip_id=trip_id, rating=rating, comment=comment.strip() or None)
    return jsonify(row), 201


@bp.get("/reviews/mine")
@role("customer")
def my_reviews():
    return jsonify({"items": q("my_reviews", user_id=current_user()["user_id"])})
