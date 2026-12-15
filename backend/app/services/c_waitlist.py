"""Part C – waiting list (PART_C §C2 "Other endpoints" and the expire-offers job).

Flow: a fare is full -> the customer joins (status 'waiting') -> a ticket of that fare is cancelled ->
trg_after_cancellation offers the seat to the earliest waiting customer ('offered', deadline +2 h,
notification) -> the customer books with waitlist_entry_id (entry 'booked', see c_booking) or the offer
expires (job below: 'expired', then the next waiting customers get an offer).
"""
from ..db import q, q1
from ..errors import ApiError
from ..validation import int_value
from .c_booking_rules import FARE_CLASSES, MAX_PASSENGERS


def join(customer_id: int, data: dict) -> dict:
    """Join the waiting list of a full fare. 409 ALREADY_WAITLISTED comes from ux_active_waitlist_entry."""
    trip_id = int_value(data.get("trip_id"), "trip_id", 1)
    fare_class = data.get("fare_class")
    if fare_class not in FARE_CLASSES:
        raise ApiError(400, "VALIDATION", f"fare_class must be one of: {', '.join(FARE_CLASSES)}.")
    requested = int_value(data.get("requested_seats", 1), "requested_seats", 1, MAX_PASSENGERS)

    trip = q1("segment_info", trip_id=trip_id)
    if trip is None:
        raise ApiError(404, "NOT_FOUND", f"Trip {trip_id} does not exist.")
    if not trip["bookable"]:
        raise ApiError(409, "TRIP_NOT_BOOKABLE", f"Trip {trip['trip_code']} can no longer be booked.")
    fare = q1("fare_seat_status", trip_id=trip_id, fare_class=fare_class)
    if fare is None:
        raise ApiError(400, "VALIDATION", f"Trip {trip_id} has no {fare_class} fare.")
    if fare["available_seats"] >= requested:
        raise ApiError(400, "VALIDATION",
                       f"{fare['available_seats']} seat(s) are still available – please book directly.")

    entry_id = q1("join_waitlist", customer_id=customer_id, trip_id=trip_id, fare_class=fare_class,
                  requested_seats=requested)["entry_id"]
    position = q1("waitlist_position", entry_id=entry_id)["queue_position"]
    return {"entry_id": entry_id, "queue_position": position}


def list_entries(customer_id: int) -> list[dict]:
    return q("my_waitlist", user_id=customer_id)


def open_offers(customer_id: int) -> list[dict]:
    return q("waitlist_offers", customer_id=customer_id)


def leave(customer_id: int, entry_id: int):
    if q1("leave_waitlist", entry_id=entry_id, user_id=customer_id) is None:
        raise ApiError(404, "NOT_FOUND", "No open waiting-list entry with this id.")


def expire_and_reoffer() -> None:
    """Background job body (runs inside tx()): expire unanswered offers, then offer the freed
    seats to the next waiting customers."""
    q("expire_offers")
    q("offer_next_after_expiry")
