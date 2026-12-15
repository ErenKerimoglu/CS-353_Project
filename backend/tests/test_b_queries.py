"""Part B: sample data (db/seed_b.sql) and named queries (app/sql/b_search.sql).

Everything runs in a transaction that is rolled back, so these tests leave no data behind.
Trips are looked up by code, and searches are checked with "contains", because other parts add trips too.
"""
from datetime import timedelta

import psycopg
import pytest

from app import db as appdb
from app.db import execute_raw, get_conn, q, q1
from app.dbsetup import recreate_database
from app.queries import get_query

from .conftest import TEST_DB_URL


_today = None                      # CURRENT_DATE of the database, which may be in another time zone


def day(n):
    return _today + timedelta(days=n)


@pytest.fixture(scope="module", autouse=True)
def fresh_database(app):
    """Tests of other files may leave tickets behind, so this file starts from the sample data."""
    appdb.close_pool()
    recreate_database(TEST_DB_URL)
    appdb.init_pool(TEST_DB_URL)
    global _today
    with psycopg.connect(TEST_DB_URL) as conn:
        _today = conn.execute("SELECT CURRENT_DATE").fetchone()[0]


@pytest.fixture
def db(app):
    with app.app_context():
        with get_conn().transaction(force_rollback=True):
            yield execute_raw


def trip_id(code):
    return execute_raw("SELECT trip_id FROM trip WHERE trip_code = %s", (code,))[0]["trip_id"]


def user_id(email):
    return execute_raw("SELECT user_id FROM app_user WHERE email = %s", (email,))[0]["user_id"]


def search(n=10, **changes):
    params = dict(origin_city="Ankara", destination_city="Istanbul", travel_date=day(n), transport_type=None,
                  max_price=None, max_hours=None, company_id=None, passengers=1, sort="price")
    return q("search_trips", **{**params, **changes})


def codes(rows, key="trip_code"):
    return [r[key] for r in rows]


def two_leg(n, passengers=1):
    rows = q("search_two_leg", origin_city="Ankara", destination_city="Izmir", travel_date=day(n),
             passengers=passengers, min_connection_min=45, max_connection_min=360)
    return {(r["first_code"], r["second_code"]): r for r in rows}


def round_trip(passengers=1):
    rows = q("search_round_trip", origin_city="Ankara", destination_city="Istanbul",
             out_date=day(10), return_date=day(14), passengers=passengers)
    return {(r["outbound_code"], r["return_code"]): r for r in rows}


def sell(code, fare_class, seats, customer="ali@example.com"):
    """Confirmed tickets on the given seats, all in one new booking."""
    booking = execute_raw("INSERT INTO booking (customer_id, pnr_code, booking_status) "
                          "VALUES (%s, 'TESTB1', 'confirmed') RETURNING booking_id", (user_id(customer),))[0]
    for no, seat in enumerate(seats, 1):
        execute_raw("INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no, "
                    "passenger_first_name, passenger_last_name, passenger_birth_date, price_paid, ticket_status) "
                    "SELECT %s, %s, trip_id, %s, vehicle_id, %s, 'Test', 'Person', '2000-01-01', 1, 'confirmed' "
                    "FROM trip WHERE trip_code = %s", (booking["booking_id"], no, fare_class, seat, code))


# ------------------------------------------------------------------ one-way search

def test_search_returns_bus_and_flight(db):
    rows = search()
    assert {"AB-101", "SK-301"} <= set(codes(rows))
    bus = next(r for r in rows if r["trip_code"] == "AB-101")
    assert bus["duration_min"] == timedelta(hours=5, minutes=30)
    assert (bus["transport_type"], bus["min_price"], bus["book_class"]) == ("bus", 650, "economy")


def test_search_filters(db):
    assert {r["transport_type"] for r in search(transport_type="bus")} == {"bus"}
    cheap = codes(search(max_price=1000))
    assert "AB-101" in cheap and "SK-301" not in cheap
    fast = codes(search(max_hours=2))
    assert "SK-301" in fast and "AB-101" not in fast
    assert {r["company_name"] for r in search(company_id=user_id("ops@skyline.com"))} == {"Skyline Air"}


def test_search_sorting(db):
    prices = [r["min_price"] for r in search(sort="price")]
    assert prices == sorted(prices)
    assert codes(search(sort="duration"))[0] == "SK-301"
    departures = [r["departure_time"] for r in search(sort="departure")]
    assert departures == sorted(departures)


