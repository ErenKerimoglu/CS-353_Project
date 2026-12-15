"""Price alerts and the job that matches them with trips (Part B)."""
import math
from datetime import date

from flask import Blueprint, jsonify

from ..auth import current_user, role
from ..db import q, q1, tx
from ..errors import ApiError
from ..jobs import register_job
from ..validation import date_value, get_json, require

bp = Blueprint("alerts", __name__, url_prefix="/api")

TRANSPORT_TYPES = ("bus", "train", "aircraft")
MAX_PRICE = 99_999_999              # fits NUMERIC(10,2)


def match_price_alerts_job():
    """Notify the owner of every active alert that has a matching trip and close the alert."""
    q("match_price_alerts")


register_job(match_price_alerts_job, every_minutes=1)


def _city(data, field):
    city = data[field]
    if not isinstance(city, str) or len(city) > 60:
        raise ApiError(400, "VALIDATION", f"'{field}' must be a city name.")
    return city.strip()


def _price(value):
    try:
        price = float(value)
    except (TypeError, ValueError):
        raise ApiError(400, "VALIDATION", "'max_price' must be a number.") from None
    if not math.isfinite(price) or not 0 < price <= MAX_PRICE:
        raise ApiError(400, "VALIDATION", f"'max_price' must be greater than 0 and at most {MAX_PRICE}.")
    return price


@bp.get("/alerts")
@role("customer")
def my_alerts():
    return jsonify({"items": q("my_alerts", user_id=current_user()["user_id"])})


@bp.post("/alerts")
@role("customer")
def create_alert():
    data = get_json()
    require(data, "origin_city", "destination_city", "start_date", "end_date", "max_price")
    origin, destination = _city(data, "origin_city"), _city(data, "destination_city")
    if origin == destination:
        raise ApiError(400, "VALIDATION", "Origin and destination must be different cities.")
    start, end = date_value(data["start_date"], "start_date"), date_value(data["end_date"], "end_date")
    if start > end:
        raise ApiError(400, "VALIDATION", "The start date cannot be after the end date.")
    if end < date.today():
        raise ApiError(400, "VALIDATION", "The end date cannot be in the past.")
    transport_type = data.get("transport_type") or None
    if transport_type is not None and transport_type not in TRANSPORT_TYPES:
        raise ApiError(400, "VALIDATION", f"'transport_type' must be one of: {', '.join(TRANSPORT_TYPES)}.")
    max_price = _price(data["max_price"])

    # Same transaction: the background job cannot see the alert before this request has checked it.
    with tx():
        alert_id = q1("insert_alert", user_id=current_user()["user_id"], origin_city=origin,
                      destination_city=destination, start_date=start, end_date=end,
                      transport_type=transport_type, max_price=max_price)["alert_id"]
        matched = any(hit["alert_id"] == alert_id for hit in q("match_price_alerts"))
    return jsonify({"alert_id": alert_id, "matched": matched}), 201


@bp.delete("/alerts/<int:alert_id>")
@role("customer")
def deactivate_alert(alert_id):
    if q1("deactivate_alert", alert_id=alert_id, user_id=current_user()["user_id"]) is None:
        raise ApiError(404, "NOT_FOUND", "Price alert not found.")
    return "", 204
