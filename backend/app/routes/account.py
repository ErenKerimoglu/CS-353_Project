"""Account page (Part A, step A2).

GET    /api/account                   profile of the logged-in user (+ phones)
PATCH  /api/account                   update the editable fields of the profile
POST   /api/account/phones            {phone_number}
DELETE /api/account/phones/<phone>    customers must keep at least one phone
POST   /api/account/password          {old_password, new_password}
"""
from flask import Blueprint, jsonify, session

from ..auth import current_user, login_required, role
from ..db import q, q1, tx
from ..errors import ApiError
from ..validation import get_json, require
from .auth import (check_new_password, check_password, clean_gender, clean_phone, clean_text,
                   hash_password)

bp = Blueprint("account", __name__, url_prefix="/api")


def _profile(uid: int) -> dict:
    p = q1("my_profile", user_id=uid)
    if p is None:
        raise ApiError(404, "NOT_FOUND", "Account not found.")
    return p


@bp.get("/account")
@login_required
def get_account():
    return jsonify(_profile(current_user()["user_id"]))


@bp.patch("/account")
@login_required
def update_account():
    user, data = current_user(), get_json()
    uid, r = user["user_id"], user["role"]
    if r == "customer":
        first = clean_text(data, "first_name", "First name", 60)
        last = clean_text(data, "last_name", "Last name", 60)
        q("update_customer_profile", user_id=uid, first_name=first, last_name=last,
          gender=clean_gender(data.get("gender")),
          nationality=clean_text(data, "nationality", "Nationality", 60, required=False))
        session["display_name"] = f"{first} {last}"
    elif r == "company":
        q("update_company_profile", user_id=uid,
          street=clean_text(data, "street", "Street", 120, required=False),
          city=clean_text(data, "city", "City", 60),
          country=clean_text(data, "country", "Country", 60),
          website=clean_text(data, "website", "Website", 120, required=False))
    else:
        first = clean_text(data, "first_name", "First name", 60)
        last = clean_text(data, "last_name", "Last name", 60)
        q("update_admin_profile", user_id=uid, first_name=first, last_name=last)
        session["display_name"] = f"{first} {last}"
    return jsonify(_profile(uid))


@bp.post("/account/phones")
@role("customer", "company")
def add_phone():
    uid = current_user()["user_id"]
    phone = clean_phone(get_json().get("phone_number"))
    q("insert_user_phone", user_id=uid, phone_number=phone)          # duplicate -> 409 DUPLICATE
    return jsonify(_profile(uid)), 201


@bp.delete("/account/phones/<path:phone>")
@role("customer", "company")
def delete_phone(phone):
    user = current_user()
    uid = user["user_id"]
    with tx():
        if q1("delete_user_phone", user_id=uid, phone_number=phone) is None:
            raise ApiError(404, "NOT_FOUND", "This phone number is not on your account.")
        if user["role"] == "customer" and q1("phone_count", user_id=uid)["n"] == 0:
            raise ApiError(400, "VALIDATION", "A customer account needs at least one phone number.")
    return jsonify(_profile(uid))


@bp.post("/account/password")
@login_required
def change_password():
    uid, data = current_user()["user_id"], get_json()
    require(data, "old_password", "new_password")
    if not check_password(str(data["old_password"]), q1("get_password_hash", user_id=uid)["password_hash"]):
        raise ApiError(400, "WRONG_PASSWORD", "The current password is wrong.")
    new = check_new_password(data["new_password"])
    q("update_password", user_id=uid, password_hash=hash_password(new))
    return "", 204
