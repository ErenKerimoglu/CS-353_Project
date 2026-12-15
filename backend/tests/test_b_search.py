"""Part B: GET /api/search, /search/round-trip, /search/two-leg, /cities, /companies.

Other parts add trips too, so results are checked with "contains". The queries themselves are tested in
test_b_queries.py; here it is about parameters, response shapes and error handling.
"""
from datetime import timedelta

import pytest

from app import db as appdb
from app.dbsetup import recreate_database

from .conftest import TEST_DB_URL


@pytest.fixture(scope="module", autouse=True)
def fresh_database(app):
    """Tests of other files may leave tickets behind, so this file starts from the sample data."""
    appdb.close_pool()
    recreate_database(TEST_DB_URL)
    appdb.init_pool(TEST_DB_URL)


@pytest.fixture
def day(sql):
    today = sql("SELECT CURRENT_DATE AS d")[0]["d"]
    return lambda n: (today + timedelta(days=n)).isoformat()


@pytest.fixture
def get(client):
    """get("/search", date=...) -> items; Ankara -> Istanbul unless the test says otherwise."""
    def _get(path, **params):
        r = client.get("/api" + path, query_string={"origin_city": "Ankara", "destination_city": "Istanbul", **params})
        assert r.status_code == 200, r.get_json()
        return r.get_json()["items"]
    return _get


def codes(items):
    return [i["trip_code"] for i in items]


# ------------------------------------------------------------------ one way

def test_one_way_shape(get, day):
    items = get("/search", date=day(10))
    assert {"AB-101", "SK-301"} <= set(codes(items))
    bus = next(i for i in items if i["trip_code"] == "AB-101")
    trip_id = bus.pop("trip_id")
    assert isinstance(trip_id, int)
    assert bus == {
        "trip_code": "AB-101", "transport_type": "bus", "company_name": "Anadolu Bus",
        "origin_station": "Ankara AŞTİ", "destination_station": "Istanbul Esenler",
        "departure_time": day(10) + "T08:00:00", "arrival_time": day(10) + "T13:30:00",
        "duration_min": 330, "min_price": 650, "available_seats": 4, "book_class": "economy"}


def test_one_way_filters(get, day):
    assert {i["transport_type"] for i in get("/search", date=day(10), transport_type="bus")} == {"bus"}
    assert "SK-301" not in codes(get("/search", date=day(10), max_price=1000))
    assert "SK-301" in codes(get("/search", date=day(10), max_price="1400.00"))         # the limit is included
    assert "AB-101" not in codes(get("/search", date=day(10), max_hours=2))
    assert "AB-101" not in codes(get("/search", date=day(10), passengers=5))
    skyline = next(c for c in get("/companies") if c["company_name"] == "Skyline Air")
    assert codes(get("/search", date=day(10), company_id=skyline["user_id"])) == ["SK-301"]


def test_one_way_sorting(get, day):
    prices = [i["min_price"] for i in get("/search", date=day(10))]                     # default: price
    assert prices == sorted(prices)
    durations = [i["duration_min"] for i in get("/search", date=day(10), sort="duration")]
    assert durations == sorted(durations)
    departures = [i["departure_time"] for i in get("/search", date=day(10), sort="departure")]
    assert departures == sorted(departures)


def test_empty_filters_are_ignored(get, day):
    assert get("/search", date=day(10), transport_type="", max_price="", company_id="") == get("/search", date=day(10))


def test_past_trips_and_unknown_cities_give_an_empty_list(get, day):
    assert get("/search", date=day(-20)) == []
    assert get("/search", date=day(10), destination_city="Atlantis") == []


def test_city_is_a_bound_parameter(get, day):
    assert get("/search", date=day(10), origin_city="x' OR '1'='1") == []


# ------------------------------------------------------------------ round trip and two legs

def test_round_trip(get, day):
    items = get("/search/round-trip", out_date=day(10), return_date=day(14))
    pair = next(i for i in items if (i["outbound_code"], i["return_code"]) == ("AB-101", "AB-202"))
    assert set(pair) == {
        "outbound_trip", "outbound_code", "outbound_company", "outbound_departure", "outbound_arrival",
        "return_trip", "return_code", "return_company", "return_departure", "return_arrival",
        "total_price", "outbound_class", "return_class"}
    assert pair["total_price"] == 1300
    assert get("/search/round-trip", out_date=day(10), return_date=day(14), passengers=9) == []


