"""Loyalty service used by the booking code (contract §4.7).

OWNER: Part E. These are STUBS created by Part A so that Part C can call them before Part E is merged.
Part E replaces the bodies – the function names, parameters and return types must stay exactly the same.
"""
from ..errors import ApiError


def eligible_memberships(customer_id: int, trip_ids: list[int]) -> list[dict]:
    """Memberships of the customer in active programs of companies that operate one of trip_ids.
    Returns [{"membership_no", "program_name", "company_name", "points_balance", "point_value"}]."""
    return []


def redeem(membership_no: int, customer_id: int, booking_id: int, points: int) -> float:
    """Inside the caller's tx(): redeem `points` of the membership for the booking
    (point_transaction 'redeem' + payment with method 'points'). Returns the TRY value of the points."""
    raise ApiError(400, "VALIDATION", "Loyalty points are not available yet.")


def earn_for_booking(booking_id: int) -> int:
    """Inside the caller's tx(): add 'earn' point transactions for a confirmed booking.
    Returns the number of points earned (0 if the customer has no matching membership)."""
    return 0
