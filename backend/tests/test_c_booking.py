"""Part C – booking endpoint tests (POST /api/bookings, POST /api/bookings/quote).

Seed data used: trip 1 Ankara->Istanbul bus (4 economy seats 1A 1B 2A 2B, 650 TRY), trip 2 the return bus,
trip 3 Ankara->Istanbul flight, trip 4 Istanbul->Izmir flight (same airport, 105 min later), trip 5 past.
STUDENT10 = 10 % of Anadolu Bus (trips 1, 2).
"""
import threading
from decimal import Decimal

import pytest

from app.services import c_booking

from .c_helpers import CARD, booking, count, err, passenger


# ------------------------------------------------------------------ success paths --

def test_one_way_two_passengers(reset_db, as_customer, sql):
    r = as_customer.post("/api/bookings", json=booking(passengers=[
        passenger(seats={"1": "2A"}), passenger("Ali", "Doe", "2015-06-01", "child")]))
    assert r.status_code == 201, r.get_json()
    b = r.get_json()
    assert len(b["pnr_code"]) == 6 and b["total_price"] == 1300 and b["charged_amount"] == 1300
    assert [t["seat_no"] for t in b["tickets"]] == ["2A", "1A"]                  # 2nd passenger auto-assigned
    bid = b["booking_id"]
    assert sql("SELECT booking_status FROM booking WHERE booking_id=%s", (bid,))[0]["booking_status"] == "confirmed"
    assert {t["ticket_status"] for t in sql("SELECT ticket_status FROM ticket WHERE booking_id=%s", (bid,))} == {"confirmed"}
    pay = sql("SELECT amount, payment_type, transaction_ref FROM payment WHERE booking_id=%s", (bid,))
    assert pay == [{"amount": Decimal("1300.00"), "payment_type": "charge", "transaction_ref": f"TX-{b['pnr_code']}"}]
    assert sql("SELECT COUNT(*) AS n FROM booking_notification WHERE booking_id=%s AND event_type='confirmed'",
               (bid,))[0]["n"] == 1
    taken = sql("SELECT seat_no FROM ticket WHERE trip_id=1 AND ticket_status IN ('reserved','confirmed') ORDER BY 1")
    assert [t["seat_no"] for t in taken] == ["1A", "2A"]


def test_round_trip_with_discount(reset_db, as_customer, sql):
    r = as_customer.post("/api/bookings", json=booking(
        "round_trip", (1, 2), passengers=[passenger(), passenger("Ali", "Doe", "2015-06-01", "child")],
        discount_code="student10"))
    assert r.status_code == 201, r.get_json()
    b = r.get_json()
    assert (b["subtotal"], b["discount_amount"], b["total_price"]) == (2600, 260, 2340)
    paid = sql("SELECT price_paid FROM ticket WHERE booking_id=%s", (b["booking_id"],))
    assert sum(p["price_paid"] for p in paid) == Decimal("2340.00")
    assert all(p["price_paid"] == p["price_paid"].quantize(Decimal("0.01")) for p in paid)
    assert sorted(t["ticket_no"] for t in b["tickets"]) == [1, 2, 3, 4]
    assert sql("SELECT discount_amount FROM booking WHERE booking_id=%s",
               (b["booking_id"],))[0]["discount_amount"] == Decimal("260.00")


def test_two_leg(reset_db, as_customer):
    r = as_customer.post("/api/bookings", json=booking("two_leg", (3, 4)))
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["total_price"] == 2500


def test_business_class_seat(reset_db, as_customer):
    r = as_customer.post("/api/bookings", json=booking(trips=(3,), classes=["business"]))
    assert r.status_code == 201
    assert r.get_json()["tickets"][0]["seat_no"] in ("1A", "1C")


def test_pnr_collision_is_retried(reset_db, as_customer, monkeypatch):
    pnrs = iter(["PAST01", "NEW001"])                                             # PAST01 exists in the seed
    monkeypatch.setattr(c_booking, "new_pnr", lambda: next(pnrs))
    r = as_customer.post("/api/bookings", json=booking())
    assert r.status_code == 201 and r.get_json()["pnr_code"] == "NEW001"


def test_quote_writes_nothing(reset_db, as_customer, sql):
    before = count(sql, "booking")
    r = as_customer.post("/api/bookings/quote", json=booking(
        "round_trip", (1, 2), passengers=[passenger(), passenger("Ali")], discount_code="STUDENT10", payment=None))
    assert r.status_code == 200, r.get_json()
    qd = r.get_json()
    assert (qd["subtotal"], qd["discount_amount"], qd["total_price"]) == (2600, 260, 2340)
    assert len(qd["per_ticket"]) == 4 and sum(t["price_paid"] for t in qd["per_ticket"]) == 2340
    assert count(sql, "booking") == before


# ------------------------------------------------------------------ validation --

@pytest.mark.parametrize("body", [
    booking("two_leg", (4, 3)),                                                   # wrong order
    booking("round_trip", (1, 1)),                                                # same direction
    booking("round_trip", (1, 3)),                                                # second trip not a return
    booking(passengers=[passenger(seats={"1": "1A"}), passenger("Ali", seats={"1": "1A"})]),
    booking(passengers=[passenger()] * 10),
    booking(trips=(1,), classes=["business"]),                                    # bus has no business fare
    booking(payment={**CARD, "card_number": "4111111111111112"}),
    booking(payment={"method": "credit_card"}),                                   # no card for a charge
])
def test_invalid_requests_write_nothing(reset_db, as_customer, sql, body):
    before = count(sql, "booking")
    r = as_customer.post("/api/bookings", json=body)
    assert r.status_code == 400, r.get_json()
    assert count(sql, "booking") == before