def test_search_passengers(db):
    assert "AB-101" in codes(search(passengers=4))          # the bus has 4 seats
    assert "AB-101" not in codes(search(passengers=5))


def test_book_class_skips_full_classes(db):
    sell("SK-301", "economy", ["10A", "10B", "10C"])
    assert next(r for r in search() if r["trip_code"] == "SK-301")["book_class"] == "business"


def test_book_class_is_null_when_no_single_class_has_room(db):
    flight = next(r for r in search(passengers=4) if r["trip_code"] == "SK-301")    # 3 economy + 2 business
    assert flight["available_seats"] == 5 and flight["book_class"] is None


def test_search_hides_past_cancelled_and_unapproved(db):
    assert "AB-103" not in codes(search(-20))
    db("UPDATE trip SET trip_status = 'cancelled' WHERE trip_code = 'AB-101'")
    assert "AB-101" not in codes(search())
    db("UPDATE company SET approval_status = 'pending', approved_by = NULL WHERE company_name = 'Skyline Air'")
    assert "SK-301" not in codes(search())


# ------------------------------------------------------------------ round trip and two legs

def test_round_trip(db):
    pair = round_trip()[("AB-101", "AB-202")]
    assert pair["total_price"] == 1300
    assert (pair["outbound_class"], pair["return_class"]) == ("economy", "economy")
    assert ("AB-101", "AB-202") not in round_trip(passengers=5)


def test_two_leg_same_station(db):
    leg = two_leg(10)[("SK-301", "SK-401")]
    assert leg["connection_city"] == "Istanbul"
    assert leg["connection_time_min"] == timedelta(minutes=105)
    assert leg["first_arrives_at"] == leg["second_departs_from"]
    assert (leg["first_class"], leg["second_class"]) == ("economy", "economy")


def test_two_leg_station_change_needs_two_hours(db):
    found = two_leg(11)
    assert ("AB-105", "SK-403") not in found                # 60 minutes
    leg = found[("AB-105", "SK-405")]                       # 150 minutes
    assert leg["first_arrives_at"] != leg["second_departs_from"]


def test_cities_and_companies(db):
    cities = codes(q("cities"), "city")
    assert {"Ankara", "Istanbul", "Izmir"} <= set(cities) and len(cities) == len(set(cities))
    assert {"Anadolu Bus", "Skyline Air"} <= set(codes(q("approved_companies"), "company_name"))


# ------------------------------------------------------------------ trip details

def test_trip_header(db):
    h = q1("trip_header", trip_id=trip_id("AB-101"))
    assert (h["transport_type"], h["company_name"]) == ("bus", "Anadolu Bus")
    assert h["amenities"] == "usb charger, wifi"
    assert float(h["company_rating"]) == 4.3                # (5 + 4 + 3 + 5) / 4 = 4.25, rounded
    assert q1("trip_header", trip_id=999999) is None


def test_schedule_and_policy(db):
    stops = q("trip_schedule", trip_id=trip_id("AB-101"))
    assert codes(stops, "station_name") == ["Ankara AŞTİ", "Eskisehir Terminal", "Istanbul Esenler"]
    rules = q("policy_rules_of_trip", trip_id=trip_id("AB-101"))
    assert [(r["min_hours_before"], r["refund_percentage"]) for r in rules] == [(24, 100), (3, 50)]


def test_fares_and_seats_follow_tickets(db):
    sell("SK-301", "economy", ["10A"])
    fares = {f["fare_class"]: f["available_seats"] for f in q("trip_fares", trip_id=trip_id("SK-301"))}
    assert fares == {"economy": 2, "business": 2}
    assert [s["seat_no"] for s in q("seat_map", trip_id=trip_id("SK-301")) if s["is_taken"]] == ["10A"]


def test_seed_bus_has_40_seats(db):
    seats = q("seat_map", trip_id=trip_id("AB-105"))
    assert len(seats) == 40
    assert {s["seat_no"][-1] for s in seats if s["seat_position"] == "window"} == {"A", "D"}


# ------------------------------------------------------------------ reviews

def test_company_reviews_hide_moderated(db):
    reviews = q("trip_company_reviews", trip_id=trip_id("AB-101"))
    assert len(reviews) == 4
    db("UPDATE review SET moderation_action = 'hidden' WHERE comment = 'On time and very comfortable seats.'")
    assert len(q("trip_company_reviews", trip_id=trip_id("AB-101"))) == 3


