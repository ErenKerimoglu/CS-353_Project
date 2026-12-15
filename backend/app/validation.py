"""Small helpers for reading and checking request input. All raise ApiError(400, "VALIDATION", ...).

    data = get_json()                                   # dict (never None)
    require(data, "email", "password")                  # missing / empty fields -> 400
    n    = int_param("passengers", default=1, min_value=1, max_value=9)     # from the query string
    d    = date_value(data.get("birth_date"), "birth_date")                  # 'YYYY-MM-DD' -> date
    ids  = int_list_param("trip_ids")                   # "1,2" -> [1, 2]
"""
from datetime import date, datetime

from flask import request

from .errors import ApiError


def get_json() -> dict:
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ApiError(400, "VALIDATION", "Request body must be a JSON object.")
    return data


def require(data: dict, *fields: str):
    missing = [f for f in fields if data.get(f) in (None, "", [])]
    if missing:
        raise ApiError(400, "VALIDATION", f"Missing field(s): {', '.join(missing)}.")


def _to_int(value, name, min_value=None, max_value=None):
    try:
        v = int(value)
    except (TypeError, ValueError):
        raise ApiError(400, "VALIDATION", f"'{name}' must be an integer.") from None
    if min_value is not None and v < min_value or max_value is not None and v > max_value:
        raise ApiError(400, "VALIDATION", f"'{name}' must be between {min_value} and {max_value}.")
    return v


def int_value(value, name, min_value=None, max_value=None):
    return _to_int(value, name, min_value, max_value)


def int_param(name, default=None, min_value=None, max_value=None, required=False):
    raw = request.args.get(name)
    if raw in (None, ""):
        if required:
            raise ApiError(400, "VALIDATION", f"Query parameter '{name}' is required.")
        return default
    return _to_int(raw, name, min_value, max_value)


def float_param(name, default=None):
    raw = request.args.get(name)
    if raw in (None, ""):
        return default
    try:
        return float(raw)
    except ValueError:
        raise ApiError(400, "VALIDATION", f"'{name}' must be a number.") from None


def str_param(name, default=None, required=False, choices=None):
    raw = request.args.get(name)
    if raw in (None, ""):
        if required:
            raise ApiError(400, "VALIDATION", f"Query parameter '{name}' is required.")
        return default
    if choices and raw not in choices:
        raise ApiError(400, "VALIDATION", f"'{name}' must be one of: {', '.join(choices)}.")
    return raw


def int_list_param(name, required=False) -> list[int]:
    raw = request.args.get(name)
    if raw in (None, ""):
        if required:
            raise ApiError(400, "VALIDATION", f"Query parameter '{name}' is required.")
        return []
    return [_to_int(x, name) for x in raw.split(",") if x.strip()]


def date_value(value, name) -> date:
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ApiError(400, "VALIDATION", f"'{name}' must be a date (YYYY-MM-DD).") from None


def date_param(name, required=False, default=None) -> date | None:
    raw = request.args.get(name)
    if raw in (None, ""):
        if required:
            raise ApiError(400, "VALIDATION", f"Query parameter '{name}' is required.")
        return default
    return date_value(raw, name)


def datetime_value(value, name) -> datetime:
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        raise ApiError(400, "VALIDATION", f"'{name}' must be a date-time (YYYY-MM-DDTHH:MM).") from None
