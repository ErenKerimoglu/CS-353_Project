"""Company operations (Part D): stations, routes, vehicles & seats, cancellation policies, trips & fares,
discounts, dashboard. Endpoints: docs/implementation/PART_D_company_operations.md.

Every endpoint except GET /api/stations needs role "company". The company id is ALWAYS the logged-in user's id,
and every query filters by it: an id that belongs to another company answers 404, exactly like a missing one.
"""
import re
from datetime import datetime

from flask import Blueprint, jsonify

from ..auth import current_user, role
from ..db import q, q1, tx
from ..errors import ApiError
from ..validation import date_value, datetime_value, get_json, int_value, str_param

bp = Blueprint("company", __name__, url_prefix="/api")

CLASSES = ("economy", "business", "first")
STATION_TYPES = ("bus_terminal", "train_station", "airport")
VEHICLE_TYPES = ("bus", "train", "aircraft")


def _cid() -> int:
    return current_user()["user_id"]


def _text(data, field, label, max_len, required=True):
    value = str(data.get(field) or "").strip()
    if not value:
        if required:
            raise ApiError(400, "VALIDATION", f"{label} is required.")
        return None
    if len(value) > max_len:
        raise ApiError(400, "VALIDATION", f"{label} can have at most {max_len} characters.")
    return value


def _number(value, label, minimum=None, maximum=None, allow_none=False, integer=False):
    if value in (None, "") and allow_none:
        return None
    try:
        n = int(value) if integer else float(value)
    except (TypeError, ValueError):
        raise ApiError(400, "VALIDATION", f"{label} must be a number.") from None
    if integer and float(value) != n:
        raise ApiError(400, "VALIDATION", f"{label} must be a whole number.")
    if minimum is not None and n < minimum or maximum is not None and n > maximum:
        raise ApiError(400, "VALIDATION", f"{label} must be between {minimum} and {maximum}.")
    return n


def _not_found(what):
    raise ApiError(404, "NOT_FOUND", f"{what} not found.")


# ===================================================================== stations

@bp.get("/stations")
def list_stations():
    return jsonify({"items": q("list_stations", city=str_param("city"))})


@bp.post("/company/stations")
@role("company")
def create_station():
    data = get_json()
    code = _text(data, "station_code", "Station code", 10).upper()
    if not re.fullmatch(r"[A-Z0-9-]{2,10}", code):
        raise ApiError(400, "VALIDATION", "Station code: 2–10 letters, digits or '-'.")
    station_type = data.get("station_type")
    if station_type not in STATION_TYPES:
        raise ApiError(400, "VALIDATION", "Station type must be bus_terminal, train_station or airport.")
    row = q1("insert_station", station_name=_text(data, "station_name", "Station name", 120), station_code=code,
             station_type=station_type, city=_text(data, "city", "City", 60),
             country=_text(data, "country", "Country", 60))
    return jsonify(row), 201


# ===================================================================== routes

def _route(route_id):
    r = q1("company_route", route_id=route_id, company_id=_cid())
    return r or _not_found("Route")


def _clean_stops(stops, origin, destination):
    if not isinstance(stops, list):
        raise ApiError(400, "VALIDATION", "Stops must be a list.")
    clean, seen, last = [], set(), 0
    for i, s in enumerate(stops, start=1):
        sid = int_value((s or {}).get("station_id"), "station_id")
        minutes = _number(s.get("minutes_from_origin"), f"Minutes of stop {i}", 1, 10000, integer=True)
        if sid in (origin, destination) or sid in seen:
            raise ApiError(400, "VALIDATION", "A stop must differ from the origin, the destination and the other stops.")
        if minutes <= last:
            raise ApiError(400, "VALIDATION", "Stops must be in travel order (increasing minutes from the origin).")
        seen.add(sid)
        last = minutes
        clean.append({"station_id": sid, "stop_order": i, "minutes_from_origin": minutes})
    return clean


@bp.get("/company/routes")
@role("company")
def routes():
    return jsonify({"items": q("company_routes", company_id=_cid())})


@bp.get("/company/routes/<int:route_id>")
@role("company")
def route_detail(route_id):
    r = _route(route_id)
    return jsonify({**r, "stops": q("route_stops", route_id=route_id)})


