"""Part D – company operations."""
from datetime import datetime, timedelta

import pytest


def err(r):
    return r.status_code, r.get_json()["error"]["code"]


def ts(days, hour=10, minute=0):
    d = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=days)
    return d.strftime("%Y-%m-%dT%H:%M")


def station_id(sql, code):
    return sql("SELECT station_id FROM station WHERE station_code = %s", [code])[0]["station_id"]


def make_route(client, sql, stops=()):
    body = {"route_name": "Ankara - Izmir (test)", "origin_station_id": station_id(sql, "ANK-B"),
            "destination_station_id": station_id(sql, "IZM-B"), "distance_km": 580,
            "stops": [{"station_id": station_id(sql, c), "minutes_from_origin": m} for c, m in stops]}
    r = client.post("/api/company/routes", json=body)
    assert r.status_code == 201, r.get_json()
    return r.get_json()["route_id"]


def make_bus(client, plate="06 TST 01", rows=10, letters="ABCD", extra_blocks=()):
    body = {"type": "bus", "model": "Test Bus", "manufacture_year": 2022, "plate_number": plate, "bus_class": "premium",
            "amenities": ["Wi-Fi", "WI-FI", "USB"],
            "seat_blocks": [{"seat_class": "economy", "from_row": 1, "to_row": rows, "letters": letters}, *extra_blocks]}
    r = client.post("/api/company/vehicles", json=body)
    assert r.status_code == 201, r.get_json()
    return r.get_json()["vehicle_id"]


def make_policy(client):
    r = client.post("/api/company/policies", json={"policy_name": "Test policy", "rules": [
        {"min_hours_before": 2, "refund_percentage": 50, "cancellation_fee": 10},
        {"min_hours_before": 24, "refund_percentage": 100, "cancellation_fee": 0}]})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["policy_id"]


def make_trip(client, route, vehicle, policy, days=20, hour=10, code="TS-100", fares=None):
    r = client.post("/api/company/trips", json={
        "trip_code": code, "route_id": route, "vehicle_id": vehicle, "policy_id": policy,
        "departure_time": ts(days, hour), "arrival_time": ts(days, hour + 6),
        "fares": fares or [{"fare_class": "economy", "price": 700, "baggage_allowance": 20}]})
    return r


@pytest.fixture
def setup(isolated_db, as_company, sql):
    """A route, a 40-seat bus and a policy of Anadolu Bus."""
    return {"route": make_route(as_company, sql, stops=[("ESK-B", 150)]), "vehicle": make_bus(as_company),
            "policy": make_policy(as_company)}


# ------------------------------------------------------------------ access

def test_company_only(client, as_customer, as_admin):
    assert client.get("/api/company/routes").status_code == 401
    assert as_customer.get("/api/company/routes").status_code == 403
    assert as_admin.get("/api/company/dashboard").status_code == 403
    assert client.get("/api/stations").status_code == 200          # stations are public


def test_other_companies_data_is_invisible(setup, as_company, as_company2):
    trip = make_trip(as_company, **{k: setup[k] for k in ("route", "vehicle", "policy")}).get_json()["trip_id"]
    for path in (f"/api/company/routes/{setup['route']}", f"/api/company/vehicles/{setup['vehicle']}/seats",
                 f"/api/company/trips/{trip}", f"/api/company/trips/{trip}/passengers"):
        assert err(as_company2.get(path)) == (404, "NOT_FOUND"), path
    assert err(as_company2.post(f"/api/company/trips/{trip}/cancel", json={"reason": "x"})) == (404, "NOT_FOUND")
    assert err(as_company2.patch(f"/api/company/trips/{trip}/fares/economy", json={"price": 1})) == (404, "NOT_FOUND")
    # Skyline cannot use Anadolu's route / vehicle / policy for its own trip
    assert err(make_trip(as_company2, setup["route"], setup["vehicle"], setup["policy"])) == (404, "NOT_FOUND")
    assert all(r["route_id"] != setup["route"] for r in as_company2.get("/api/company/routes").get_json()["items"])


# ------------------------------------------------------------------ stations & routes

def test_create_station(isolated_db, as_company):
    r = as_company.post("/api/company/stations", json={"station_name": "Bursa Terminal", "station_code": "bur-b",
                                                       "station_type": "bus_terminal", "city": "Bursa", "country": "Turkey"})
    assert r.status_code == 201 and r.get_json()["station_code"] == "BUR-B"
    assert err(as_company.post("/api/company/stations", json={"station_name": "X", "station_code": "BUR-B",
                                                              "station_type": "bus_terminal", "city": "Bursa",
                                                              "country": "Turkey"})) == (409, "DUPLICATE")
    assert err(as_company.post("/api/company/stations", json={"station_name": "X", "station_code": "XX1",
                                                              "station_type": "port", "city": "B", "country": "T"})) \
        == (400, "VALIDATION")


