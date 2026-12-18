"""Error handling (contract §4.5). Every error response has the body

    {"error": {"code": "SEAT_TAKEN", "message": "human readable text", "hint": null}}

Raise ApiError for your own checks:  raise ApiError(400, "VALIDATION", "Passengers must be 1-9")
Database errors raised by constraints and triggers are translated automatically.
"""
import logging

from flask import jsonify
from psycopg import errors as pg
from werkzeug.exceptions import HTTPException

log = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, hint: str | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.hint = status, code, message, hint


def error_response(status, code, message, hint=None):
    return jsonify({"error": {"code": code, "message": message, "hint": hint}}), status


# unique / exclusion constraint name -> (status, code, message)
CONSTRAINT_ERRORS = {
    "ux_active_seat_per_trip": (409, "SEAT_TAKEN", "This seat has just been taken. Please choose another seat."),
    "app_user_email_key": (409, "EMAIL_TAKEN", "An account with this e-mail address already exists."),
    "ux_active_waitlist_entry": (409, "ALREADY_WAITLISTED", "You are already on the waiting list for this fare."),
    "membership_customer_id_program_id_key": (409, "ALREADY_MEMBER", "You are already a member of this program."),
    "review_customer_id_trip_id_key": (409, "ALREADY_REVIEWED", "You have already reviewed this trip."),
    "ex_vehicle_no_overlap": (409, "VEHICLE_BUSY", "This vehicle already operates another trip at that time."),
    "company_company_name_key": (409, "DUPLICATE", "A company with this name is already registered."),
    "company_tax_number_key": (409, "DUPLICATE", "A company with this tax number is already registered."),
    "user_phone_pkey": (409, "DUPLICATE", "This phone number is already on your account."),
}


def translate_db_error(e: pg.Error):
    """Map a psycopg error to (status, code, message, hint)."""
    diag = e.diag
    constraint = diag.constraint_name
    primary = diag.message_primary or str(e)
    hint = diag.message_hint

    if isinstance(e, (pg.UniqueViolation, pg.ExclusionViolation)):
        if constraint in CONSTRAINT_ERRORS:
            return (*CONSTRAINT_ERRORS[constraint], None)
        return 409, "DUPLICATE", f"A record with these values already exists ({constraint}).", None
    if isinstance(e, pg.RaiseException):          # RAISE EXCEPTION inside a trigger / function
        if hint == "join_waitlist":
            return 409, "FARE_FULL", primary, "join_waitlist"
        if primary.startswith("Insufficient points"):
            return 409, "INSUFFICIENT_POINTS", primary, None
        return 409, "RULE_VIOLATION", primary, hint
    if isinstance(e, pg.CheckViolation):
        return 400, "INVALID_DATA", f"Invalid value ({constraint}).", None
    if isinstance(e, pg.ForeignKeyViolation):
        return 400, "INVALID_REFERENCE", f"Referenced record does not exist or is still in use ({constraint}).", None
    if isinstance(e, pg.NotNullViolation):
        return 400, "INVALID_DATA", f"Missing value: {diag.column_name}.", None
    if isinstance(e, (pg.InvalidDatetimeFormat, pg.InvalidTextRepresentation, pg.DatetimeFieldOverflow,
                      pg.NumericValueOutOfRange, pg.StringDataRightTruncation)):
        return 400, "INVALID_DATA", primary, None
    return None


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def _api_error(e: ApiError):
        return error_response(e.status, e.code, e.message, e.hint)

    @app.errorhandler(pg.Error)
    def _db_error(e: pg.Error):
        mapped = translate_db_error(e)
        if mapped is None:
            log.exception("unhandled database error")
            return error_response(500, "INTERNAL", "Database error.")
        return error_response(*mapped)

    @app.errorhandler(HTTPException)
    def _http_error(e: HTTPException):
        codes = {400: "VALIDATION", 401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND",
                 405: "METHOD_NOT_ALLOWED"}
        return error_response(e.code, codes.get(e.code, "HTTP_ERROR"), e.description or e.name)

    @app.errorhandler(Exception)
    def _unexpected(e: Exception):
        log.exception("unhandled error")
        return error_response(500, "INTERNAL", "Unexpected server error.")
