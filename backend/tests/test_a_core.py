"""Part A0 – skeleton smoke tests (loader, errors, login, roles)."""
import pytest

from app.errors import ApiError
from app.queries import QUERIES, _convert


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.get_json() == {"status": "ok", "db": True}


def test_query_loader_converts_params_and_keeps_casts():
    s = _convert("SELECT :a::date, '08:00' AS t, x LIKE '%y' -- comment :b\nFROM t WHERE c = :c;")
    assert "%(a)s::date" in s and "'08:00'" in s and "%%y" in s and "%(c)s" in s and "(b)" not in s
    assert "login" in QUERIES


@pytest.mark.parametrize("email,role,name", [
    ("jane@example.com", "customer", "Jane Doe"),
    ("ops@anadolubus.com", "company", "Anadolu Bus"),
    ("admin@mttbms.com", "admin", "Ayse Kaya"),
])
def test_login_roles(client, email, role, name):
    r = client.post("/api/auth/login", json={"email": email, "password": "Demo1234!"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["role"] == role and body["display_name"] == name
    assert client.get("/api/auth/me").get_json()["email"] == email


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", json={"email": "jane@example.com", "password": "nope"})
    assert r.status_code == 401 and r.get_json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_login_missing_field(client):
    r = client.post("/api/auth/login", json={"email": "jane@example.com"})
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "VALIDATION"


def test_me_requires_login(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 401 and r.get_json()["error"]["code"] == "UNAUTHENTICATED"


def test_logout(as_customer):
    assert as_customer.post("/api/auth/logout").status_code == 204
    assert as_customer.get("/api/auth/me").status_code == 401


def test_suspended_user_is_logged_out(isolated_db, as_customer2, client, sql):
    sql("UPDATE app_user SET account_status = 'suspended' WHERE email = 'ali@example.com'")
    assert as_customer2.get("/api/auth/me").status_code == 401
    r = client.post("/api/auth/login", json={"email": "ali@example.com", "password": "Demo1234!"})
    assert r.status_code == 403 and r.get_json()["error"]["code"] == "ACCOUNT_SUSPENDED"


def test_unknown_route_is_json_404(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404 and r.get_json()["error"]["code"] == "NOT_FOUND"


def test_json_encoding(app):
    from datetime import date, datetime, timedelta
    from decimal import Decimal
    out = app.json.dumps({"p": Decimal("12.50"), "d": date(2026, 12, 20),
                          "t": datetime(2026, 12, 20, 8, 0), "i": timedelta(hours=5, minutes=30)})
    assert out == '{"p": 12.5, "d": "2026-12-20", "t": "2026-12-20T08:00:00", "i": 330}'


# ---- error mapping: trigger each database rule directly -------------------------------------

def _db_error(app, statement):
    """Run a raw statement inside a request context and return the translated error tuple."""
    import psycopg
    from app.db import execute_raw
    from app.errors import translate_db_error
    with app.test_request_context():
        try:
            execute_raw(statement)
        except psycopg.Error as e:
            return translate_db_error(e)
    return None


def test_error_email_taken(app):
    r = _db_error(app, "INSERT INTO app_user (email, password_hash) VALUES ('jane@example.com', 'x')")
    assert r[:2] == (409, "EMAIL_TAKEN")


def test_error_check_violation(app):
    r = _db_error(app, "UPDATE app_user SET account_status = 'weird' WHERE user_id = 4")
    assert r[:2] == (400, "INVALID_DATA")


def test_error_foreign_key(app):
    r = _db_error(app, "INSERT INTO user_phone VALUES (999999, '+900000000000')")
    assert r[:2] == (400, "INVALID_REFERENCE")


def test_error_vehicle_busy(app):
    # trip 3 uses vehicle 2 at +10 days 07:00-08:15; an overlapping trip of the same vehicle is rejected
    r = _db_error(app, "INSERT INTO trip (trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time) "
                       "SELECT 'X-1', 4, 2, 2, departure_time + interval '10 minutes', arrival_time "
                       "FROM trip WHERE trip_id = 3")
    assert r[:2] == (409, "VEHICLE_BUSY")


def test_error_fare_full_has_hint(isolated_db, app, sql):
    # bus trip 1 has 4 economy seats -> fill them, the 5th ticket is rejected by trg_check_ticket
    sql("INSERT INTO booking (customer_id, pnr_code, booking_status) VALUES (6, 'TFULL1', 'confirmed')")
    sql("""INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                               passenger_first_name, passenger_last_name, passenger_birth_date, price_paid)
           SELECT b.booking_id, n, 1, 'economy', 1, s, 'P', 'Q', '1990-01-01', 650
           FROM booking b, (VALUES (1,'1A'),(2,'1B'),(3,'2A'),(4,'2B')) v(n, s) WHERE b.pnr_code = 'TFULL1'""")
    r = _db_error(app, """INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, passenger_first_name,
                                              passenger_last_name, passenger_birth_date, price_paid)
                          SELECT booking_id, 5, 1, 'economy', 'X', 'Y', '1990-01-01', 650
                          FROM booking WHERE pnr_code = 'TFULL1'""")
    assert r == (409, "FARE_FULL", r[2], "join_waitlist")


def test_error_seat_taken(isolated_db, app, sql):
    sql("INSERT INTO booking (customer_id, pnr_code, booking_status) VALUES (6, 'TSEAT1', 'confirmed')")
    sql("""INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                               passenger_first_name, passenger_last_name, passenger_birth_date, price_paid)
           SELECT booking_id, 1, 1, 'economy', 1, '1A', 'P', 'Q', '1990-01-01', 650
           FROM booking WHERE pnr_code = 'TSEAT1'""")
    r = _db_error(app, """INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                                              passenger_first_name, passenger_last_name, passenger_birth_date, price_paid)
                          SELECT booking_id, 2, 1, 'economy', 1, '1A', 'X', 'Y', '1990-01-01', 650
                          FROM booking WHERE pnr_code = 'TSEAT1'""")
    assert r[:2] == (409, "SEAT_TAKEN")


def test_role_decorator(app):
    from flask import Blueprint
    from app.auth import role
    assert ApiError(403, "FORBIDDEN", "x").status == 403
    # customer cannot call an admin-only function
    with app.test_request_context():
        from flask import session
        session.update({"user_id": 4, "role": "customer", "email": "jane@example.com", "display_name": "Jane Doe"})
        f = role("admin")(lambda: "ok")
        with pytest.raises(ApiError) as e:
            f()
        assert e.value.code == "FORBIDDEN"
        assert role("customer", "admin")(lambda: "ok")() == "ok"