@bp.post("/company/routes")
@role("company")
def create_route():
    data = get_json()
    origin = int_value(data.get("origin_station_id"), "origin_station_id")
    destination = int_value(data.get("destination_station_id"), "destination_station_id")
    if origin == destination:
        raise ApiError(400, "VALIDATION", "Origin and destination must be different stations.")
    stops = _clean_stops(data.get("stops") or [], origin, destination)
    with tx():
        rid = q1("insert_route", company_id=_cid(), origin_station_id=origin, destination_station_id=destination,
                 route_name=_text(data, "route_name", "Route name", 120),
                 distance_km=_number(data.get("distance_km"), "Distance", 1, 30000, allow_none=True))["route_id"]
        for s in stops:
            q("insert_route_stop", route_id=rid, **s)
    return jsonify({"route_id": rid}), 201


@bp.put("/company/routes/<int:route_id>/stops")
@role("company")
def replace_stops(route_id):
    r = _route(route_id)
    if r["has_trips"]:
        raise ApiError(409, "ROUTE_IN_USE", "The route already has trips; changing its stops would change their schedules. "
                                            "Create a new route instead.")
    stops = _clean_stops(get_json().get("stops") or [], r["origin_station_id"], r["destination_station_id"])
    with tx():
        q("delete_route_stops", route_id=route_id)
        for s in stops:
            q("insert_route_stop", route_id=route_id, **s)
    return jsonify({**_route(route_id), "stops": q("route_stops", route_id=route_id)})


# ===================================================================== vehicles

def generate_seats(blocks) -> list[dict]:
    """[{seat_class, from_row, to_row, letters}] -> [{seat_no, seat_class, seat_position}].
    First / last letter = window; with 6 letters the 2nd and 5th = middle; all others = aisle."""
    if not isinstance(blocks, list) or not blocks:
        raise ApiError(400, "VALIDATION", "Add at least one block of seats.")
    seats, used_rows = [], set()
    for b in blocks:
        cls = (b or {}).get("seat_class")
        if cls not in CLASSES:
            raise ApiError(400, "VALIDATION", "Seat class must be economy, business or first.")
        first = _number(b.get("from_row"), "From row", 1, 200, integer=True)
        last = _number(b.get("to_row"), "To row", 1, 200, integer=True)
        letters = str(b.get("letters") or "").upper().replace(" ", "")
        if first > last:
            raise ApiError(400, "VALIDATION", "'From row' must not be after 'to row'.")
        if not re.fullmatch(r"[A-Z]{1,10}", letters) or len(set(letters)) != len(letters):
            raise ApiError(400, "VALIDATION", "Seat letters must be different letters, e.g. ABCD.")
        rows = set(range(first, last + 1))
        if rows & used_rows:
            raise ApiError(400, "VALIDATION", "Two seat blocks use the same row.")
        used_rows |= rows
        for r in range(first, last + 1):
            for i, letter in enumerate(letters):
                if i in (0, len(letters) - 1):
                    pos = "window"
                elif len(letters) == 6 and i in (1, 4):
                    pos = "middle"
                else:
                    pos = "aisle"
                seats.append({"seat_no": f"{r}{letter}", "seat_class": cls, "seat_position": pos})
    if len(seats) > 1000:
        raise ApiError(400, "VALIDATION", "A vehicle can have at most 1000 seats.")
    return seats


@bp.get("/company/vehicles")
@role("company")
def vehicles():
    return jsonify({"items": q("company_vehicles", company_id=_cid())})


@bp.get("/company/vehicles/<int:vehicle_id>/seats")
@role("company")
def vehicle_seats(vehicle_id):
    if q1("owns_vehicle", vehicle_id=vehicle_id, company_id=_cid()) is None:
        _not_found("Vehicle")
    return jsonify({"items": q("vehicle_seats", vehicle_id=vehicle_id, company_id=_cid())})


def _amenities(data):
    items = data.get("amenities") or []
    if not isinstance(items, list):
        raise ApiError(400, "VALIDATION", "Amenities must be a list.")
    clean = []
    for a in items:
        a = str(a).strip()
        if a and a.lower() not in [c.lower() for c in clean]:
            if len(a) > 40:
                raise ApiError(400, "VALIDATION", "An amenity can have at most 40 characters.")
            clean.append(a)
    return clean


