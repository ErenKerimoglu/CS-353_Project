"""Part C – my reservations, booking detail, refund preview and cancellation.

Policy 1 (Anadolu Bus, trips 1 and 2): >= 24 h before -> 100 %, fee 0;  >= 3 h -> 50 %, fee 10 TRY.
Seed booking 1 (PNR PAST01) is Jane's past trip 5.
"""
import threading
from decimal import Decimal

from .c_helpers import book, err, passenger


def move_trip_1(sql, hours_from_now):
    sql("UPDATE trip SET departure_time = date_trunc('minute', now()::timestamp) + make_interval(hours => %s), "
        "arrival_time = date_trunc('minute', now()::timestamp) + make_interval(hours => %s) WHERE trip_id = 1",
        (hours_from_now, hours_from_now + 5))


# ------------------------------------------------------------------ list & detail --

def test_list_active_and_past(reset_db, as_customer):
    b = book(as_customer)
    active = as_customer.get("/api/bookings?period=active").get_json()["items"]
    assert [x["pnr_code"] for x in active] == [b["pnr_code"]]
    assert active[0]["active_tickets"] == 1 and active[0]["total_price"] == 650
    past = as_customer.get("/api/bookings?period=past").get_json()["items"]
    past_codes = [x["pnr_code"] for x in past]                 # other seeds may add more past bookings
    assert "PAST01" in past_codes and b["pnr_code"] not in past_codes
    assert as_customer.get("/api/bookings").get_json()["items"][0]["pnr_code"] == b["pnr_code"]   # default active
    assert err(as_customer.get("/api/bookings?period=all")) == (400, "VALIDATION")


def test_detail(reset_db, as_customer):
    b = book(as_customer, trip_type="round_trip", trips=(1, 2),
             passengers=[passenger(), passenger("Ali", "Doe", "2015-06-01", "child")], discount_code="STUDENT10")
    d = as_customer.get(f"/api/bookings/{b['booking_id']}").get_json()
    assert d["pnr_code"] == b["pnr_code"] and d["discount_code"] == "STUDENT10" and d["discount_amount"] == 260
    assert d["total_price"] == 2340 and d["period"] == "active"
    assert [(t["segment_no"], t["ticket_no"]) for t in d["tickets"]] == [(1, 1), (1, 2), (2, 3), (2, 4)]
    t = d["tickets"][0]
    assert t["trip_id"] == 1 and t["route"] == "Ankara - Istanbul" and t["seat_no"] and t["passenger_type"] == "adult"
    assert [(p["payment_type"], p["amount"]) for p in d["payments"]] == [("charge", 2340)]
    assert d["cancellations"] == []


def test_detail_of_someone_else_or_unknown_is_404(reset_db, as_customer, as_customer2):
    b = book(as_customer)
    assert err(as_customer2.get(f"/api/bookings/{b['booking_id']}")) == (404, "NOT_FOUND")
    assert err(as_customer.get("/api/bookings/999999")) == (404, "NOT_FOUND")
    assert err(as_customer2.get(f"/api/bookings/{b['booking_id']}/refund-preview")) == (404, "NOT_FOUND")


# ------------------------------------------------------------------ refund preview --

def test_refund_preview_full_refund(reset_db, as_customer):
    b = book(as_customer)
    p = as_customer.get(f"/api/bookings/{b['booking_id']}/refund-preview").get_json()
    item = p["items"][0]
    assert item["refund_percentage"] == 100 and item["cancellation_fee"] == 0 and item["refund_amount"] == 650
    assert isinstance(item["hours_left"], int) and item["hours_left"] > 24
    assert p["refund_total"] == 650


def test_refund_rule_depends_on_time_left(reset_db, as_customer, sql):
    b = book(as_customer)
    move_trip_1(sql, 10)                                                          # 10 h before departure
    item = as_customer.get(f"/api/bookings/{b['booking_id']}/refund-preview").get_json()["items"][0]
    assert (item["rule_no"], item["refund_percentage"], item["cancellation_fee"]) == (2, 50, 10)
    assert item["refund_amount"] == 315                                           # 650 * 50 % - 10
    move_trip_1(sql, 2)                                                           # under 3 h: no rule applies
    item = as_customer.get(f"/api/bookings/{b['booking_id']}/refund-preview").get_json()["items"][0]
    assert item["rule_no"] is None and item["refund_amount"] == 0


def test_refund_preview_of_past_booking_is_empty(reset_db, as_customer):
    p = as_customer.get("/api/bookings/1/refund-preview").get_json()
    assert p == {"items": [], "refund_total": 0}


