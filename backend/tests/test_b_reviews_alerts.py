"""Part B: /api/reviews, /api/reviews/mine, /api/alerts and the alert job."""
from datetime import timedelta

import pytest

from app import db as appdb
from app.dbsetup import recreate_database
from app.jobs import registered_jobs, run_job_once
from app.routes.alerts import match_price_alerts_job

from .conftest import TEST_DB_URL


@pytest.fixture(scope="module", autouse=True)
def fresh_database(app):
    """Tests of other files may leave tickets behind, so this file starts from the sample data."""
    appdb.close_pool()
    recreate_database(TEST_DB_URL)
    appdb.init_pool(TEST_DB_URL)


@pytest.fixture(autouse=True)
def clean(sql, fresh_database):
    """Every test starts without alerts, notifications and reviews by Jane."""
    sql("DELETE FROM notification")                         # also removes alert_notification (ON DELETE CASCADE)
    sql("DELETE FROM price_alert")
    sql("DELETE FROM review WHERE customer_id = (SELECT user_id FROM app_user WHERE email = 'jane@example.com')")


@pytest.fixture
def trip_id(sql):
    return lambda code: sql("SELECT trip_id FROM trip WHERE trip_code = %s", (code,))[0]["trip_id"]


@pytest.fixture
def alert(sql):
    today = sql("SELECT CURRENT_DATE AS d")[0]["d"]

    def _alert(**changes):
        return {"origin_city": "Ankara", "destination_city": "Istanbul", "max_price": 2000,
                "start_date": (today + timedelta(days=9)).isoformat(),
                "end_date": (today + timedelta(days=10)).isoformat(), **changes}
    return _alert


def error(r):
    return r.status_code, r.get_json()["error"]["code"]


# ------------------------------------------------------------------ reviews

def test_review_a_past_trip_once(as_customer, trip_id):
    body = {"trip_id": trip_id("AB-103"), "rating": 4, "comment": "  Nice trip  "}
    r = as_customer.post("/api/reviews", json=body)
    assert r.status_code == 201 and isinstance(r.get_json()["review_id"], int)
    mine = as_customer.get("/api/reviews/mine").get_json()["items"]
    assert len(mine) == 1
    assert {k: mine[0][k] for k in ("trip_code", "company_name", "rating", "comment", "moderation_status")} == {
        "trip_code": "AB-103", "company_name": "Anadolu Bus", "rating": 4, "comment": "Nice trip",
        "moderation_status": "pending"}
    assert error(as_customer.post("/api/reviews", json=body)) == (409, "ALREADY_REVIEWED")


def test_review_appears_on_the_trip_page_until_hidden(as_customer, client, trip_id, sql):
    as_customer.post("/api/reviews", json={"trip_id": trip_id("AB-103"), "rating": 1, "comment": "Hide me"})

    def comments():
        return [r["comment"] for r in client.get(f"/api/trips/{trip_id('AB-101')}/reviews").get_json()["items"]]
    assert "Hide me" in comments()
    sql("UPDATE review SET moderated_by = 1, moderation_action = 'hidden' WHERE comment = 'Hide me'")
    assert "Hide me" not in comments()
    assert as_customer.get("/api/reviews/mine").get_json()["items"][0]["moderation_status"] == "hidden"


def test_review_not_eligible(as_customer, trip_id):
    for code in ("AB-101", "AB-104"):                       # future trip; past trip without a ticket
        r = as_customer.post("/api/reviews", json={"trip_id": trip_id(code), "rating": 5})
        assert error(r) == (403, "NOT_ELIGIBLE")
    assert error(as_customer.post("/api/reviews", json={"trip_id": 999999, "rating": 5})) == (404, "NOT_FOUND")


@pytest.mark.parametrize("changes", [
    {"rating": 0}, {"rating": 6}, {"rating": 4.5}, {"rating": True}, {"rating": "good"}, {"rating": None},
    {"trip_id": None}, {"trip_id": "x"}, {"comment": "x" * 1001}, {"comment": 5}])
def test_review_validation(as_customer, trip_id, changes):
    body = {"trip_id": trip_id("AB-103"), "rating": 5, **changes}
    assert error(as_customer.post("/api/reviews", json=body)) == (400, "VALIDATION")