@bp.post("/company/vehicles")
@role("company")
def create_vehicle():
    data = get_json()
    vtype = data.get("type")
    if vtype not in VEHICLE_TYPES:
        raise ApiError(400, "VALIDATION", "Type must be bus, train or aircraft.")
    model = _text(data, "model", "Model", 80)
    year = _number(data.get("manufacture_year"), "Manufacture year", 1950, datetime.now().year + 1,
                   allow_none=True, integer=True)
    if vtype == "bus":
        sub = {"plate_number": _text(data, "plate_number", "Plate number", 15).upper(),
               "bus_class": data.get("bus_class") or "standard"}
        if sub["bus_class"] not in ("standard", "premium"):
            raise ApiError(400, "VALIDATION", "Bus class must be standard or premium.")
    elif vtype == "train":
        sub = {"train_code": _text(data, "train_code", "Train code", 15).upper(),
               "wagon_count": _number(data.get("wagon_count"), "Wagon count", 1, 50, integer=True)}
    else:
        sub = {"tail_number": _text(data, "tail_number", "Tail number", 15).upper(),
               "aircraft_type": _text(data, "aircraft_type", "Aircraft type", 40)}
    seats = generate_seats(data.get("seat_blocks"))
    amenities = _amenities(data)
    with tx():                       # vehicle + exactly one subclass row (disjoint, total ISA) + seats
        vid = q1("insert_vehicle", company_id=_cid(), model=model, manufacture_year=year)["vehicle_id"]
        q(f"insert_{vtype}", vehicle_id=vid, **sub)
        for s in seats:
            q("insert_seat", vehicle_id=vid, **s)
        for a in amenities:
            q("insert_amenity", vehicle_id=vid, amenity=a)
    return jsonify({"vehicle_id": vid, "seats": len(seats)}), 201


@bp.put("/company/vehicles/<int:vehicle_id>/amenities")
@role("company")
def replace_amenities(vehicle_id):
    if q1("owns_vehicle", vehicle_id=vehicle_id, company_id=_cid()) is None:
        _not_found("Vehicle")
    amenities = _amenities(get_json())
    with tx():
        q("delete_amenities", vehicle_id=vehicle_id)
        for a in amenities:
            q("insert_amenity", vehicle_id=vehicle_id, amenity=a)
    return jsonify({"vehicle_id": vehicle_id, "amenities": amenities})


# ===================================================================== cancellation policies

@bp.get("/company/policies")
@role("company")
def policies():
    return jsonify({"items": q("company_policies", company_id=_cid())})


@bp.post("/company/policies")
@role("company")
def create_policy():
    data = get_json()
    rules = data.get("rules") or []
    if not isinstance(rules, list) or not rules:
        raise ApiError(400, "VALIDATION", "A policy needs at least one rule.")
    clean = []
    for i, r in enumerate(rules, start=1):
        clean.append({"min_hours_before": _number((r or {}).get("min_hours_before"), f"Hours of rule {i}", 0, 10000, integer=True),
                      "refund_percentage": _number(r.get("refund_percentage"), f"Refund % of rule {i}", 0, 100),
                      "cancellation_fee": _number(r.get("cancellation_fee", 0), f"Fee of rule {i}", 0, 100000)})
    if len({r["min_hours_before"] for r in clean}) != len(clean):
        raise ApiError(400, "VALIDATION", "Two rules have the same number of hours.")
    clean.sort(key=lambda r: -r["min_hours_before"])           # rule 1 = earliest cancellation
    with tx():
        pid = q1("insert_policy", company_id=_cid(), policy_name=_text(data, "policy_name", "Policy name", 120),
                 description=_text(data, "description", "Description", 1000, required=False))["policy_id"]
        for no, r in enumerate(clean, start=1):
            q("insert_policy_rule", policy_id=pid, rule_no=no, **r)
    return jsonify({"policy_id": pid}), 201


# ===================================================================== trips and fares

def _trip(trip_id):
    t = q1("company_trip", trip_id=trip_id, company_id=_cid())
    return t or _not_found("Trip")


@bp.get("/company/trips")
@role("company")
def trips():
    status = str_param("status", "upcoming", choices=["upcoming", "past", "cancelled"])
    return jsonify({"items": q("company_trips", company_id=_cid(), status=status, limit=200)})


@bp.get("/company/trips/<int:trip_id>")
@role("company")
def trip_detail(trip_id):
    t = _trip(trip_id)
    return jsonify({**t, "fares": q("company_trip_fares", trip_id=trip_id)})