def test_route_with_stops_and_schedule(setup, as_company, client):
    d = as_company.get(f"/api/company/routes/{setup['route']}").get_json()
    assert [s["city"] for s in d["stops"]] == ["Eskisehir"] and d["has_trips"] is False
    trip = make_trip(as_company, setup["route"], setup["vehicle"], setup["policy"]).get_json()["trip_id"]
    # Part B's trip page shows the stop in the schedule
    schedule = client.get(f"/api/trips/{trip}").get_json()["schedule"]
    assert [s["station_name"] for s in schedule][1] == "Eskisehir Terminal"
    # stops cannot change once the route has trips
    r = as_company.put(f"/api/company/routes/{setup['route']}/stops", json={"stops": []})
    assert err(r) == (409, "ROUTE_IN_USE")


@pytest.mark.parametrize("stops", [
    [("ANK-B", 30)],                                 # the origin as a stop
    [("ESK-B", 100), ("IST-B", 50)],                 # minutes not increasing
    [("ESK-B", 100), ("ESK-B", 200)],                # the same stop twice
])
def test_invalid_stops(isolated_db, as_company, sql, stops):
    body = {"route_name": "Bad", "origin_station_id": station_id(sql, "ANK-B"),
            "destination_station_id": station_id(sql, "IZM-B"),
            "stops": [{"station_id": station_id(sql, c), "minutes_from_origin": m} for c, m in stops]}
    assert err(as_company.post("/api/company/routes", json=body)) == (400, "VALIDATION")


def test_route_origin_equals_destination(as_company, sql):
    s = station_id(sql, "ANK-B")
    assert err(as_company.post("/api/company/routes", json={"route_name": "X", "origin_station_id": s,
                                                            "destination_station_id": s})) == (400, "VALIDATION")


# ------------------------------------------------------------------ vehicles

def test_bus_seats_and_positions(setup, as_company):
    seats = as_company.get(f"/api/company/vehicles/{setup['vehicle']}/seats").get_json()["items"]
    assert len(seats) == 40
    pos = {s["seat_no"]: s["seat_position"] for s in seats}
    assert (pos["1A"], pos["1B"], pos["1C"], pos["1D"]) == ("window", "aisle", "aisle", "window")
    v = next(x for x in as_company.get("/api/company/vehicles").get_json()["items"] if x["vehicle_id"] == setup["vehicle"])
    assert v["type"] == "bus" and v["identifier"] == "06 TST 01" and v["economy_seats"] == 40
    assert v["amenities"] == ["USB", "Wi-Fi"]                           # duplicates ignored


def test_six_abreast_aircraft(isolated_db, as_company2, sql):
    r = as_company2.post("/api/company/vehicles", json={
        "type": "aircraft", "model": "A321neo", "tail_number": "tc-tst", "aircraft_type": "Airbus A321",
        "seat_blocks": [{"seat_class": "business", "from_row": 1, "to_row": 2, "letters": "ACDF"},
                        {"seat_class": "economy", "from_row": 3, "to_row": 4, "letters": "ABCDEF"}]})
    assert r.status_code == 201 and r.get_json()["seats"] == 20
    vid = r.get_json()["vehicle_id"]
    pos = {x["seat_no"]: x["seat_position"] for x in sql("SELECT * FROM seat WHERE vehicle_id = %s", [vid])}
    assert [pos[f"3{c}"] for c in "ABCDEF"] == ["window", "middle", "aisle", "aisle", "middle", "window"]
    assert sql("SELECT tail_number FROM aircraft WHERE vehicle_id = %s", [vid]) == [{"tail_number": "TC-TST"}]
    # exactly one subclass row (disjoint, total specialization)
    assert sql("SELECT (SELECT COUNT(*) FROM bus WHERE vehicle_id=%(v)s) + (SELECT COUNT(*) FROM train WHERE vehicle_id=%(v)s)"
               " + (SELECT COUNT(*) FROM aircraft WHERE vehicle_id=%(v)s) AS n", {"v": vid}) == [{"n": 1}]


