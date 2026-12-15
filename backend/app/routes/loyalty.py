"""Loyalty program endpoints (company and customer). OWNER: Part E.

Company:  GET/POST /api/company/loyalty..., customer: /api/loyalty/...
The booking-time functions (eligible / redeem / earn) are in app/services/loyalty.py.
"""
from flask import Blueprint, jsonify, request

from ..auth import current_user, role
from ..db import q, q1, tx
from ..errors import ApiError
from ..services import loyalty as svc
from ..validation import get_json, int_list_param, int_value, require

bp = Blueprint("loyalty", __name__, url_prefix="/api")


# ------------------------------------------------------------------ input helpers

def _text(data: dict, name: str, max_len: int) -> str:
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "VALIDATION", f"'{name}' is required.")
    value = value.strip()
    if len(value) > max_len:
        raise ApiError(400, "VALIDATION", f"'{name}' can be at most {max_len} characters.")
    return value


def _number(value, name: str, min_value: float, max_value: float, min_inclusive=True) -> float:
    if isinstance(value, bool):
        value = None
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ApiError(400, "VALIDATION", f"'{name}' must be a number.") from None
    too_small = v < min_value if min_inclusive else v <= min_value
    if too_small or v > max_value:
        lower = f"at least {min_value}" if min_inclusive else f"greater than {min_value}"
        raise ApiError(400, "VALIDATION", f"'{name}' must be {lower} and at most {max_value}.")
    return v


def _perks(raw, where: str) -> list[str]:
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ApiError(400, "VALIDATION", f"Perks of {where} must be a list.")
    perks = []
    for p in raw:
        if not isinstance(p, str) or not p.strip():
            raise ApiError(400, "VALIDATION", f"Perks of {where} must be non-empty texts.")
        p = p.strip()
        if len(p) > 80:
            raise ApiError(400, "VALIDATION", "A perk can be at most 80 characters.")
        if p not in perks:
            perks.append(p)
    return perks


def _tier(raw, index: int) -> dict:
    if not isinstance(raw, dict):
        raise ApiError(400, "VALIDATION", f"Tier {index} must be an object.")
    name = _text(raw, "tier_name", 20)
    return {
        "tier_name": name,
        "min_points": int_value(raw.get("min_points"), "min_points", 0, 100_000_000),
        "bonus_multiplier": _number(raw.get("bonus_multiplier", 1), "bonus_multiplier", 1, 99.99),
        "perks": _perks(raw.get("perks"), f"tier '{name}'"),
    }


def _check_tier_set(tiers: list[dict]):
    """≥ 1 tier, exactly one starting tier (min_points 0), distinct names and min_points,
    multiplier ≥ 1 and not decreasing when min_points grows."""
    if not tiers:
        raise ApiError(400, "VALIDATION", "A program needs at least one tier.")
    if sum(1 for t in tiers if t["min_points"] == 0) != 1:
        raise ApiError(400, "VALIDATION", "Exactly one tier must start at 0 points (the entry tier).")
    names = [t["tier_name"].lower() for t in tiers]
    if len(set(names)) != len(names):
        raise ApiError(400, "VALIDATION", "Tier names must be different.")
    mins = [t["min_points"] for t in tiers]
    if len(set(mins)) != len(mins):
        raise ApiError(400, "VALIDATION", "Two tiers cannot have the same minimum points.")
    ordered = sorted(tiers, key=lambda t: t["min_points"])
    for lower, higher in zip(ordered, ordered[1:]):
        if float(higher["bonus_multiplier"]) < float(lower["bonus_multiplier"]):
            raise ApiError(400, "VALIDATION",
                           f"The multiplier of '{higher['tier_name']}' cannot be lower than that of "
                           f"'{lower['tier_name']}' (higher tiers must earn at least as much).")


def _company_id() -> int:
    return current_user()["user_id"]


def _own_program(program_id: int) -> dict:
    row = q1("program_owner", program_id=program_id, company_id=_company_id())
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Loyalty program not found.")
    return row


# ------------------------------------------------------------------ company

@bp.get("/company/loyalty")
@role("company")
def company_programs():
    return jsonify({"items": q("company_programs", company_id=_company_id())})


@bp.post("/company/loyalty/programs")
@role("company")
def create_program():
    data = get_json()
    name = _text(data, "program_name", 120)
    points_per_try = _number(data.get("points_per_try"), "points_per_try", 0, 9999.99, min_inclusive=False)
    point_value = _number(data.get("point_value"), "point_value", 0, 99.9999, min_inclusive=False)
    raw_tiers = data.get("tiers")
    if not isinstance(raw_tiers, list):
        raise ApiError(400, "VALIDATION", "'tiers' must be a list of tiers.")
    tiers = [_tier(t, i + 1) for i, t in enumerate(raw_tiers)]
    _check_tier_set(tiers)

    company_id = _company_id()
    with tx():
        program_id = q1("insert_program", company_id=company_id, program_name=name,
                        points_per_try=points_per_try, point_value=point_value)["program_id"]
        for t in tiers:
            q("insert_tier", program_id=program_id, company_id=company_id, tier_name=t["tier_name"],
              min_points=t["min_points"], bonus_multiplier=t["bonus_multiplier"])
            for perk in t["perks"]:
                q("insert_perk", program_id=program_id, company_id=company_id,
                  tier_name=t["tier_name"], perk=perk)
    return jsonify({"program_id": program_id}), 201