def test_review_comment_is_optional(as_customer, trip_id):
    assert as_customer.post("/api/reviews", json={"trip_id": trip_id("AB-103"), "rating": 5}).status_code == 201
    assert as_customer.get("/api/reviews/mine").get_json()["items"][0]["comment"] is None


# ------------------------------------------------------------------ price alerts

def test_alert_matches_immediately(as_customer, alert, sql):
    r = as_customer.post("/api/alerts", json=alert())
    assert r.status_code == 201 and r.get_json()["matched"] is True
    items = as_customer.get("/api/alerts").get_json()["items"]
    assert items == [{"alert_id": r.get_json()["alert_id"], **alert(), "transport_type": None, "is_active": False}]
    notes = sql("SELECT u.email, n.message FROM notification n JOIN app_user u USING (user_id)")
    assert len(notes) == 1 and notes[0]["email"] == "jane@example.com"
    assert "from 650 TRY" in notes[0]["message"] and "AB-101" in notes[0]["message"]


def test_alert_without_match_waits_for_the_job(app, as_customer, alert, sql, trip_id):
    r = as_customer.post("/api/alerts", json=alert(max_price=10))
    assert r.status_code == 201 and r.get_json()["matched"] is False
    assert sql("SELECT * FROM notification") == []
    assert as_customer.get("/api/alerts").get_json()["items"][0]["is_active"] is True

    sql("UPDATE fare SET price = 9.50 WHERE trip_id = %s", (trip_id("AB-101"),))         # the company lowers the price
    try:
        run_job_once(app, match_price_alerts_job)
        run_job_once(app, match_price_alerts_job)
    finally:
        sql("UPDATE fare SET price = 650 WHERE trip_id = %s", (trip_id("AB-101"),))
    notes = sql("SELECT message FROM notification")
    assert len(notes) == 1 and "from 9,50 TRY" in notes[0]["message"]
    assert as_customer.get("/api/alerts").get_json()["items"][0]["is_active"] is False


def test_alert_job_is_registered():
    assert (match_price_alerts_job, 1) in registered_jobs()


def test_alert_respects_transport_type(as_customer, alert, sql):
    r = as_customer.post("/api/alerts", json=alert(transport_type="aircraft", max_price=1000))
    assert r.get_json()["matched"] is False                 # the bus is cheap enough, the flight is not


def test_deactivate_alert(as_customer, as_customer2, alert):
    alert_id = as_customer.post("/api/alerts", json=alert(max_price=10)).get_json()["alert_id"]
    assert error(as_customer2.delete(f"/api/alerts/{alert_id}")) == (404, "NOT_FOUND")
    assert as_customer2.get("/api/alerts").get_json()["items"] == []
    assert as_customer.get("/api/alerts").get_json()["items"][0]["is_active"] is True
    assert as_customer.delete(f"/api/alerts/{alert_id}").status_code == 204
    assert as_customer.get("/api/alerts").get_json()["items"][0]["is_active"] is False
    assert error(as_customer.delete("/api/alerts/999999")) == (404, "NOT_FOUND")


@pytest.mark.parametrize("changes", [
    {"start_date": "2099-01-02", "end_date": "2099-01-01"},
    {"start_date": "2020-01-01", "end_date": "2020-01-02"},
    {"start_date": "soon"}, {"end_date": None},
    {"destination_city": "Ankara"}, {"origin_city": ""}, {"origin_city": "x" * 61}, {"origin_city": 5},
    {"transport_type": "ship"}, {"transport_type": ["bus"]},
    {"max_price": 0}, {"max_price": "cheap"}, {"max_price": "nan"}, {"max_price": 1e12}])
def test_alert_validation(as_customer, alert, sql, changes):
    assert error(as_customer.post("/api/alerts", json=alert(**changes))) == (400, "VALIDATION")
    assert sql("SELECT * FROM price_alert") == []


# ------------------------------------------------------------------ roles

@pytest.mark.parametrize("method, path", [
    ("post", "/api/reviews"), ("get", "/api/reviews/mine"),
    ("get", "/api/alerts"), ("post", "/api/alerts"), ("delete", "/api/alerts/1")])
def test_only_customers(client, as_company, method, path):
    assert getattr(client, method)(path).status_code == 401
    assert getattr(as_company, method)(path).status_code == 403