@pytest.mark.parametrize("blocks", [
    [],
    [{"seat_class": "economy", "from_row": 1, "to_row": 5, "letters": "ABCD"},
     {"seat_class": "business", "from_row": 5, "to_row": 6, "letters": "AB"}],        # overlapping rows
    [{"seat_class": "premium", "from_row": 1, "to_row": 5, "letters": "ABCD"}],       # unknown class
    [{"seat_class": "economy", "from_row": 1, "to_row": 5, "letters": "AAB"}],        # repeated letter
])
def test_invalid_seat_blocks(as_company, sql, blocks):
    before = sql("SELECT COUNT(*) AS n FROM vehicle")[0]["n"]
    r = as_company.post("/api/company/vehicles", json={"type": "bus", "model": "X", "plate_number": "06 X 1",
                                                      "seat_blocks": blocks})
    assert err(r) == (400, "VALIDATION") and sql("SELECT COUNT(*) AS n FROM vehicle")[0]["n"] == before


def test_duplicate_plate_rolls_back(isolated_db, as_company, sql):
    make_bus(as_company, plate="06 DUP 1")
    before = sql("SELECT COUNT(*) AS n FROM vehicle")[0]["n"]
    assert err(as_company.post("/api/company/vehicles", json={
        "type": "bus", "model": "X", "plate_number": "06 dup 1",
        "seat_blocks": [{"seat_class": "economy", "from_row": 1, "to_row": 2, "letters": "AB"}]})) == (409, "DUPLICATE")
    assert sql("SELECT COUNT(*) AS n FROM vehicle")[0]["n"] == before                  # no vehicle without subclass


# ------------------------------------------------------------------ policies

def test_policy_rules_sorted(setup, as_company):
    p = next(x for x in as_company.get("/api/company/policies").get_json()["items"] if x["policy_id"] == setup["policy"])
    assert [(r["rule_no"], r["min_hours_before"]) for r in p["rules"]] == [(1, 24), (2, 2)]


@pytest.mark.parametrize("rules", [[], [{"min_hours_before": 5, "refund_percentage": 120}],
                                   [{"min_hours_before": 5, "refund_percentage": 50},
                                    {"min_hours_before": 5, "refund_percentage": 20}]])
def test_invalid_policy(as_company, rules):
    assert err(as_company.post("/api/company/policies", json={"policy_name": "Bad", "rules": rules})) == (400, "VALIDATION")


# ------------------------------------------------------------------ trips

def test_trip_appears_in_search(setup, as_company, client):
    r = make_trip(as_company, setup["route"], setup["vehicle"], setup["policy"], days=20,
                  fares=[{"fare_class": "economy", "price": 555, "baggage_allowance": 15}])
    assert r.status_code == 201
    day = ts(20)[:10]
    found = client.get("/api/search", query_string={"origin_city": "Ankara", "destination_city": "Izmir", "date": day}).get_json()["items"]
    assert any(t["trip_code"] == "TS-100" and t["min_price"] == 555 and t["available_seats"] == 40 for t in found)
    listed = as_company.get("/api/company/trips?status=upcoming").get_json()["items"]
    assert any(t["trip_code"] == "TS-100" and t["total_seats"] == 40 and t["sold_seats"] == 0 for t in listed)


def test_vehicle_cannot_run_two_trips_at_once(setup, as_company):
    args = (setup["route"], setup["vehicle"], setup["policy"])
    assert make_trip(as_company, *args, days=20, hour=10, code="TS-1").status_code == 201
    assert err(make_trip(as_company, *args, days=20, hour=12, code="TS-2")) == (409, "VEHICLE_BUSY")   # 12-18 overlaps 10-16
    assert make_trip(as_company, *args, days=20, hour=17, code="TS-3").status_code == 201              # after arrival


@pytest.mark.parametrize("change,code", [
    ({"fares": [{"fare_class": "business", "price": 900}]}, "VALIDATION"),       # bus has no business seats
    ({"fares": []}, "VALIDATION"),
    ({"departure_time": ts(-1)}, "VALIDATION"),                                   # in the past
    ({"arrival_time": ts(19)}, "VALIDATION"),                                     # before the departure
    ({"trip_code": "bad code!"}, "VALIDATION"),
])
def test_invalid_trip(setup, as_company, change, code):
    body = {"trip_code": "TS-9", "route_id": setup["route"], "vehicle_id": setup["vehicle"], "policy_id": setup["policy"],
            "departure_time": ts(20), "arrival_time": ts(20, 16), "fares": [{"fare_class": "economy", "price": 500}]}
    assert err(as_company.post("/api/company/trips", json={**body, **change})) == (400, code)


