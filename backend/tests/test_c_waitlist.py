"""Part C – waiting list: join, positions, offers after a cancellation, booking an offer, leave, expiry job.

Trip 1 (bus) has 4 economy seats. Zeynep fills it with two bookings (3 + 1 seats), so cancelling the
1-seat booking frees exactly one seat.
"""
import pytest

from app.jobs import run_job_once
from app.services.c_waitlist import expire_and_reoffer

from .c_helpers import book, booking, err, passenger


@pytest.fixture
def full_trip_1(reset_db, login):
    """Fill trip 1; returns (zeynep_client, booking_of_3, booking_of_1)."""
    zeynep = login("zeynep@example.com")
    b3 = book(zeynep, passengers=[passenger("Zeynep", "Acar"), passenger("Can", "Acar"), passenger("Ece", "Acar")])
    b1 = book(zeynep, passengers=[passenger("Deniz", "Acar")])
    return zeynep, b3, b1


def join(client, trip_id=1, fare_class="economy", seats=1):
    return client.post("/api/waitlist", json={"trip_id": trip_id, "fare_class": fare_class, "requested_seats": seats})


def entry_status(sql, entry_id):
    return sql("SELECT entry_status FROM waitlist_entry WHERE entry_id = %s", (entry_id,))[0]["entry_status"]


# ------------------------------------------------------------------ joining --

def test_join_positions_and_duplicates(full_trip_1, as_customer, as_customer2):
    r = as_customer.post("/api/bookings", json=booking())
    assert err(r) == (409, "FARE_FULL") and r.get_json()["error"]["hint"] == "join_waitlist"
    r1 = join(as_customer2)
    assert r1.status_code == 201 and r1.get_json()["queue_position"] == 1
    r2 = join(as_customer)
    assert r2.status_code == 201 and r2.get_json()["queue_position"] == 2
    assert err(join(as_customer2)) == (409, "ALREADY_WAITLISTED")
    mine = as_customer.get("/api/waitlist").get_json()["items"]
    assert len(mine) == 1 and mine[0]["queue_position"] == 2 and mine[0]["entry_status"] == "waiting"
    assert mine[0]["trip_code"] == "AB-101" and mine[0]["response_deadline"] is None
    assert mine[0]["offer_seconds_left"] is None


def test_join_rejected_cases(reset_db, as_customer, as_company):
    assert err(join(as_customer)) == (400, "VALIDATION")                          # seats still free
    assert err(join(as_customer, trip_id=5)) == (409, "TRIP_NOT_BOOKABLE")        # past trip
    assert err(join(as_customer, trip_id=999999)) == (404, "NOT_FOUND")
    assert err(join(as_customer, fare_class="business")) == (400, "VALIDATION")   # no such fare
    assert err(join(as_customer, fare_class="luxury")) == (400, "VALIDATION")
    assert err(join(as_customer, seats=10)) == (400, "VALIDATION")
    assert join(as_company).status_code == 403


def test_join_when_fewer_seats_than_requested(reset_db, login, as_customer):
    book(login("zeynep@example.com"), passengers=[passenger("A"), passenger("B"), passenger("C")])  # 1 seat left
    assert err(join(as_customer, seats=1)) == (400, "VALIDATION")
    assert join(as_customer, seats=2).status_code == 201


# ------------------------------------------------------------------ offer -> booking --

def test_cancellation_offers_seat_and_offer_can_be_booked(full_trip_1, as_customer, as_customer2, sql):
    zeynep, _, b1 = full_trip_1
    ali_entry = join(as_customer2).get_json()["entry_id"]
    jane_entry = join(as_customer).get_json()["entry_id"]

    assert zeynep.post(f"/api/bookings/{b1['booking_id']}/cancel", json={}).status_code == 200
    offers = as_customer2.get("/api/waitlist/offers").get_json()["items"]
    assert [o["entry_id"] for o in offers] == [ali_entry]
    assert as_customer.get("/api/waitlist/offers").get_json()["items"] == []        # Jane is second
    ali_list = as_customer2.get("/api/waitlist").get_json()["items"]
    assert ali_list[0]["entry_status"] == "offered" and ali_list[0]["response_deadline"]
    assert 7100 <= ali_list[0]["offer_seconds_left"] <= 7200                      # 2 h, computed by the DB
    assert as_customer.get("/api/waitlist").get_json()["items"][0]["queue_position"] == 1   # Jane moved up

    r = as_customer2.post("/api/bookings", json=booking(passengers=[passenger("Ali", "Demir")],
                                                        waitlist_entry_id=ali_entry))
    assert r.status_code == 201, r.get_json()
    assert entry_status(sql, ali_entry) == "booked"
    assert entry_status(sql, jane_entry) == "waiting"


