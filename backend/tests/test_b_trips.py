"""Part B: GET /api/trips/:id, /fares, /seats, /reviews. Part C depends on these response shapes."""
import pytest


@pytest.fixture
def trip_id(sql):
    return lambda code: sql("SELECT trip_id FROM trip WHERE trip_code = %s", (code,))[0]["trip_id"]


def items(client, path):
    r = client.get(path)
    assert r.status_code == 200, r.get_json()
    return r.get_json()["items"]


def test_trip_detail(client, trip_id):
    r = client.get(f"/api/trips/{trip_id('AB-101')}")               # a guest may look at trips
    assert r.status_code == 200
    trip = r.get_json()
    assert set(trip) == {
        "trip_id", "trip_code", "departure_time", "arrival_time", "duration_min", "trip_status", "origin",
        "destination", "company_id", "company_name", "website", "vehicle_model", "transport_type", "amenities",
        "policy_name", "policy_rules", "company_rating", "schedule"}
    assert (trip["trip_code"], trip["transport_type"], trip["duration_min"]) == ("AB-101", "bus", 330)
    assert trip["amenities"] == ["usb charger", "wifi"]
    assert trip["policy_rules"] == [
        {"min_hours_before": 24, "refund_percentage": 100, "cancellation_fee": 0},
        {"min_hours_before": 3, "refund_percentage": 50, "cancellation_fee": 10}]
    assert [s["station_name"] for s in trip["schedule"]] == ["Ankara AŞTİ", "Eskisehir Terminal", "Istanbul Esenler"]
    assert set(trip["schedule"][0]) == {"stop_order", "station_name", "time"}
    assert trip["schedule"][0]["time"] == trip["departure_time"]
    assert trip["schedule"][-1]["time"] == trip["arrival_time"]


def test_trip_without_amenities_and_rating(reset_db, client, trip_id, sql):
    sql("DELETE FROM vehicle_amenity")
    trip = client.get(f"/api/trips/{trip_id('SK-301')}").get_json()
    assert trip["amenities"] == [] and trip["company_rating"] is None


def test_past_trip_is_still_shown(client, trip_id):
    assert client.get(f"/api/trips/{trip_id('AB-103')}").get_json()["trip_status"] == "completed"


@pytest.mark.parametrize("suffix", ["", "/fares", "/seats", "/reviews"])
@pytest.mark.parametrize("trip", ["999999", "99999999999999999999", "abc"])
def test_unknown_trip_is_404(client, trip, suffix):
    r = client.get(f"/api/trips/{trip}{suffix}")
    assert r.status_code == 404 and r.get_json()["error"]["code"] == "NOT_FOUND"


def test_fares(client, trip_id):
    assert items(client, f"/api/trips/{trip_id('SK-405')}/fares") == [
        {"fare_class": "economy", "price": 1150, "baggage_allowance": 15, "total_seats": 3, "available_seats": 3},
        {"fare_class": "business", "price": 2700, "baggage_allowance": 30, "total_seats": 2, "available_seats": 2}]


def test_seat_is_taken_after_a_booking_and_free_after_cancelling(reset_db, client, trip_id, sql):
    path = f"/api/trips/{trip_id('SK-301')}"
    sql("INSERT INTO booking (customer_id, pnr_code, booking_status) VALUES (5, 'TTRIP1', 'confirmed')")
    sql("INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no, passenger_first_name,"
        " passenger_last_name, passenger_birth_date, price_paid, ticket_status) "
        "SELECT b.booking_id, 1, t.trip_id, 'economy', t.vehicle_id, '10A', 'Ali', 'Demir', '2001-07-02', 1400, 'confirmed' "
        "FROM booking b, trip t WHERE b.pnr_code = 'TTRIP1' AND t.trip_code = 'SK-301'")

    seats = items(client, path + "/seats")
    assert set(seats[0]) == {"seat_no", "seat_class", "seat_position", "is_taken"}
    assert len(seats) == 5 and [s["seat_no"] for s in seats if s["is_taken"]] == ["10A"]
    assert items(client, path + "/fares")[0]["available_seats"] == 2

    sql("INSERT INTO cancellation (booking_id, ticket_no, requested_by, refund_amount) "
        "SELECT booking_id, 1, 5, 0 FROM booking WHERE pnr_code = 'TTRIP1'")          # trg_after_cancellation
    assert not any(s["is_taken"] for s in items(client, path + "/seats"))
    assert items(client, path + "/fares")[0]["available_seats"] == 3


def test_reviews_are_those_of_the_company_without_hidden(reset_db, client, trip_id, sql):
    path = f"/api/trips/{trip_id('AB-101')}"
    reviews = items(client, path + "/reviews")
    assert len(reviews) == 4
    assert set(reviews[0]) == {"rating", "comment", "review_date", "customer_first_name", "trip_code"}
    assert reviews == sorted(reviews, key=lambda r: r["review_date"], reverse=True)
    assert client.get(path).get_json()["company_rating"] == 4.3

    sql("UPDATE review SET moderation_action = 'hidden' WHERE rating = 5 AND moderation_action = 'approved'")
    assert len(items(client, path + "/reviews")) == 3
    assert client.get(path).get_json()["company_rating"] == 4.0
    assert items(client, f"/api/trips/{trip_id('SK-301')}/reviews") == []       # trip exists, no reviews yet