def book_seat(sql, trip_id, customer="jane@example.com", seat="1A", pnr="TSTPNR", price=700):
    sql("""INSERT INTO booking (customer_id, pnr_code) SELECT user_id, %s FROM app_user WHERE email = %s""", [pnr, customer])
    sql("""INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                               passenger_first_name, passenger_last_name, passenger_birth_date, price_paid)
           SELECT b.booking_id, 1, t.trip_id, 'economy', t.vehicle_id, %s, 'Pax', 'One', '1990-01-01', %s
           FROM booking b, trip t WHERE b.pnr_code = %s AND t.trip_id = %s""", [seat, price, pnr, trip_id])
    sql("UPDATE booking SET booking_status = 'confirmed' WHERE pnr_code = %s", [pnr])
    sql("UPDATE ticket SET ticket_status = 'confirmed' WHERE booking_id = (SELECT booking_id FROM booking WHERE pnr_code = %s)", [pnr])
    sql("INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref) "
        "SELECT booking_id, %s, 'charge', 'credit_card', 'TX-' || %s FROM booking WHERE pnr_code = %s", [price, pnr, pnr])


def test_fare_price_change_and_manifest(setup, as_company, sql):
    trip = make_trip(as_company, setup["route"], setup["vehicle"], setup["policy"]).get_json()["trip_id"]
    book_seat(sql, trip)
    r = as_company.patch(f"/api/company/trips/{trip}/fares/economy", json={"price": 800})
    assert r.status_code == 200 and r.get_json()["price"] == 800
    assert sql("SELECT price_paid FROM ticket WHERE trip_id = %s", [trip]) == [{"price_paid": 700}]   # sold ticket unchanged
    m = as_company.get(f"/api/company/trips/{trip}/passengers").get_json()["items"]
    assert [(p["pnr_code"], p["seat_no"], p["customer_email"]) for p in m] == [("TSTPNR", "1A", "jane@example.com")]
    d = as_company.get(f"/api/company/trips/{trip}").get_json()
    assert d["fares"][0]["sold_seats"] == 1 and d["fares"][0]["available_seats"] == 39


def test_cancel_trip_refunds_and_notifies(setup, as_company, as_customer, sql):
    trip = make_trip(as_company, setup["route"], setup["vehicle"], setup["policy"]).get_json()["trip_id"]
    book_seat(sql, trip, price=650)
    sql("INSERT INTO waitlist_entry (customer_id, trip_id, fare_class) SELECT user_id, %s, 'economy' FROM app_user "
        "WHERE email = 'ali@example.com'", [trip])
    assert err(as_company.post(f"/api/company/trips/{trip}/cancel", json={})) == (400, "VALIDATION")    # reason required
    r = as_company.post(f"/api/company/trips/{trip}/cancel", json={"reason": "Bus breakdown"})
    assert r.status_code == 200, r.get_json()
    assert r.get_json() | {} == {"trip_id": trip, "trip_status": "cancelled", "tickets_cancelled": 1,
                                 "refund_total": 650, "customers_notified": 1}
    assert sql("SELECT ticket_status FROM ticket WHERE trip_id = %s", [trip]) == [{"ticket_status": "cancelled"}]
    assert sql("SELECT amount FROM payment WHERE payment_type = 'refund' AND transaction_ref LIKE 'RF-T%%'") == [{"amount": 650}]
    assert sql("SELECT entry_status FROM waitlist_entry WHERE trip_id = %s", [trip]) == [{"entry_status": "expired"}]
    kinds = [(n["kind"], n.get("event_type")) for n in as_customer.get("/api/notifications").get_json()["items"]]
    assert ("booking", "trip_cancelled") in kinds
    assert err(as_company.post(f"/api/company/trips/{trip}/cancel", json={"reason": "again"})) == (409, "DUPLICATE")
    assert any(t["trip_id"] == trip for t in as_company.get("/api/company/trips?status=cancelled").get_json()["items"])


def test_delay_notifies_each_booking_once(setup, as_company, as_customer, sql):
    trip = make_trip(as_company, setup["route"], setup["vehicle"], setup["policy"]).get_json()["trip_id"]
    book_seat(sql, trip)
    r = as_company.post(f"/api/company/trips/{trip}/delay",
                        json={"new_departure_time": ts(20, 11), "new_arrival_time": ts(20, 17)})
    assert r.status_code == 200 and r.get_json()["trip_status"] == "delayed" and r.get_json()["bookings_notified"] == 1
    n = as_customer.get("/api/notifications").get_json()["items"][0]
    assert n["kind"] == "booking" and n["event_type"] == "trip_delayed" and "TSTPNR" in n["message"]
    # earlier than the current departure -> rejected
    assert err(as_company.post(f"/api/company/trips/{trip}/delay",
                               json={"new_departure_time": ts(20, 9), "new_arrival_time": ts(20, 15)})) == (400, "VALIDATION")