def test_offer_of_someone_else_cannot_be_used(full_trip_1, as_customer, as_customer2):
    zeynep, _, b1 = full_trip_1
    ali_entry = join(as_customer2).get_json()["entry_id"]
    zeynep.post(f"/api/bookings/{b1['booking_id']}/cancel", json={})
    assert err(as_customer.post("/api/bookings", json=booking(waitlist_entry_id=ali_entry))) == (409, "OFFER_NOT_VALID")


def test_offer_for_another_fare_is_not_valid(full_trip_1, as_customer2):
    zeynep, _, b1 = full_trip_1
    ali_entry = join(as_customer2).get_json()["entry_id"]
    zeynep.post(f"/api/bookings/{b1['booking_id']}/cancel", json={})
    r = as_customer2.post("/api/bookings", json=booking(trips=(3,), waitlist_entry_id=ali_entry))
    assert err(r) == (409, "OFFER_NOT_VALID")


# ------------------------------------------------------------------ leaving --

def test_leave(full_trip_1, as_customer, as_customer2):
    entry = join(as_customer2).get_json()["entry_id"]
    assert err(as_customer.post(f"/api/waitlist/{entry}/leave")) == (404, "NOT_FOUND")   # not Jane's
    assert as_customer2.post(f"/api/waitlist/{entry}/leave").status_code == 204
    assert err(as_customer2.post(f"/api/waitlist/{entry}/leave")) == (404, "NOT_FOUND")
    assert as_customer2.get("/api/waitlist").get_json()["items"][0]["entry_status"] == "left"
    assert join(as_customer2).status_code == 201                                  # may join again


# ------------------------------------------------------------------ expiry job --

def test_expired_offer_goes_to_next_customer(app, full_trip_1, as_customer, as_customer2, sql):
    zeynep, _, b1 = full_trip_1
    ali_entry = join(as_customer2).get_json()["entry_id"]
    jane_entry = join(as_customer).get_json()["entry_id"]
    zeynep.post(f"/api/bookings/{b1['booking_id']}/cancel", json={})
    assert entry_status(sql, ali_entry) == "offered"

    run_job_once(app, expire_and_reoffer)                                         # deadline not passed yet
    assert entry_status(sql, ali_entry) == "offered" and entry_status(sql, jane_entry) == "waiting"

    sql("UPDATE waitlist_notification SET response_deadline = now() - interval '1 minute' WHERE entry_id = %s",
        (ali_entry,))
    assert err(as_customer2.post("/api/bookings", json=booking(waitlist_entry_id=ali_entry))) \
        == (409, "OFFER_NOT_VALID")
    run_job_once(app, expire_and_reoffer)
    assert entry_status(sql, ali_entry) == "expired"
    assert entry_status(sql, jane_entry) == "offered"                             # next in the queue
    assert [o["entry_id"] for o in as_customer.get("/api/waitlist/offers").get_json()["items"]] == [jane_entry]

    run_job_once(app, expire_and_reoffer)                                         # nothing more to offer
    assert sql("SELECT COUNT(*) AS n FROM waitlist_notification")[0]["n"] == 2


def test_trip_cancellation_closes_the_waiting_list(full_trip_1, as_customer2, sql):
    entry = join(as_customer2).get_json()["entry_id"]
    sql("INSERT INTO trip_cancellation (trip_id, issued_by, reason) VALUES (1, 2, 'Bus breakdown')")
    assert entry_status(sql, entry) == "expired"
    assert as_customer2.get("/api/waitlist/offers").get_json()["items"] == []
