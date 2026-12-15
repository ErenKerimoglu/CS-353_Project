"""Part E – loyalty program: endpoints, service functions used by Part C, and the loyalty triggers
(trg_check_redeem, trg_update_tier) and view (v_membership_status) in action.

Bookings are inserted with SQL here, so these tests do not depend on Part C's booking endpoint.
"""
import threading
import time

import psycopg
import pytest

from app.db import tx
from app.errors import ApiError, translate_db_error
from app.services import loyalty as svc

JANE, ALI = 4, 5

THREE_TIERS = {
    "program_name": "Anadolu Plus",
    "points_per_try": 1.0,
    "point_value": 0.05,
    "tiers": [
        {"tier_name": "Bronze", "min_points": 0, "bonus_multiplier": 1.0, "perks": []},
        {"tier_name": "Silver", "min_points": 500, "bonus_multiplier": 1.5, "perks": ["Priority boarding"]},
        {"tier_name": "Gold", "min_points": 1500, "bonus_multiplier": 2.0,
         "perks": ["Free seat selection", "Extra baggage"]},
    ],
}


# ------------------------------------------------------------------ helpers

def membership_no(sql, customer_id, program_name):
    rows = sql("SELECT m.membership_no FROM membership m JOIN loyalty_program lp USING (program_id) "
               "WHERE m.customer_id = %s AND lp.program_name = %s", [customer_id, program_name])
    return rows[0]["membership_no"] if rows else None


def status(sql, mno):
    return sql("SELECT tier_name, points_balance, lifetime_points FROM v_membership_status "
               "WHERE membership_no = %s", [mno])[0]


def book(sql, customer_id, trip_id, fare_class, seats, price, pnr, status="confirmed"):
    """Insert a booking with one ticket per seat (what Part C's endpoint does) and return its id."""
    bid = sql("INSERT INTO booking (customer_id, pnr_code, booking_status) VALUES (%s, %s, %s) "
              "RETURNING booking_id", [customer_id, pnr, status])[0]["booking_id"]
    for n, seat in enumerate(seats, start=1):
        sql("""INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                                   passenger_first_name, passenger_last_name, passenger_birth_date,
                                   price_paid, ticket_status)
               SELECT %s, %s, trip_id, %s, vehicle_id, %s, 'P', 'Q', '1990-01-01', %s, 'confirmed'
               FROM trip WHERE trip_id = %s""", [bid, n, fare_class, seat, price, trip_id])
    return bid


def call(app, fn, *args):
    """Run a service function inside a request and a transaction, as Part C does."""
    with app.test_request_context():
        with tx():
            return fn(*args)


def db_error(app, fn, *args):
    """Run a service function and return the translated database error (status, code, message, hint)."""
    try:
        call(app, fn, *args)
    except psycopg.Error as e:
        return translate_db_error(e)
    raise AssertionError("expected a database error")


def err(r):
    return r.status_code, r.get_json()["error"]["code"]


# ------------------------------------------------------------------ seed data (E1)

def test_seed_dashboard_of_jane(reset_db, as_customer):
    r = as_customer.get("/api/loyalty/memberships")
    assert r.status_code == 200
    cards = {c["program_name"]: c for c in r.get_json()["items"]}
    club = cards["Anadolu Club"]
    assert (club["tier_name"], club["points_balance"], club["lifetime_points"]) == ("Silver", 670, 1170)
    assert club["balance_value_try"] == 67.0 and club["next_tier"] is None and club["company_name"] == "Anadolu Bus"
    sky = cards["SkyMiles"]
    assert (sky["tier_name"], sky["points_balance"], sky["next_tier"], sky["points_to_next_tier"]) == \
        ("Bronze", 0, "Silver", 2000)
    assert sky["perks"] == [] and sky["program_active"] is True


def test_seed_ali_has_no_membership(as_customer2):
    assert as_customer2.get("/api/loyalty/memberships").get_json()["items"] == []
    names = [p["program_name"] for p in as_customer2.get("/api/loyalty/programs").get_json()["items"]]
    assert names == ["Anadolu Club", "SkyMiles"]