# ------------------------------------------------------------------ cancellation --

def test_cancel_refunds_and_frees_seats(reset_db, as_customer, sql):
    b = book(as_customer, passengers=[passenger(), passenger("Ali")])
    bid = b["booking_id"]
    r = as_customer.post(f"/api/bookings/{bid}/cancel", json={"reason": "  Change of plans "})
    assert r.status_code == 200, r.get_json()
    assert r.get_json() == {"booking_id": bid, "cancelled_tickets": [1, 2], "refund_total": 1300}

    d = as_customer.get(f"/api/bookings/{bid}").get_json()
    assert d["booking_status"] == "cancelled" and d["active_tickets"] == 0 and d["period"] == "past"
    assert {t["ticket_status"] for t in d["tickets"]} == {"cancelled"}
    assert sorted((p["payment_type"], p["amount"]) for p in d["payments"]) == \
        [("charge", 1300), ("refund", 650), ("refund", 650)]
    assert [(c["ticket_no"], c["reason"], c["caused_by_trip_cancellation"]) for c in d["cancellations"]] == \
        [(1, "Change of plans", False), (2, "Change of plans", False)]
    free = sql("SELECT available_seats FROM v_fare_availability WHERE trip_id = 1 AND fare_class = 'economy'")
    assert free[0]["available_seats"] == 4
    notes = sql("SELECT COUNT(*) AS n FROM cancellation_notification cn JOIN cancellation c "
                "ON c.cancellation_id = cn.cancellation_id WHERE c.booking_id = %s", (bid,))
    assert notes[0]["n"] == 2
    past = [x["pnr_code"] for x in as_customer.get("/api/bookings?period=past").get_json()["items"]]
    assert b["pnr_code"] in past


def test_cancel_with_fee_and_zero_refund(reset_db, as_customer, sql):
    b = book(as_customer)
    move_trip_1(sql, 2)                                                           # no rule -> refund 0
    r = as_customer.post(f"/api/bookings/{b['booking_id']}/cancel", json={})
    assert r.status_code == 200 and r.get_json()["refund_total"] == 0
    pays = sql("SELECT payment_type FROM payment WHERE booking_id = %s", (b["booking_id"],))
    assert [p["payment_type"] for p in pays] == ["charge"]                         # no refund row for 0 TRY


def test_cancel_errors(reset_db, as_customer, as_customer2):
    b = book(as_customer)
    assert err(as_customer2.post(f"/api/bookings/{b['booking_id']}/cancel", json={})) == (404, "NOT_FOUND")
    assert as_customer.post(f"/api/bookings/{b['booking_id']}/cancel", json={}).status_code == 200
    assert err(as_customer.post(f"/api/bookings/{b['booking_id']}/cancel", json={})) == (409, "NOTHING_TO_CANCEL")
    assert err(as_customer.post("/api/bookings/1/cancel", json={})) == (409, "NOTHING_TO_CANCEL")   # past trip
    assert err(as_customer.post("/api/bookings/999999/cancel", json={})) == (404, "NOT_FOUND")
    assert err(as_customer.post(f"/api/bookings/{b['booking_id']}/cancel", json={"reason": 5})) == (400, "VALIDATION")


def test_parallel_cancellations_refund_once(reset_db, login, sql):
    owner = login("jane@example.com")
    bid = book(owner, passengers=[passenger(), passenger("Ali")])["booking_id"]
    clients = [login("jane@example.com") for _ in range(4)]
    barrier, codes = threading.Barrier(len(clients)), []

    def cancel(c):
        barrier.wait()
        r = c.post(f"/api/bookings/{bid}/cancel", json={})
        codes.append(r.status_code if r.status_code == 200 else err(r))

    threads = [threading.Thread(target=cancel, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    # the database alone already prevents a double refund (UNIQUE (booking_id, ticket_no));
    # the booking lock makes the losers get the clear NOTHING_TO_CANCEL instead of a DUPLICATE error
    assert codes.count(200) == 1 and codes.count((409, "NOTHING_TO_CANCEL")) == 3
    refunds = sql("SELECT SUM(amount) AS s, COUNT(*) AS n FROM payment "
                  "WHERE booking_id = %s AND payment_type = 'refund'", (bid,))[0]
    assert refunds["n"] == 2 and refunds["s"] == Decimal("1300.00")
    assert sql("SELECT COUNT(*) AS n FROM cancellation WHERE booking_id = %s", (bid,))[0]["n"] == 2
