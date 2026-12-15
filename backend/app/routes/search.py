"""Trip search (one-way, round-trip, two-leg), cities, companies (Part B).

All endpoints are public: guests may search, they only need an account to book.
"""
import math

from flask import Blueprint, jsonify

from ..db import q
from ..errors import ApiError
from ..validation import date_param, float_param, int_param, str_param

bp = Blueprint("search", __name__, url_prefix="/api")

TRANSPORT_TYPES = ["bus", "train", "aircraft"]
SORT_OPTIONS = ["price", "duration", "departure"]
MAX_INT = 2**31 - 1                 # largest PostgreSQL INT


def _city_pair():
    origin = str_param("origin_city", required=True)
    destination = str_param("destination_city", required=True)
    if origin == destination:
        raise ApiError(400, "VALIDATION", "Origin and destination must be different cities.")
    return {"origin_city": origin, "destination_city": destination}


def _passengers():
    return int_param("passengers", default=1, min_value=1, max_value=9)


def _max_price():
    price = float_param("max_price")
    if price is not None and not (math.isfinite(price) and price > 0):
        raise ApiError(400, "VALIDATION", "'max_price' must be greater than 0.")
    return price


@bp.get("/search")
def search_one_way():
    return jsonify({"items": q(
        "search_trips",
        **_city_pair(),
        travel_date=date_param("date", required=True),
        transport_type=str_param("transport_type", choices=TRANSPORT_TYPES),
        max_price=_max_price(),
        max_hours=int_param("max_hours", min_value=1, max_value=1000),
        company_id=int_param("company_id", min_value=1, max_value=MAX_INT),
        passengers=_passengers(),
        sort=str_param("sort", default="price", choices=SORT_OPTIONS),
    )})


@bp.get("/search/round-trip")
def search_round_trip():
    cities = _city_pair()
    out_date = date_param("out_date", required=True)
    return_date = date_param("return_date", required=True)
    if return_date < out_date:
        raise ApiError(400, "VALIDATION", "The return date cannot be before the outbound date.")
    return jsonify({"items": q("search_round_trip", **cities, out_date=out_date, return_date=return_date,
                               passengers=_passengers())})


@bp.get("/search/two-leg")
def search_two_leg():
    return jsonify({"items": q(
        "search_two_leg",
        **_city_pair(),
        travel_date=date_param("date", required=True),
        passengers=_passengers(),
        min_connection_min=int_param("min_connection_min", default=45, min_value=0, max_value=1440),
        max_connection_min=int_param("max_connection_min", default=360, min_value=0, max_value=1440),
    )})


@bp.get("/cities")
def cities():
    return jsonify({"items": [row["city"] for row in q("cities")]})


@bp.get("/companies")
def companies():
    return jsonify({"items": q("approved_companies")})