def test_history_of_own_membership(as_customer, sql):
    mno = membership_no(sql, JANE, "Anadolu Club")
    body = as_customer.get(f"/api/loyalty/memberships/{mno}/history").get_json()
    assert body["membership"]["tier_name"] == "Silver"
    assert [(h["transaction_type"], h["points"], h["pnr_code"]) for h in body["items"]] == [
        ("earn", 220, "K4M9PZ"), ("redeem", -500, "K4M9PZ"), ("earn", 300, "PAST01"), ("earn", 650, "X7K2QA")]


def test_history_of_another_customers_membership_is_404(as_customer2, sql):
    mno = membership_no(sql, JANE, "Anadolu Club")
    assert err(as_customer2.get(f"/api/loyalty/memberships/{mno}/history")) == (404, "NOT_FOUND")
    assert err(as_customer2.get("/api/loyalty/memberships/999999/history")) == (404, "NOT_FOUND")


# ------------------------------------------------------------------ company creates, customer joins

def test_create_program_join_and_join_again(reset_db, as_company, as_customer2):
    r = as_company.post("/api/company/loyalty/programs", json=THREE_TIERS)
    assert r.status_code == 201, r.get_json()
    pid = r.get_json()["program_id"]

    programs = {p["program_id"]: p for p in as_company.get("/api/company/loyalty").get_json()["items"]}
    tiers = programs[pid]["tiers"]
    assert [(t["tier_name"], t["min_points"]) for t in tiers] == [("Bronze", 0), ("Silver", 500), ("Gold", 1500)]
    assert tiers[2]["perks"] == ["Extra baggage", "Free seat selection"]
    assert programs[pid]["member_count"] == 0 and programs[pid]["is_active"] is True

    listed = {p["program_id"]: p for p in as_customer2.get("/api/loyalty/programs").get_json()["items"]}
    assert listed[pid]["tiers"] == "Bronze > Silver > Gold" and listed[pid]["company_name"] == "Anadolu Bus"

    r = as_customer2.post("/api/loyalty/memberships", json={"program_id": pid})
    assert r.status_code == 201 and r.get_json()["membership_no"] > 0
    card = [c for c in as_customer2.get("/api/loyalty/memberships").get_json()["items"] if c["program_id"] == pid][0]
    assert (card["tier_name"], card["points_balance"], card["next_tier"], card["points_to_next_tier"]) == \
        ("Bronze", 0, "Silver", 500)

    assert err(as_customer2.post("/api/loyalty/memberships", json={"program_id": pid})) == (409, "ALREADY_MEMBER")
    assert pid not in [p["program_id"] for p in as_customer2.get("/api/loyalty/programs").get_json()["items"]]


def _with_tiers(*tiers):
    return dict(THREE_TIERS, program_name="Broken", tiers=list(tiers))


@pytest.mark.parametrize("body", [
    _with_tiers(),                                                                          # no tier
    _with_tiers({"tier_name": "Silver", "min_points": 100, "bonus_multiplier": 1.2}),       # no 0 tier
    _with_tiers({"tier_name": "A", "min_points": 0, "bonus_multiplier": 1},
                {"tier_name": "B", "min_points": 0, "bonus_multiplier": 1.5}),              # two 0 tiers
    _with_tiers({"tier_name": "A", "min_points": 0, "bonus_multiplier": 1.5},
                {"tier_name": "B", "min_points": 100, "bonus_multiplier": 1.2}),            # decreasing multiplier
    _with_tiers({"tier_name": "A", "min_points": 0, "bonus_multiplier": 1},
                {"tier_name": "B", "min_points": 100, "bonus_multiplier": 1.2},
                {"tier_name": "C", "min_points": 100, "bonus_multiplier": 1.3}),            # same min_points
    _with_tiers({"tier_name": "A", "min_points": 0, "bonus_multiplier": 1},
                {"tier_name": "a", "min_points": 100, "bonus_multiplier": 1.2}),            # same name
    _with_tiers({"tier_name": "A", "min_points": 0, "bonus_multiplier": 0.5}),              # multiplier < 1
    _with_tiers({"tier_name": "A", "min_points": -5, "bonus_multiplier": 1}),               # negative points
    dict(THREE_TIERS, program_name=""),                                                     # no name
    dict(THREE_TIERS, points_per_try=0),                                                    # points_per_try <= 0
    dict(THREE_TIERS, point_value="abc"),                                                   # not a number
])
def test_invalid_program_is_rejected(as_company, body):
    assert err(as_company.post("/api/company/loyalty/programs", json=body)) == (400, "VALIDATION")