@bp.post("/company/loyalty/programs/<int:program_id>/tiers")
@role("company")
def add_tier(program_id):
    _own_program(program_id)
    data = get_json()
    tier = _tier(data, 1)
    if tier["min_points"] == 0:
        raise ApiError(400, "VALIDATION", "The program already has an entry tier; a new tier needs more than 0 points.")
    existing = [dict(t, bonus_multiplier=float(t["bonus_multiplier"]))
                for t in q("program_tiers", program_id=program_id)]
    _check_tier_set(existing + [tier])

    company_id = _company_id()
    with tx():
        q("insert_tier", program_id=program_id, company_id=company_id, tier_name=tier["tier_name"],
          min_points=tier["min_points"], bonus_multiplier=tier["bonus_multiplier"])
        for perk in tier["perks"]:
            q("insert_perk", program_id=program_id, company_id=company_id, tier_name=tier["tier_name"], perk=perk)
        q("retier_members", program_id=program_id)       # members who already have enough points move up
    return jsonify({"program_id": program_id, "tier_name": tier["tier_name"]}), 201


def _perk_body():
    data = get_json()
    require(data, "tier_name", "perk")
    return _text(data, "tier_name", 20), _text(data, "perk", 80)


@bp.post("/company/loyalty/programs/<int:program_id>/perks")
@role("company")
def add_perk(program_id):
    _own_program(program_id)
    tier_name, perk = _perk_body()
    if not any(t["tier_name"] == tier_name for t in q("program_tiers", program_id=program_id)):
        raise ApiError(404, "NOT_FOUND", f"Tier '{tier_name}' does not exist in this program.")
    row = q1("insert_perk", program_id=program_id, company_id=_company_id(), tier_name=tier_name, perk=perk)
    return jsonify(row), 201


@bp.delete("/company/loyalty/programs/<int:program_id>/perks")
@role("company")
def delete_perk(program_id):
    # {tier_name, perk} as JSON body or query string
    data = get_json() or dict(request.args)
    require(data, "tier_name", "perk")
    tier_name, perk = _text(data, "tier_name", 20), _text(data, "perk", 80)
    if q1("delete_perk", program_id=program_id, company_id=_company_id(), tier_name=tier_name, perk=perk) is None:
        raise ApiError(404, "NOT_FOUND", "Perk not found.")
    return "", 204


@bp.patch("/company/loyalty/programs/<int:program_id>")
@role("company")
def set_program_active(program_id):
    data = get_json()
    if not isinstance(data.get("is_active"), bool):
        raise ApiError(400, "VALIDATION", "'is_active' must be true or false.")
    row = q1("set_program_active", program_id=program_id, company_id=_company_id(), is_active=data["is_active"])
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Loyalty program not found.")
    return jsonify(row)


@bp.get("/company/loyalty/programs/<int:program_id>/members")
@role("company")
def program_members(program_id):
    program = _own_program(program_id)
    rows = q("program_members", program_id=program_id, company_id=_company_id())
    return jsonify({"program": program, "items": rows})


@bp.get("/company/loyalty/report")
@role("company")
def program_report():
    return jsonify({"items": q("program_report", company_id=_company_id())})


# ------------------------------------------------------------------ customer

def _customer_id() -> int:
    return current_user()["user_id"]


@bp.get("/loyalty/programs")
@role("customer")
def list_programs():
    return jsonify({"items": q("list_programs", customer_id=_customer_id())})


@bp.post("/loyalty/memberships")
@role("customer")
def enroll():
    data = get_json()
    require(data, "program_id")
    program_id = int_value(data["program_id"], "program_id", 1)
    row = q1("enroll", customer_id=_customer_id(), program_id=program_id)
    if row is None:
        raise ApiError(404, "NOT_FOUND", "This loyalty program does not exist or is not open for new members.")
    return jsonify(row), 201


def _dashboard(customer_id: int) -> list[dict]:
    rows = q("loyalty_dashboard", customer_id=customer_id)
    for r in rows:
        r["perks"] = [p["perk"] for p in q("tier_perks", program_id=r["program_id"], tier_name=r["tier_name"])]
    return rows


@bp.get("/loyalty/memberships")
@role("customer")
def my_memberships():
    return jsonify({"items": _dashboard(_customer_id())})


@bp.get("/loyalty/memberships/<int:membership_no>/history")
@role("customer")
def membership_history(membership_no):
    customer_id = _customer_id()
    if q1("membership_owner", membership_no=membership_no, customer_id=customer_id) is None:
        raise ApiError(404, "NOT_FOUND", "Loyalty membership not found.")
    membership = next(r for r in _dashboard(customer_id) if r["membership_no"] == membership_no)
    return jsonify({"membership": membership,
                    "items": q("point_history", membership_no=membership_no)})


@bp.get("/loyalty/eligible")
@role("customer")
def eligible():
    trip_ids = int_list_param("trip_ids", required=True)
    return jsonify({"items": svc.eligible_memberships(_customer_id(), trip_ids)})