def _clean_fares(fares, seat_classes):
    if not isinstance(fares, list) or not fares:
        raise ApiError(400, "VALIDATION", "Add at least one fare.")
    clean, seen = [], set()
    for f in fares:
        cls = (f or {}).get("fare_class")
        if cls not in CLASSES or cls in seen:
            raise ApiError(400, "VALIDATION", "Each fare needs a different class (economy, business or first).")
        if cls not in seat_classes:
            raise ApiError(400, "VALIDATION", f"The vehicle has no {cls} seats.")
        seen.add(cls)
        clean.append({"fare_class": cls, "price": _number(f.get("price"), f"Price ({cls})", 1, 1_000_000),
                      "baggage_allowance": _number(f.get("baggage_allowance", 0), f"Baggage ({cls})", 0, 100, integer=True)})
    return clean


@bp.post("/company/trips")
@role("company")
def create_trip():
    data, cid = get_json(), _cid()
    code = _text(data, "trip_code", "Trip code", 20).upper()
    if not re.fullmatch(r"[A-Z0-9-]{2,20}", code):
        raise ApiError(400, "VALIDATION", "Trip code: 2–20 letters, digits or '-' (e.g. AB-105).")
    route_id = int_value(data.get("route_id"), "route_id")
    vehicle_id = int_value(data.get("vehicle_id"), "vehicle_id")
    policy_id = int_value(data.get("policy_id"), "policy_id")
    dep = datetime_value(data.get("departure_time"), "departure_time")
    arr = datetime_value(data.get("arrival_time"), "arrival_time")
    if dep <= datetime.now():
        raise ApiError(400, "VALIDATION", "The departure must be in the future.")
    if arr <= dep:
        raise ApiError(400, "VALIDATION", "The arrival must be after the departure.")
    if q1("owns_route", route_id=route_id, company_id=cid) is None:
        _not_found("Route")
    if q1("owns_vehicle", vehicle_id=vehicle_id, company_id=cid) is None:
        _not_found("Vehicle")
    if q1("owns_policy", policy_id=policy_id, company_id=cid) is None:
        _not_found("Cancellation policy")
    seat_classes = {r["seat_class"] for r in q("vehicle_seat_classes", vehicle_id=vehicle_id)}
    fares = _clean_fares(data.get("fares"), seat_classes)
    with tx():                       # overlapping trip of the same vehicle -> ex_vehicle_no_overlap -> 409 VEHICLE_BUSY
        tid = q1("insert_trip", trip_code=code, route_id=route_id, vehicle_id=vehicle_id, policy_id=policy_id,
                 departure_time=dep, arrival_time=arr)["trip_id"]
        for f in fares:
            q("insert_fare", trip_id=tid, **f)
    return jsonify({"trip_id": tid}), 201


@bp.patch("/company/trips/<int:trip_id>/fares/<fare_class>")
@role("company")
def update_fare(trip_id, fare_class):
    _trip(trip_id)
    price = _number(get_json().get("price"), "Price", 1, 1_000_000)
    row = q1("update_fare_price", trip_id=trip_id, fare_class=fare_class, company_id=_cid(), price=price)
    if row is None:
        raise ApiError(409, "TRIP_CLOSED", "Prices can only be changed for upcoming trips, and only for existing fares.")
    return jsonify(row)


@bp.post("/company/trips/<int:trip_id>/delay")
@role("company")
def delay_trip(trip_id):
    t = _trip(trip_id)
    data = get_json()
    dep = datetime_value(data.get("new_departure_time"), "new_departure_time")
    arr = datetime_value(data.get("new_arrival_time"), "new_arrival_time")
    if t["trip_status"] not in ("scheduled", "delayed") or t["has_arrived"]:
        raise ApiError(409, "TRIP_CLOSED", "Only upcoming trips can be delayed.")
    if dep <= t["departure_time"]:
        raise ApiError(400, "VALIDATION", "The new departure must be later than the current one.")
    if arr <= dep:
        raise ApiError(400, "VALIDATION", "The arrival must be after the departure.")
    with tx():                       # a new time that overlaps another trip of the vehicle -> 409 VEHICLE_BUSY
        row = q1("delay_trip", trip_id=trip_id, company_id=_cid(), new_departure_time=dep, new_arrival_time=arr)
        notified = q("notify_trip_delayed", trip_id=trip_id, trip_code=t["trip_code"], new_departure_time=dep)
    return jsonify({**row, "bookings_notified": len(notified)})