def test_duplicate_program_name_is_409(as_company):
    body = dict(THREE_TIERS, program_name="Anadolu Club")
    assert err(as_company.post("/api/company/loyalty/programs", json=body)) == (409, "DUPLICATE")


def test_roles(as_customer, as_company, client):
    assert err(as_customer.get("/api/company/loyalty")) == (403, "FORBIDDEN")
    assert err(as_company.get("/api/loyalty/programs")) == (403, "FORBIDDEN")
    assert err(client.get("/api/loyalty/memberships")) == (401, "UNAUTHENTICATED")


def test_enroll_unknown_program_is_404(as_customer2):
    assert err(as_customer2.post("/api/loyalty/memberships", json={"program_id": 999999})) == (404, "NOT_FOUND")
    assert err(as_customer2.post("/api/loyalty/memberships", json={})) == (400, "VALIDATION")


# ------------------------------------------------------------------ earning (trg_update_tier)

def test_earn_points_and_tier_upgrade(reset_db, app, as_company, as_customer2, sql):
    pid = as_company.post("/api/company/loyalty/programs", json=THREE_TIERS).get_json()["program_id"]
    mno = as_customer2.post("/api/loyalty/memberships", json={"program_id": pid}).get_json()["membership_no"]

    # booking 1 on Anadolu Bus trip 1: 2 × 400 TRY at Bronze (×1.0) -> floor(800 × 1.0 × 1.0) = 800 -> Silver
    b1 = book(sql, ALI, 1, "economy", ["1A", "1B"], 400, "ELOY01")
    assert call(app, svc.earn_for_booking, b1) == 800
    assert status(sql, mno) == {"tier_name": "Silver", "points_balance": 800, "lifetime_points": 800}

    # booking 2 at Silver (×1.5): floor(650.33 × 1.0 × 1.5) = 975 -> lifetime 1775 -> Gold
    b2 = book(sql, ALI, 1, "economy", ["2A"], 650.33, "ELOY02")
    assert call(app, svc.earn_for_booking, b2) == 975
    assert status(sql, mno) == {"tier_name": "Gold", "points_balance": 1775, "lifetime_points": 1775}

    # calling it again for the same booking earns nothing
    assert call(app, svc.earn_for_booking, b2) == 0


def test_earn_in_every_matching_program_and_none_for_other_companies(reset_db, app, sql):
    # Jane is in Anadolu Club (Silver ×1.2, 0.5/TRY) and SkyMiles (Bronze ×1.0, 1/TRY)
    club, sky = membership_no(sql, JANE, "Anadolu Club"), membership_no(sql, JANE, "SkyMiles")
    bus = book(sql, JANE, 1, "economy", ["1A"], 650, "ELOY03")
    assert call(app, svc.earn_for_booking, bus) == 390                     # floor(650 × 0.5 × 1.2)
    assert status(sql, club)["points_balance"] == 670 + 390
    assert status(sql, sky)["points_balance"] == 0

    air = book(sql, JANE, 3, "economy", ["10A"], 1400, "ELOY04")
    assert call(app, svc.earn_for_booking, air) == 1400                    # floor(1400 × 1.0 × 1.0)
    assert status(sql, sky)["points_balance"] == 1400

    # no membership with this company -> 0; pending bookings earn nothing
    assert call(app, svc.earn_for_booking, book(sql, ALI, 1, "economy", ["1B"], 650, "ELOY05")) == 0
    assert call(app, svc.earn_for_booking, book(sql, JANE, 1, "economy", ["2A"], 650, "ELOY06", "pending")) == 0


# ------------------------------------------------------------------ redeeming (trg_check_redeem)