def test_complete_trip_flow(isolated_db, login, sql):
    rail = login("ops@railexpress.com")
    past = sql("SELECT trip_id FROM trip WHERE trip_code = 'RX-091'")[0]["trip_id"]
    future = sql("SELECT trip_id FROM trip WHERE trip_code = 'RX-111'")[0]["trip_id"]
    assert err(rail.post(f"/api/company/trips/{future}/complete")) == (409, "TRIP_NOT_FINISHED")
    # a ticket on the past trip (status changed directly because the trigger only allows open trips)
    sql("UPDATE trip SET departure_time = now() + interval '1 day', arrival_time = now() + interval '1 day 4 hours' WHERE trip_id = %s", [past])
    book_seat(sql, past, customer="ali@example.com", seat="3A", pnr="PSTRX1", price=450)
    sql("UPDATE trip SET departure_time = CURRENT_DATE - 1 + TIME '09:00', arrival_time = CURRENT_DATE - 1 + TIME '13:15' WHERE trip_id = %s", [past])
    assert any(t["trip_id"] == past for t in rail.get("/api/company/trips?status=past").get_json()["items"])
    r = rail.post(f"/api/company/trips/{past}/complete")
    assert r.status_code == 200 and r.get_json()["tickets_used"] == 1
    assert sql("SELECT booking_status FROM booking WHERE pnr_code = 'PSTRX1'") == [{"booking_status": "completed"}]
    assert err(rail.post(f"/api/company/trips/{past}/cancel", json={"reason": "x"})) == (409, "TRIP_CLOSED")


# ------------------------------------------------------------------ discounts & dashboard

def test_discounts(isolated_db, as_company, sql):
    body = {"code": "winter25", "discount_type": "percent", "discount_value": 25,
            "valid_from": ts(0)[:10], "valid_until": ts(30)[:10], "min_purchase": 100, "usage_limit": 10}
    r = as_company.post("/api/company/discounts", json=body)
    assert r.status_code == 201 and r.get_json()["code"] == "WINTER25"
    assert err(as_company.post("/api/company/discounts", json=body)) == (409, "DUPLICATE")
    assert err(as_company.post("/api/company/discounts", json={**body, "code": "X2X", "discount_value": 150})) == (400, "VALIDATION")
    assert err(as_company.post("/api/company/discounts", json={**body, "code": "BACKWARD", "valid_until": ts(-5)[:10]})) \
        == (400, "VALIDATION")
    items = {d["code"]: d for d in as_company.get("/api/company/discounts").get_json()["items"]}
    assert items["WINTER25"]["status"] == "active" and items["STUDENT10"]["times_used"] >= 0
    # unused -> deleted; used -> ended (history kept)
    assert as_company.delete(f"/api/company/discounts/{items['WINTER25']['discount_id']}").get_json()["action"] == "deleted"
    sid = items["STUDENT10"]["discount_id"]
    sql("INSERT INTO booking (customer_id, pnr_code, discount_id, discount_amount) VALUES (4, 'DSCUSE', %s, 10)", [sid])
    r = as_company.delete(f"/api/company/discounts/{sid}")
    assert r.get_json()["action"] == "ended"
    status = {d["code"]: d["status"] for d in as_company.get("/api/company/discounts").get_json()["items"]}
    assert status["STUDENT10"] == "expired"


def test_other_company_discount_is_404(as_company2, as_company):
    sid = next(d["discount_id"] for d in as_company.get("/api/company/discounts").get_json()["items"] if d["code"] == "STUDENT10")
    assert err(as_company2.delete(f"/api/company/discounts/{sid}")) == (404, "NOT_FOUND")


def test_dashboard(login):
    d = login("ops@railexpress.com").get("/api/company/dashboard").get_json()
    assert d["upcoming_trips"] == 4 and d["tickets_sold_30d"] == 2 and d["revenue_30d"] == 900
    assert d["routes"] == 2 and d["vehicles"] == 1 and len(d["next_trips"]) == 4
    assert d["next_trips"][0]["trip_code"] == "RX-111" and d["next_trips"][0]["sold_seats"] == 2