@bp.post("/company/trips/<int:trip_id>/complete")
@role("company")
def complete_trip(trip_id):
    _trip(trip_id)
    with tx():
        if q1("complete_trip", trip_id=trip_id, company_id=_cid()) is None:
            raise ApiError(409, "TRIP_NOT_FINISHED", "A trip can be marked completed only after its arrival time.")
        used = q("use_tickets", trip_id=trip_id)
        q("complete_bookings", trip_id=trip_id)
    return jsonify({"trip_id": trip_id, "trip_status": "completed", "tickets_used": len(used)})


@bp.post("/company/trips/<int:trip_id>/cancel")
@role("company")
def cancel_trip(trip_id):
    t = _trip(trip_id)
    reason = _text(get_json(), "reason", "Reason", 500)
    if t["trip_status"] == "cancelled":
        raise ApiError(409, "DUPLICATE", "This trip is already cancelled.")
    if t["trip_status"] == "completed" or not t["is_future"]:
        raise ApiError(409, "TRIP_CLOSED", "Only trips that have not departed yet can be cancelled.")
    with tx():                       # trg_after_trip_cancellation cancels, refunds and notifies
        row = q1("company_cancels_trip", trip_id=trip_id, company_user_id=_cid(), reason=reason)
        if row is None:
            _not_found("Trip")
        summary = q1("trip_cancellation_summary", trip_cancel_id=row["trip_cancel_id"])
    return jsonify({"trip_id": trip_id, "trip_status": "cancelled", **summary})


@bp.get("/company/trips/<int:trip_id>/passengers")
@role("company")
def manifest(trip_id):
    _trip(trip_id)
    return jsonify({"items": q("trip_manifest", trip_id=trip_id, company_id=_cid())})


# ===================================================================== discounts

@bp.get("/company/discounts")
@role("company")
def discounts():
    return jsonify({"items": q("company_discounts", company_id=_cid())})


@bp.post("/company/discounts")
@role("company")
def create_discount():
    data = get_json()
    code = _text(data, "code", "Code", 30).upper()
    if not re.fullmatch(r"[A-Z0-9]{3,30}", code):
        raise ApiError(400, "VALIDATION", "Code: 3–30 letters or digits, e.g. WINTER20.")
    dtype = data.get("discount_type")
    if dtype not in ("percent", "fixed"):
        raise ApiError(400, "VALIDATION", "Type must be percent or fixed.")
    value = _number(data.get("discount_value"), "Value", 0.01, 100 if dtype == "percent" else 1_000_000)
    start = date_value(data.get("valid_from"), "valid_from")
    end = date_value(data.get("valid_until"), "valid_until")
    if start > end:
        raise ApiError(400, "VALIDATION", "'Valid from' must not be after 'valid until'.")
    row = q1("insert_discount", company_id=_cid(), code=code, discount_type=dtype, discount_value=value,
             valid_from=start, valid_until=end,
             min_purchase=_number(data.get("min_purchase", 0) or 0, "Minimum purchase", 0, 1_000_000),
             usage_limit=_number(data.get("usage_limit"), "Usage limit", 1, 1_000_000, allow_none=True, integer=True))
    return jsonify({"discount_id": row["discount_id"], "code": code}), 201


@bp.delete("/company/discounts/<int:discount_id>")
@role("company")
def delete_discount(discount_id):
    used = q1("discount_used", discount_id=discount_id, company_id=_cid())
    if used is None:
        _not_found("Discount")
    if used["used"]:                 # keep the history of the bookings that used it: end it instead
        row = q1("end_discount", discount_id=discount_id, company_id=_cid())
        return jsonify({"discount_id": discount_id, "action": "ended", "valid_until": row["valid_until"]})
    q("delete_discount", discount_id=discount_id, company_id=_cid())
    return jsonify({"discount_id": discount_id, "action": "deleted"})


# ===================================================================== dashboard

@bp.get("/company/dashboard")
@role("company")
def dashboard():
    cid = _cid()
    return jsonify({**q1("company_dashboard", company_id=cid),
                    "next_trips": q("company_trips", company_id=cid, status="upcoming", limit=5)})