def test_redeem_more_than_balance_is_rejected_without_payment(reset_db, app, sql):
    club = membership_no(sql, JANE, "Anadolu Club")                         # balance 670
    bid = book(sql, JANE, 1, "economy", ["1A"], 650, "ELOY07", "pending")
    assert db_error(app, svc.redeem, club, JANE, bid, 671)[:2] == (409, "INSUFFICIENT_POINTS")
    assert sql("SELECT COUNT(*) AS n FROM payment WHERE booking_id = %s", [bid])[0]["n"] == 0
    assert status(sql, club)["points_balance"] == 670


def test_redeem_more_than_balance_via_http_error_body(reset_db, app, sql):
    """The trigger message is turned into the documented 409 body by the global error handler."""
    club = membership_no(sql, JANE, "Anadolu Club")
    bid = book(sql, JANE, 1, "economy", ["1A"], 650, "ELOY08", "pending")
    e = db_error(app, svc.redeem, club, JANE, bid, 10_000)
    assert e[1] == "INSUFFICIENT_POINTS" and "balance 670" in e[2]


def test_valid_redeem_creates_points_payment(reset_db, app, sql):
    club = membership_no(sql, JANE, "Anadolu Club")                         # balance 670, 0.10 TRY / point
    bid = book(sql, JANE, 1, "economy", ["1A"], 650, "ELOY09", "pending")
    assert call(app, svc.redeem, club, JANE, bid, 500) == 50.0
    pay = sql("SELECT amount, payment_type, payment_method FROM payment WHERE booking_id = %s", [bid])
    assert pay == [{"amount": 50, "payment_type": "charge", "payment_method": "points"}]
    tx_row = sql("SELECT points, transaction_type FROM point_transaction "
                 "WHERE membership_no = %s AND booking_id = %s", [club, bid])
    assert tx_row == [{"points": -500, "transaction_type": "redeem"}]
    assert status(sql, club) == {"tier_name": "Silver", "points_balance": 170, "lifetime_points": 1170}


def test_redeem_with_program_of_another_company_is_400(reset_db, app, sql):
    sky = membership_no(sql, JANE, "SkyMiles")
    sql("INSERT INTO point_transaction (membership_no, transaction_no, points, transaction_type) "
        "VALUES (%s, 1, 1000, 'earn')", [sky])
    bid = book(sql, JANE, 1, "economy", ["1A"], 650, "ELOY10", "pending")   # Anadolu Bus trip
    with pytest.raises(ApiError) as e:
        call(app, svc.redeem, sky, JANE, bid, 100)
    assert (e.value.status, e.value.code) == (400, "VALIDATION") and "cannot be used" in e.value.message


@pytest.mark.parametrize("points", [0, -5, 1.5, "10", True])
def test_redeem_requires_positive_integer(app, sql, points):
    with pytest.raises(ApiError) as e:
        call(app, svc.redeem, membership_no(sql, JANE, "Anadolu Club"), JANE, 1, points)
    assert e.value.status == 400


def test_redeem_someone_elses_membership_is_404(reset_db, app, sql):
    club = membership_no(sql, JANE, "Anadolu Club")
    bid = book(sql, ALI, 1, "economy", ["1A"], 650, "ELOY11", "pending")
    with pytest.raises(ApiError) as e:
        call(app, svc.redeem, club, ALI, bid, 100)
    assert e.value.status == 404


# ------------------------------------------------------------------ eligible memberships (RedeemPoints)

def test_eligible_memberships(as_customer, as_customer2):
    def names(client, ids):
        r = client.get("/api/loyalty/eligible", query_string={"trip_ids": ids})
        assert r.status_code == 200
        return sorted(m["program_name"] for m in r.get_json()["items"])

    assert names(as_customer, "1") == ["Anadolu Club"]
    assert names(as_customer, "3,4") == ["SkyMiles"]
    assert names(as_customer, "1,3") == ["Anadolu Club", "SkyMiles"]
    assert names(as_customer2, "1,3") == []
    item = as_customer.get("/api/loyalty/eligible?trip_ids=1").get_json()["items"][0]
    assert item["points_balance"] == 670 and item["point_value"] == 0.1
    assert err(as_customer.get("/api/loyalty/eligible")) == (400, "VALIDATION")


