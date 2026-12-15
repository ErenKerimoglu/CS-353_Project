"""Part C – my reservations: list, detail, refund preview and cancellation (PART_C §C2 "Other endpoints").

Ownership is checked in SQL (`customer_id = :user_id`); a booking of another customer behaves like a
missing one (404). The refund rules live in the database: the policy rule is chosen in SQL
(refund_preview / cancel_booking) and trg_check_refund + trg_after_cancellation do the rest.
"""
from decimal import Decimal

from ..db import q, q1, tx
from ..errors import ApiError

PERIODS = ("active", "past")
REASON_MAX = 500


def _not_found():
    return ApiError(404, "NOT_FOUND", "Booking not found.")


def list_reservations(customer_id: int, period: str) -> list[dict]:
    return q("my_reservations", customer_id=customer_id, period=period)


def get_booking(customer_id: int, booking_id: int) -> dict:
    """Booking header + tickets + payments + cancellations of one of the customer's bookings."""
    head = q1("booking_detail", booking_id=booking_id, user_id=customer_id)
    if head is None:
        raise _not_found()
    return {
        **head,
        "tickets": q("reservation_tickets", booking_id=booking_id),
        "payments": q("booking_payments", booking_id=booking_id),
        "cancellations": q("booking_cancellations", booking_id=booking_id),
    }


def _preview_rows(booking_id: int) -> list[dict]:
    rows = q("refund_preview", booking_id=booking_id)
    for r in rows:
        r["hours_left"] = int(r["hours_left"])
    return rows


def refund_preview(customer_id: int, booking_id: int) -> dict:
    """What a cancellation now would refund; empty items = nothing can be cancelled."""
    if q1("booking_detail", booking_id=booking_id, user_id=customer_id) is None:
        raise _not_found()
    items = _preview_rows(booking_id)
    return {"items": items, "refund_total": sum((r["refund_amount"] for r in items), Decimal("0.00"))}


def cancel_booking(customer_id: int, booking_id: int, reason: str | None) -> dict:
    """Cancel every active, not yet departed ticket of the booking with the policy refund.
    The booking row is locked first, so parallel cancellations refund only once."""
    if reason is not None:
        if not isinstance(reason, str):
            raise ApiError(400, "VALIDATION", "reason must be text.")
        reason = reason.strip()[:REASON_MAX] or None
    with tx():
        if q1("lock_customer_booking", booking_id=booking_id, user_id=customer_id) is None:
            raise _not_found()
        preview = _preview_rows(booking_id)
        if not preview:
            raise ApiError(409, "NOTHING_TO_CANCEL",
                           "This booking has no tickets that can still be cancelled.")
        q("cancel_booking", booking_id=booking_id, customer_id=customer_id, reason=reason)
        ticket_nos = {r["ticket_no"] for r in preview}
        done = [c for c in q("booking_cancellations", booking_id=booking_id) if c["ticket_no"] in ticket_nos]
    return {
        "booking_id": booking_id,
        "cancelled_tickets": sorted(ticket_nos),
        "refund_total": sum((c["refund_amount"] for c in done), Decimal("0.00")),
    }
