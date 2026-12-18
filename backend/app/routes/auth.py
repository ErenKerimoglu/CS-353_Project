"""Authentication endpoints (Part A, design report §3.1).

GET  /api/health                         -> {"status": "ok", "db": true}
POST /api/auth/login                     {email, password} -> current user
POST /api/auth/logout                    -> 204
GET  /api/auth/me                        -> current user | 401
GET  /api/auth/email-taken?email=        -> {"email_taken": bool}
POST /api/auth/register/customer         -> 201 {user_id} (and logged in)
POST /api/auth/register/company          -> 201 {user_id, account_status: "pending"} (not logged in)
"""
import re
from datetime import date

import bcrypt
from flask import Blueprint, jsonify, request

from ..auth import current_user, end_session, login_required, start_session
from ..db import q1, tx
from ..errors import ApiError
from ..validation import date_value, get_json, require

bp = Blueprint("auth", __name__, url_prefix="/api")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+\d{10,15}$")
TAX_RE = re.compile(r"^\d{10}$")
GENDERS = ("female", "male", "other")


# ------------------------------------------------------------------ helpers (also used by account/admin)

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()


def check_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:              # malformed hash in the database
        return False


def clean_email(value) -> str:
    email = str(value or "").strip().lower()
    if len(email) > 120 or not EMAIL_RE.match(email):
        raise ApiError(400, "VALIDATION", "Please enter a valid e-mail address.")
    return email


def check_new_password(password) -> str:
    password = str(password or "")
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ApiError(400, "VALIDATION", "The password must have at least 8 characters, including a letter and a digit.")
    if len(password) > 72:                       # bcrypt only uses the first 72 bytes
        raise ApiError(400, "VALIDATION", "The password can have at most 72 characters.")
    return password


def clean_text(data: dict, field: str, label: str, max_len: int, required: bool = True):
    value = str(data.get(field) or "").strip()
    if not value:
        if required:
            raise ApiError(400, "VALIDATION", f"{label} is required.")
        return None
    if len(value) > max_len:
        raise ApiError(400, "VALIDATION", f"{label} can have at most {max_len} characters.")
    return value


def clean_phone(value, required: bool = True):
    phone = re.sub(r"[\s\-()]", "", str(value or ""))
    if not phone:
        if required:
            raise ApiError(400, "VALIDATION", "Phone number is required.")
        return None
    if not PHONE_RE.match(phone):
        raise ApiError(400, "VALIDATION", "Phone number must start with + and the country code (e.g. +905321112233).")
    return phone


def clean_gender(value):
    if value in (None, ""):
        return None
    if value not in GENDERS:
        raise ApiError(400, "VALIDATION", "Gender must be female, male or other.")
    return value


def clean_birth_date(value) -> date:
    d = date_value(value, "date_of_birth")
    if d >= date.today() or d.year < 1900:
        raise ApiError(400, "VALIDATION", "Please enter a valid date of birth.")
    return d


def _email_free(email: str):
    if q1("email_taken", email=email)["email_taken"]:
        raise ApiError(409, "EMAIL_TAKEN", "An account with this e-mail address already exists.")


# ------------------------------------------------------------------ endpoints

@bp.get("/health")
def health():
    return jsonify({"status": "ok", "db": q1("health")["ok"] == 1})


@bp.post("/auth/login")
def login():
    data = get_json()
    require(data, "email", "password")
    user = q1("login", email=str(data["email"]).strip().lower())
    if user is None or user["role"] is None or not check_password(str(data["password"]), user["password_hash"]):
        raise ApiError(401, "INVALID_CREDENTIALS", "E-mail or password is wrong.")
    if user["company_status"] == "rejected":
        raise ApiError(403, "ACCOUNT_REJECTED", "The registration of this company was rejected by an administrator.")
    if user["account_status"] == "pending":
        raise ApiError(403, "ACCOUNT_PENDING", "Your company account is waiting for administrator approval.")
    if user["account_status"] == "suspended":
        raise ApiError(403, "ACCOUNT_SUSPENDED", "Your account has been suspended. Please contact the administrator.")
    name = q1("login_display_name", user_id=user["user_id"])["display_name"]
    start_session({"user_id": user["user_id"], "role": user["role"], "email": user["email"], "display_name": name})
    return jsonify(current_user())


@bp.post("/auth/logout")
def logout():
    end_session()
    return "", 204


@bp.get("/auth/me")
@login_required
def me():
    return jsonify(current_user())


@bp.get("/auth/email-taken")
def email_taken():
    email = clean_email(request.args.get("email"))
    return jsonify({"email_taken": q1("email_taken", email=email)["email_taken"]})


@bp.post("/auth/register/customer")
def register_customer():
    data = get_json()
    email = clean_email(data.get("email"))
    password = check_new_password(data.get("password"))
    values = {
        "first_name": clean_text(data, "first_name", "First name", 60),
        "last_name": clean_text(data, "last_name", "Last name", 60),
        "date_of_birth": clean_birth_date(data.get("date_of_birth")),
        "gender": clean_gender(data.get("gender")),
        "nationality": clean_text(data, "nationality", "Nationality", 60, required=False),
    }
    phone = clean_phone(data.get("phone_number"))
    _email_free(email)
    with tx():                                   # design report: register_customer (one transaction)
        uid = q1("insert_app_user", email=email, password_hash=hash_password(password),
                 account_status="active")["user_id"]
        q1("insert_customer", user_id=uid, **values)
        q1("insert_user_phone", user_id=uid, phone_number=phone)
    start_session({"user_id": uid, "role": "customer", "email": email,
                   "display_name": f"{values['first_name']} {values['last_name']}"})
    return jsonify({"user_id": uid, **current_user()}), 201


@bp.post("/auth/register/company")
def register_company():
    data = get_json()
    email = clean_email(data.get("email"))
    password = check_new_password(data.get("password"))
    tax = re.sub(r"\s", "", str(data.get("tax_number") or ""))
    if not TAX_RE.match(tax):
        raise ApiError(400, "VALIDATION", "Tax number must have exactly 10 digits.")
    values = {
        "company_name": clean_text(data, "company_name", "Company name", 120),
        "tax_number": tax,
        "street": clean_text(data, "street", "Street", 120, required=False),
        "city": clean_text(data, "city", "City", 60),
        "country": clean_text(data, "country", "Country", 60),
        "website": clean_text(data, "website", "Website", 120, required=False),
    }
    phone = clean_phone(data.get("phone_number"), required=False)
    _email_free(email)
    with tx():                                   # design report: register_company (one transaction)
        uid = q1("insert_app_user", email=email, password_hash=hash_password(password),
                 account_status="pending")["user_id"]
        q1("insert_company", user_id=uid, **values)
        if phone:
            q1("insert_user_phone", user_id=uid, phone_number=phone)
    return jsonify({"user_id": uid, "account_status": "pending"}), 201