# ------------------------------------------------------------------ inactive program

def test_inactive_program_hidden_and_earns_nothing(reset_db, app, as_company, as_customer, as_customer2, sql):
    pid = sql("SELECT program_id FROM loyalty_program WHERE program_name = 'Anadolu Club'")[0]["program_id"]
    r = as_company.patch(f"/api/company/loyalty/programs/{pid}", json={"is_active": False})
    assert r.status_code == 200 and r.get_json()["is_active"] is False

    assert "Anadolu Club" not in [p["program_name"] for p in as_customer2.get("/api/loyalty/programs").get_json()["items"]]
    assert err(as_customer2.post("/api/loyalty/memberships", json={"program_id": pid})) == (404, "NOT_FOUND")
    assert as_customer.get("/api/loyalty/eligible?trip_ids=1").get_json()["items"] == []

    club = membership_no(sql, JANE, "Anadolu Club")
    bid = book(sql, JANE, 1, "economy", ["1A"], 650, "ELOY12")
    assert call(app, svc.earn_for_booking, bid) == 0
    assert status(sql, club)["points_balance"] == 670
    with pytest.raises(ApiError):
        call(app, svc.redeem, club, JANE, bid, 100)

    # re-activate
    as_company.patch(f"/api/company/loyalty/programs/{pid}", json={"is_active": True})
    assert "Anadolu Club" in [p["program_name"] for p in as_customer2.get("/api/loyalty/programs").get_json()["items"]]
    assert err(as_company.patch(f"/api/company/loyalty/programs/{pid}", json={"is_active": "no"})) == (400, "VALIDATION")


# ------------------------------------------------------------------ company management

def test_company_cannot_touch_other_companies_programs(as_company2, sql):
    pid = sql("SELECT program_id FROM loyalty_program WHERE program_name = 'Anadolu Club'")[0]["program_id"]
    assert err(as_company2.patch(f"/api/company/loyalty/programs/{pid}", json={"is_active": False})) == (404, "NOT_FOUND")
    assert err(as_company2.get(f"/api/company/loyalty/programs/{pid}/members")) == (404, "NOT_FOUND")
    assert err(as_company2.post(f"/api/company/loyalty/programs/{pid}/perks",
                                json={"tier_name": "Silver", "perk": "x"})) == (404, "NOT_FOUND")
    assert err(as_company2.post(f"/api/company/loyalty/programs/{pid}/tiers",
                                json={"tier_name": "Gold", "min_points": 5000, "bonus_multiplier": 2})) == (404, "NOT_FOUND")
    names = [p["program_name"] for p in as_company2.get("/api/company/loyalty").get_json()["items"]]
    assert names == ["SkyMiles"]


def test_members_and_report(as_company, sql):
    pid = sql("SELECT program_id FROM loyalty_program WHERE program_name = 'Anadolu Club'")[0]["program_id"]
    body = as_company.get(f"/api/company/loyalty/programs/{pid}/members").get_json()
    assert body["program"]["program_name"] == "Anadolu Club"
    assert [(m["customer_name"], m["tier_name"], m["points_balance"], m["lifetime_points"]) for m in body["items"]] == \
        [("Jane Doe", "Silver", 670, 1170)]
    report = as_company.get("/api/company/loyalty/report").get_json()["items"]
    assert [(r["program_name"], r["tier_name"], r["members"], r["outstanding_points"]) for r in report] == \
        [("Anadolu Club", "Silver", 1, 670)]


