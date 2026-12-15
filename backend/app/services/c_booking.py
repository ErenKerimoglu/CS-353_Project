"""Part C – booking service: price quote and the booking transaction (PART_C §C2).

The HTTP layer (routes/bookings.py) only parses the request and calls these functions:

    req = parse_booking_request(get_json())
    result = create_booking(req, customer_id)          # dict for the 201 response

Database rules (capacity, seat, refund, points) are enforced by triggers and constraints; their errors
propagate unchanged and are translated by app/errors.py (SEAT_TAKEN, FARE_FULL, INSUFFICIENT_POINTS, …).
"""
from decimal import Decimal

from psycopg import errors as pg

from ..db import q, q1, tx
from ..errors import ApiError
from . import loyalty
from .c_booking_rules import (
    BookingRequest, assign_seats, check_itinerary, distribute_discount, money, new_pnr, ticket_no,
)

PNR_ATTEMPTS = 5


# ------------------------------------------------------------------ shared steps --

def load_segments(req: BookingRequest) -> list[dict]:
    """segment_info of every segment, in segment order. 404 unknown trip, 409 TRIP_NOT_BOOKABLE."""
    infos = []
    for s in req.segments:
        info = q1("segment_info", trip_id=s.trip_id)
        if info is None:
            raise ApiError(404, "NOT_FOUND", f"Trip {s.trip_id} does not exist.")
        if not info["bookable"]:
            raise ApiError(409, "TRIP_NOT_BOOKABLE",
                           f"Trip {info['trip_code']} can no longer be booked (departed, cancelled or not offered).")
        infos.append(info)
    check_itinerary(req.trip_type, infos)
    return infos


def fare_prices(req: BookingRequest, lock: bool) -> dict[int, Decimal]:
    """Price of every segment's fare (segment_no -> price). With lock=True the fare rows are locked
    (FOR UPDATE) in a fixed order, which serialises parallel bookings of the same fare."""
    query = "lock_fare_for_booking" if lock else "fare_price"
    by_fare = {}
    for trip_id, fare_class in sorted({(s.trip_id, s.fare_class) for s in req.segments}):
        row = q1(query, trip_id=trip_id, fare_class=fare_class)
        if row is None:
            raise ApiError(400, "VALIDATION", f"Trip {trip_id} has no {fare_class} fare.")
        by_fare[(trip_id, fare_class)] = money(row["price"])
    return {s.segment_no: by_fare[(s.trip_id, s.fare_class)] for s in req.segments}


def price_tickets(req: BookingRequest, prices: dict[int, Decimal]) -> dict:
    """Ticket lines (ticket order), subtotal, discount and total. 400 INVALID_DISCOUNT for a bad code."""
    n = len(req.passengers)
    lines = [{"ticket_no": ticket_no(s.segment_no, i, n), "segment_no": s.segment_no, "trip_id": s.trip_id,
              "fare_class": s.fare_class, "passenger_index": i - 1, "passenger": p.full_name,
              "price": prices[s.segment_no]}
             for s in req.segments for i, p in enumerate(req.passengers, start=1)]
    subtotal = sum((ln["price"] for ln in lines), Decimal("0"))
    discount_id, discount = None, Decimal("0.00")
    if req.discount_code:
        row = q1("check_discount", code=req.discount_code, subtotal=subtotal, trip_id=req.segments[0].trip_id)
        if row is None:
            raise ApiError(400, "INVALID_DISCOUNT",
                           "This discount code is not valid for this booking (unknown, expired, used up, "
                           "minimum amount not reached or another company's code).")
        discount_id, discount = row["discount_id"], money(row["discount_amount"])
    for ln, paid in zip(lines, distribute_discount([ln["price"] for ln in lines], discount)):
        ln["price_paid"] = paid
    return {"lines": lines, "subtotal": subtotal, "discount_id": discount_id,
            "discount_amount": discount, "total_price": subtotal - discount}


def check_waitlist_offer(req: BookingRequest, customer_id: int) -> dict | None:
    """Rule 8: an open, unexpired offer of this customer for one of the booked fares."""
    if req.waitlist_entry_id is None:
        return None
    entry = q1("waitlist_entry_for_booking", entry_id=req.waitlist_entry_id, user_id=customer_id)
    booked = {(s.trip_id, s.fare_class) for s in req.segments}
    if entry is None or not entry["offer_valid"] or (entry["trip_id"], entry["fare_class"]) not in booked:
        raise ApiError(409, "OFFER_NOT_VALID", "This waiting-list offer is no longer valid.")
    return entry


# ------------------------------------------------------------------ quote --

