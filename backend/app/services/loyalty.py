"""Loyalty service used by the booking code (contract §4.7). OWNER: Part E.

Part C calls these inside its own `with tx():` while creating a booking, so none of them opens a
transaction of its own: if anything fails, the caller's whole booking is rolled back.
The balance check and the tier upgrade are done by the database (trg_check_redeem, trg_update_tier).
Both redeem and earn first lock the customer's membership rows, so two simultaneous bookings of the same customer
are serialised: the second one sees the first one's points (no double spending, no transaction_no collision).
"""
from ..db import q, q1
from ..errors import ApiError


def eligible_memberships(customer_id: int, trip_ids: list[int]) -> list[dict]:
    """Memberships of the customer in active programs of companies that operate one of trip_ids.
    Returns [{"membership_no", "program_name", "company_name", "tier_name", "points_balance", "point_value"}]."""
    if not trip_ids:
        return []
    return q("eligible_memberships", customer_id=customer_id, trip_ids=list(trip_ids))


def redeem(membership_no: int, customer_id: int, booking_id: int, points: int) -> float:
    """Inside the caller's tx(): redeem `points` of the membership for the booking
    (point_transaction 'redeem' + payment with method 'points'). Returns the TRY value of the points.

    400 VALIDATION        points is not a positive integer, or the program does not cover the booking
    404 NOT_FOUND         the membership does not exist or is not the customer's
    409 INSUFFICIENT_POINTS  raised by trg_check_redeem (database error, translated by app.errors)
    """
    if isinstance(points, bool) or not isinstance(points, int) or points <= 0:
        raise ApiError(400, "VALIDATION", "Points to redeem must be a positive whole number.")

    q("lock_memberships_of_customer", customer_id=customer_id)      # see the comment in e_loyalty.sql
    if q1("membership_owner", membership_no=membership_no, customer_id=customer_id) is None:
        raise ApiError(404, "NOT_FOUND", "Loyalty membership not found.")

    match = q1("membership_booking_match", membership_no=membership_no, booking_id=booking_id)
    if not match or not match["ok"]:
        raise ApiError(400, "VALIDATION", "Points of this program cannot be used for this booking.")

    q("insert_redeem_tx", membership_no=membership_no, booking_id=booking_id, points=points)
    payment = q1("insert_points_payment", membership_no=membership_no, booking_id=booking_id, points=points)
    return round(float(payment["amount"]), 2)


def earn_for_booking(booking_id: int) -> int:
    """Inside the caller's tx(): add 'earn' point transactions for a confirmed booking.
    Returns the number of points earned (0 if the customer has no matching membership)."""
    q("lock_memberships_of_booking", booking_id=booking_id)
    return sum(int(r["points"]) for r in q("earn_points", booking_id=booking_id))