def test_add_tier_moves_existing_members_up(reset_db, as_company, as_customer, sql):
    pid = sql("SELECT program_id FROM loyalty_program WHERE program_name = 'Anadolu Club'")[0]["program_id"]
    gold = {"tier_name": "Gold", "min_points": 1100, "bonus_multiplier": 1.5, "perks": ["Free coffee"]}
    assert as_company.post(f"/api/company/loyalty/programs/{pid}/tiers", json=gold).status_code == 201
    card = [c for c in as_customer.get("/api/loyalty/memberships").get_json()["items"]
            if c["program_name"] == "Anadolu Club"][0]
    assert card["tier_name"] == "Gold" and card["perks"] == ["Free coffee"]        # Jane has 1170 lifetime

    bad = [
        {"tier_name": "Zero", "min_points": 0, "bonus_multiplier": 1},             # second entry tier
        {"tier_name": "Mid", "min_points": 1050, "bonus_multiplier": 1.6},         # above Gold's multiplier
        {"tier_name": "Top", "min_points": 3000, "bonus_multiplier": 1.4},         # below Gold's multiplier
        {"tier_name": "Gold", "min_points": 3000, "bonus_multiplier": 2},          # name exists
    ]
    for t in bad:
        assert err(as_company.post(f"/api/company/loyalty/programs/{pid}/tiers", json=t)) == (400, "VALIDATION"), t


def test_add_and_delete_perk(reset_db, as_company, sql):
    pid = sql("SELECT program_id FROM loyalty_program WHERE program_name = 'Anadolu Club'")[0]["program_id"]
    url = f"/api/company/loyalty/programs/{pid}/perks"
    assert as_company.post(url, json={"tier_name": "Silver", "perk": "Free tea"}).status_code == 201
    assert err(as_company.post(url, json={"tier_name": "Silver", "perk": "Free tea"})) == (409, "DUPLICATE")
    assert err(as_company.post(url, json={"tier_name": "Platinum", "perk": "x"})) == (404, "NOT_FOUND")
    tiers = [p for p in as_company.get("/api/company/loyalty").get_json()["items"] if p["program_id"] == pid][0]["tiers"]
    assert tiers[1]["perks"] == ["Free tea"]
    assert as_company.delete(url, json={"tier_name": "Silver", "perk": "Free tea"}).status_code == 204
    assert err(as_company.delete(url, json={"tier_name": "Silver", "perk": "Free tea"})) == (404, "NOT_FOUND")


# ------------------------------------------------------------------ simultaneous bookings of one customer

def _parallel(app, jobs):
    """Run each (fn, args) in its own thread, request and transaction, all starting together; the transaction
    stays open a moment after the call so that they overlap. Returns "ok:<value>" or the error code per job."""
    barrier, results = threading.Barrier(len(jobs)), [None] * len(jobs)

    def run(i, fn, args):
        with app.test_request_context():
            try:
                with tx():
                    barrier.wait()
                    value = fn(*args)
                    time.sleep(0.3)
                results[i] = f"ok:{value}"
            except psycopg.Error as e:
                results[i] = translate_db_error(e)[1] if translate_db_error(e) else type(e).__name__
            except ApiError as e:
                results[i] = e.code

    threads = [threading.Thread(target=run, args=(i, fn, args)) for i, (fn, args) in enumerate(jobs)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def test_simultaneous_redeems_cannot_spend_the_same_points(reset_db, app, sql):
    club = membership_no(sql, JANE, "Anadolu Club")                         # balance 670
    b1 = book(sql, JANE, 1, "economy", ["1A"], 650, "ECON01", "pending")
    b2 = book(sql, JANE, 1, "economy", ["1B"], 650, "ECON02", "pending")
    results = _parallel(app, [(svc.redeem, (club, JANE, b1, 400)), (svc.redeem, (club, JANE, b2, 400))])
    assert sorted(results) == ["INSUFFICIENT_POINTS", "ok:40.0"], results
    assert status(sql, club)["points_balance"] == 270
    assert sql("SELECT COUNT(*) AS n FROM payment WHERE payment_method = 'points' "
               "AND booking_id IN (%s, %s)", [b1, b2])[0]["n"] == 1


def test_simultaneous_earns_both_count(reset_db, app, sql):
    club = membership_no(sql, JANE, "Anadolu Club")                         # Silver x1.2, 0.5 / TRY
    b1 = book(sql, JANE, 1, "economy", ["1A"], 650, "ECON03")
    b2 = book(sql, JANE, 1, "economy", ["1B"], 650, "ECON04")
    results = _parallel(app, [(svc.earn_for_booking, (b1,)), (svc.earn_for_booking, (b2,))])
    assert results == ["ok:390", "ok:390"], results
    assert status(sql, club)["points_balance"] == 670 + 780