def quote(req: BookingRequest) -> dict:
    """Prices of a booking without writing anything (POST /api/bookings/quote)."""
    load_segments(req)
    priced = price_tickets(req, fare_prices(req, lock=False))
    return {
        "subtotal": priced["subtotal"],
        "discount_amount": priced["discount_amount"],
        "total_price": priced["total_price"],
        "per_ticket": [{k: ln[k] for k in ("ticket_no", "segment_no", "trip_id", "fare_class", "passenger",
                                           "price", "price_paid")} for ln in priced["lines"]],
    }


# ------------------------------------------------------------------ booking --

def create_booking(req: BookingRequest, customer_id: int) -> dict:
    """Run the booking transaction; a PNR collision retries the whole transaction with a new PNR."""
    for attempt in range(PNR_ATTEMPTS):
        try:
            with tx():
                return _book(req, customer_id, new_pnr())
        except pg.UniqueViolation as e:
            if e.diag.constraint_name != "booking_pnr_code_key" or attempt == PNR_ATTEMPTS - 1:
                raise
    raise AssertionError("unreachable")


def _book(req: BookingRequest, customer_id: int, pnr: str) -> dict:
    """The exact order of PART_C §C2 'Transaction'. Must run inside tx()."""
    infos = load_segments(req)
    prices = fare_prices(req, lock=True)
    entry = check_waitlist_offer(req, customer_id)
    priced = price_tickets(req, prices)

    # 1. booking row
    booking_id = q1("insert_booking", customer_id=customer_id, pnr_code=pnr, trip_type=req.trip_type,
                    discount_id=priced["discount_id"], discount_amount=priced["discount_amount"])["booking_id"]

    # 2. one ticket per segment and passenger, every ticket gets a seat
    seat_of = {}
    for s, info in zip(req.segments, infos):
        free = [r["seat_no"] for r in q("free_seats", trip_id=s.trip_id, fare_class=s.fare_class)]
        chosen = assign_seats([p.seats[s.segment_no] for p in req.passengers], free, s.trip_id, s.fare_class)
        for i, seat in enumerate(chosen):
            seat_of[(s.segment_no, i)] = (info["vehicle_id"], seat)
    for ln in priced["lines"]:
        p = req.passengers[ln["passenger_index"]]
        vehicle_id, seat = seat_of[(ln["segment_no"], ln["passenger_index"])]
        q("insert_ticket", booking_id=booking_id, ticket_no=ln["ticket_no"], segment_no=ln["segment_no"],
          trip_id=ln["trip_id"], fare_class=ln["fare_class"], seat_vehicle_id=vehicle_id, seat_no=seat,
          first_name=p.first_name, last_name=p.last_name, birth_date=p.birth_date,
          passenger_type=p.passenger_type, price_paid=ln["price_paid"])
        ln["seat_no"] = seat

    # 3. loyalty points as part of the payment
    total = priced["total_price"]
    points_value = Decimal("0.00")
    redeem = req.payment.redeem
    if redeem:
        points_value = money(loyalty.redeem(redeem.membership_no, customer_id, booking_id, redeem.points))
        if points_value > total:
            raise ApiError(400, "VALIDATION", "The points are worth more than the amount to pay.")

    # 4. card charge for the rest (simulated payment; card data is never stored)
    charged = total - points_value
    if charged > 0:
        if req.payment.card is None:
            raise ApiError(400, "VALIDATION", "Card details are required for the amount to pay.")
        q("insert_charge", booking_id=booking_id, amount=charged, method=req.payment.method,
          transaction_ref=f"TX-{pnr}")

    # 5.–6. confirm and notify
    q("confirm_booking", booking_id=booking_id)
    q("confirm_tickets", booking_id=booking_id)
    q("booking_confirmed_notification", customer_id=customer_id, pnr_code=pnr, booking_id=booking_id)

    # 7. earn points (trg_update_tier upgrades the tier)
    points_earned = loyalty.earn_for_booking(booking_id)

    # 8. close the waiting-list offer this booking answers
    if entry is not None:
        q("accept_offer", entry_id=entry["entry_id"])

    return {
        "booking_id": booking_id,
        "pnr_code": pnr,
        "subtotal": priced["subtotal"],
        "discount_amount": priced["discount_amount"],
        "total_price": total,
        "points_value": points_value,
        "charged_amount": charged,
        "points_earned": points_earned,
        "tickets": [{"ticket_no": ln["ticket_no"], "segment_no": ln["segment_no"], "trip_id": ln["trip_id"],
                     "fare_class": ln["fare_class"], "seat_no": ln["seat_no"], "passenger": ln["passenger"],
                     "price_paid": ln["price_paid"]} for ln in priced["lines"]],
    }