def test_can_review(db):
    jane, zeynep = user_id("jane@example.com"), user_id("zeynep@example.com")
    assert q1("can_review", user_id=jane, trip_id=trip_id("AB-103"))["can_review"] is True
    assert q1("can_review", user_id=jane, trip_id=trip_id("AB-104"))["can_review"] is False     # no ticket
    sell("AB-101", "economy", ["1A"], customer="zeynep@example.com")
    assert q1("can_review", user_id=zeynep, trip_id=trip_id("AB-101"))["can_review"] is False   # not departed


def test_insert_review_once(db):
    review = dict(user_id=user_id("jane@example.com"), trip_id=trip_id("AB-103"), rating=5, comment="Great")
    assert q1("insert_review", **review)["review_id"]
    mine = q("my_reviews", user_id=review["user_id"])
    assert [(r["trip_code"], r["moderation_status"]) for r in mine] == [("AB-103", "pending")]
    with pytest.raises(psycopg.errors.UniqueViolation):
        q("insert_review", **review)


# ------------------------------------------------------------------ price alerts

def add_alert(max_price, transport_type=None, user="jane@example.com"):
    return q1("insert_alert", user_id=user_id(user), origin_city="Ankara", destination_city="Istanbul",
              start_date=day(10), end_date=day(10), transport_type=transport_type, max_price=max_price)["alert_id"]


def test_alert_notifies_once_with_cheapest_trip(db):
    hit, miss = add_alert(2000, "aircraft"), add_alert(10)
    assert [m["alert_id"] for m in q("match_price_alerts")] == [hit]
    assert q("match_price_alerts") == []
    rows = db("SELECT n.message, an.alert_id, an.matched_price FROM notification n "
              "JOIN alert_notification an USING (notification_id)")
    d = day(10)
    assert rows == [{"message": f"Price alert: Ankara → Istanbul from 1.400 TRY on {d.day} {d:%b}, trip SK-301",
                     "alert_id": hit, "matched_price": 1400}]
    active = {a["alert_id"]: a["is_active"] for a in q("my_alerts", user_id=user_id("jane@example.com"))}
    assert active == {hit: False, miss: True}


def test_several_alerts_get_their_own_notification(db):
    ids = {add_alert(2000), add_alert(2000, user="ali@example.com")}
    assert {m["alert_id"] for m in q("match_price_alerts")} == ids
    owners = db("SELECT n.user_id = pa.customer_id AS ok FROM notification n "
                "JOIN alert_notification USING (notification_id) JOIN price_alert pa USING (alert_id)")
    assert [o["ok"] for o in owners] == [True, True]


def test_only_the_owner_deactivates_an_alert(db):
    alert = add_alert(10)
    assert q1("deactivate_alert", alert_id=alert, user_id=user_id("ali@example.com")) is None
    assert q1("deactivate_alert", alert_id=alert, user_id=user_id("jane@example.com"))["alert_id"] == alert


def test_parallel_alert_jobs_notify_once(app, sql):
    """Two jobs at the same moment: the second skips the alert that the first has locked."""
    jane = sql("SELECT user_id FROM app_user WHERE email = 'jane@example.com'")[0]["user_id"]
    alert = sql("INSERT INTO price_alert (customer_id, origin_city, destination_city, start_date, end_date, max_price) "
                "VALUES (%s, 'Ankara', 'Istanbul', %s, %s, 2000) RETURNING alert_id", (jane, day(10), day(10)))
    alert_id = alert[0]["alert_id"]
    statement = get_query("match_price_alerts")
    try:
        with psycopg.connect(TEST_DB_URL) as first, psycopg.connect(TEST_DB_URL) as second:
            second.execute("SET lock_timeout = '3s'")
            assert len(first.execute(statement).fetchall()) == 1        # not committed yet
            assert second.execute(statement).fetchall() == []
    finally:
        ids = [r["notification_id"] for r in
               sql("SELECT notification_id FROM alert_notification WHERE alert_id = %s", (alert_id,))]
        sql("DELETE FROM notification WHERE notification_id = ANY(%s)", (ids,))
        sql("DELETE FROM price_alert WHERE alert_id = %s", (alert_id,))
    assert len(ids) == 1