def test_two_leg(get, day):
    items = get("/search/two-leg", destination_city="Izmir", date=day(10))
    leg = next(i for i in items if (i["first_code"], i["second_code"]) == ("SK-301", "SK-401"))
    assert (leg["connection_city"], leg["connection_time_min"], leg["total_duration_min"]) == ("Istanbul", 105, 250)
    assert leg["total_price"] == 2500
    assert set(leg) == {
        f"{n}_{field}" for n in ("first", "second")
        for field in ("trip", "code", "company", "departure", "arrival", "departs_from", "arrives_at", "class")
    } | {"connection_city", "connection_time_min", "total_price", "total_duration_min"}
    assert (leg["first_departs_from"], leg["second_arrives_at"]) == ("Ankara Esenboga", "Izmir Adnan Menderes")


def test_two_leg_connection_limits(get, day):
    def pairs(n, **limits):
        return {(i["first_code"], i["second_code"])
                for i in get("/search/two-leg", destination_city="Izmir", date=day(n), **limits)}
    assert ("SK-301", "SK-401") not in pairs(10, min_connection_min=106)
    assert ("SK-301", "SK-401") not in pairs(10, max_connection_min=104)
    found = pairs(11)                                           # other station: at least 120 minutes
    assert ("AB-105", "SK-405") in found and ("AB-105", "SK-403") not in found


# ------------------------------------------------------------------ lists and errors

def test_cities_and_companies(client, sql):
    cities = client.get("/api/cities").get_json()["items"]
    assert {"Ankara", "Istanbul", "Izmir"} <= set(cities) and all(isinstance(c, str) for c in cities)
    sql("UPDATE company SET approval_status = 'pending', approved_by = NULL WHERE company_name = 'Skyline Air'")
    try:
        names = [c["company_name"] for c in client.get("/api/companies").get_json()["items"]]
        assert "Anadolu Bus" in names and "Skyline Air" not in names
    finally:
        sql("UPDATE company SET approval_status = 'approved', approved_by = 1 WHERE company_name = 'Skyline Air'")


CITIES = {"origin_city": "Ankara", "destination_city": "Istanbul"}
ONE_WAY = {**CITIES, "date": "2030-01-10"}


@pytest.mark.parametrize("path, params", [
    ("/search", CITIES),                                                    # no date
    ("/search", {"origin_city": "Ankara", "date": "2030-01-10"}),           # no destination
    ("/search", {**ONE_WAY, "destination_city": "Ankara"}),                 # same city
    ("/search", {**ONE_WAY, "date": "10.01.2030"}),
    ("/search", {**ONE_WAY, "date": "2030-02-30"}),
    ("/search", {**ONE_WAY, "transport_type": "ship"}),
    ("/search", {**ONE_WAY, "sort": "rating"}),
    ("/search", {**ONE_WAY, "passengers": "0"}),
    ("/search", {**ONE_WAY, "passengers": "10"}),
    ("/search", {**ONE_WAY, "passengers": "two"}),
    ("/search", {**ONE_WAY, "max_price": "cheap"}),
    ("/search", {**ONE_WAY, "max_price": "-5"}),
    ("/search", {**ONE_WAY, "max_price": "nan"}),
    ("/search", {**ONE_WAY, "max_hours": "99999999999"}),
    ("/search", {**ONE_WAY, "company_id": "99999999999"}),
    ("/search/round-trip", {**CITIES, "out_date": "2030-01-10"}),           # no return date
    ("/search/round-trip", {**CITIES, "out_date": "2030-01-10", "return_date": "2030-01-09"}),
    ("/search/two-leg", {**ONE_WAY, "min_connection_min": "-1"}),
])
def test_bad_input_is_400(client, path, params):
    r = client.get("/api" + path, query_string=params)
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "VALIDATION", r.get_json()