def test_invalid_discount(reset_db, as_customer):
    assert err(as_customer.post("/api/bookings", json=booking(discount_code="NOPE"))) == (400, "INVALID_DISCOUNT")
    # STUDENT10 belongs to Anadolu Bus, trip 3 is a Skyline flight
    assert err(as_customer.post("/api/bookings", json=booking(trips=(3,), discount_code="STUDENT10"))) \
        == (400, "INVALID_DISCOUNT")


def test_past_and_unknown_trips(reset_db, as_customer):
    assert err(as_customer.post("/api/bookings", json=booking(trips=(5,)))) == (409, "TRIP_NOT_BOOKABLE")
    assert err(as_customer.post("/api/bookings", json=booking(trips=(999999,)))) == (404, "NOT_FOUND")


def test_only_customers_can_book(client, as_company):
    assert client.post("/api/bookings", json=booking()).status_code == 401
    assert as_company.post("/api/bookings", json=booking()).status_code == 403


# ------------------------------------------------------------------ database rules --

def test_taken_seat_rolls_back(reset_db, as_customer, as_customer2, sql):
    assert as_customer2.post("/api/bookings", json=booking(
        passengers=[passenger("Ali", "Demir", seats={"1": "1A"})])).status_code == 201
    before, payments_before = count(sql, "booking"), count(sql, "payment")
    r = as_customer.post("/api/bookings", json=booking(
        passengers=[passenger(seats={"1": "2A"}), passenger("Ali", seats={"1": "1A"})]))
    assert err(r) == (409, "SEAT_TAKEN")
    assert count(sql, "booking") == before and count(sql, "payment") == payments_before   # nothing written


def test_full_fare_suggests_waiting_list(reset_db, as_customer, as_customer2):
    four = [passenger(f"P{i}") for i in range(4)]
    assert as_customer2.post("/api/bookings", json=booking(passengers=four)).status_code == 201
    r = as_customer.post("/api/bookings", json=booking())
    assert err(r) == (409, "FARE_FULL") and r.get_json()["error"]["hint"] == "join_waitlist"
    assert r.get_json()["error"]["message"] == "Fare class economy of trip 1 is fully booked"


def test_seat_of_wrong_class_is_rejected(reset_db, as_customer):
    r = as_customer.post("/api/bookings", json=booking(trips=(3,), passengers=[passenger(seats={"1": "1A"})]))
    assert err(r) == (409, "RULE_VIOLATION")                                      # 1A is a business seat


def _anadolu_membership(sql):
    """Jane's membership in Anadolu Club (the program of the company running trip 1), from Part E's seed."""
    return sql("""SELECT m.membership_no FROM membership m JOIN loyalty_program lp ON lp.program_id = m.program_id
                  JOIN company c ON c.user_id = lp.company_id
                  WHERE m.customer_id = 4 AND c.company_name = 'Anadolu Bus'""")[0]["membership_no"]


def test_points_pay_part_of_the_booking(reset_db, as_customer, sql):
    no = _anadolu_membership(sql)
    r = as_customer.post("/api/bookings", json=booking(payment={**CARD, "redeem": {"membership_no": no, "points": 100}}))
    assert r.status_code == 201, r.get_json()
    body = r.get_json()
    assert body["points_value"] > 0 and body["charged_amount"] == round(body["total_price"] - body["points_value"], 2)
    methods = sql("SELECT payment_method FROM payment WHERE booking_id = %s ORDER BY payment_id", [body["booking_id"]])
    assert [m["payment_method"] for m in methods] == ["points", "credit_card"]


def test_too_many_points_roll_back_the_booking(reset_db, as_customer, sql):
    before = count(sql, "booking")
    r = as_customer.post("/api/bookings", json=booking(
        payment={**CARD, "redeem": {"membership_no": _anadolu_membership(sql), "points": 1_000_000}}))
    assert r.status_code in (400, 409) and count(sql, "booking") == before


def test_invalid_waitlist_offer(reset_db, as_customer):
    assert err(as_customer.post("/api/bookings", json=booking(waitlist_entry_id=12345))) == (409, "OFFER_NOT_VALID")


# ------------------------------------------------------------------ concurrency --

def test_parallel_bookings_never_oversell(reset_db, login, sql):
    """6 customers book one seat of the 4-seat bus at the same moment: exactly 4 succeed."""
    clients = [login(e) for e in ("jane@example.com", "ali@example.com", "zeynep@example.com") * 2]
    barrier, results = threading.Barrier(len(clients)), []

    def book(c):
        barrier.wait()
        results.append(c.post("/api/bookings", json=booking()).status_code)

    threads = [threading.Thread(target=book, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [201] * 4 + [409] * 2
    avail = sql("SELECT available_seats FROM v_fare_availability WHERE trip_id=1 AND fare_class='economy'")
    assert avail[0]["available_seats"] == 0
