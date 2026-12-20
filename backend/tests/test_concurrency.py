"""Part E – system-level concurrency tests (PART_E §E7.1).

A real threaded HTTP server runs the app; every client has its own connection and session, and all
clients wait at a barrier so that their requests reach the server at the same moment.

What makes these pass: the booking transaction locks the fare row (FOR UPDATE) before it looks for free
seats, the cancellation locks the booking row, and the database itself rejects whatever would still slip
through (ux_active_seat_per_trip, trg_check_ticket, UNIQUE (booking_id, ticket_no)).
"""
import threading

import pytest
import requests
from werkzeug.serving import make_server

from .c_helpers import booking, passenger

JANE, ALI, ZEYNEP = "jane@example.com", "ali@example.com", "zeynep@example.com"
BUS = 1                                     # seed trip AB-101: one economy fare, seats 1A 1B 2A 2B
TIMEOUT = 60


@pytest.fixture
def server(isolated_db, app):
    """Base URL of the app served by a real multi-threaded HTTP server."""
    srv = make_server("127.0.0.1", 0, app, threaded=True)       # port 0 = any free port
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
    thread.join()
    srv.server_close()


def http_login(server, email):
    s = requests.Session()
    r = s.post(f"{server}/api/auth/login", json={"email": email, "password": "Demo1234!"}, timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return s


def same_session(session):
    """Another client (own connection) of the same logged-in user."""
    s = requests.Session()
    s.cookies.update(session.cookies)
    return s


def post_together(calls):
    """calls = [(session, url, body)]: send all at once, return [(status, error code or None)] in order."""
    barrier, results = threading.Barrier(len(calls)), [None] * len(calls)

    def run(i, session, url, body):
        barrier.wait()
        r = session.post(url, json=body, timeout=TIMEOUT)
        results[i] = (r.status_code, None if r.ok else r.json()["error"]["code"])

    threads = [threading.Thread(target=run, args=(i, *c)) for i, c in enumerate(calls)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def seat_body(seat=None):
    return booking(trips=(BUS,), passengers=[passenger(seats={"1": seat} if seat else None)])


def active_tickets(sql, seat=None):
    return sql("SELECT COUNT(*) AS n FROM ticket WHERE trip_id = %s AND ticket_status IN ('reserved', 'confirmed') "
               "AND (%s::text IS NULL OR seat_no = %s)", [BUS, seat, seat])[0]["n"]


def available(sql):
    return sql("SELECT available_seats FROM v_fare_availability "
               "WHERE trip_id = %s AND fare_class = 'economy'", [BUS])[0]["available_seats"]


def test_two_customers_book_the_same_last_seat(server, sql):
    jane, ali, zeynep = (http_login(server, e) for e in (JANE, ALI, ZEYNEP))
    url = f"{server}/api/bookings"
    for seat in ("1A", "1B", "2A"):                              # only 2B is left
        assert zeynep.post(url, json=seat_body(seat), timeout=TIMEOUT).status_code == 201
    assert available(sql) == 1
    bookings_before = sql("SELECT COUNT(*) AS n FROM booking")[0]["n"]

    results = post_together([(jane, url, seat_body("2B")), (ali, url, seat_body("2B"))])

    assert sorted(s for s, _ in results) == [201, 409], results
    assert [c for s, c in results if s == 409][0] in ("SEAT_TAKEN", "FARE_FULL"), results
    assert active_tickets(sql, "2B") == 1 and available(sql) == 0
    # the loser left nothing behind
    assert sql("SELECT COUNT(*) AS n FROM booking")[0]["n"] == bookings_before + 1


def test_two_customers_book_the_same_seat_while_others_are_free(server, sql):
    jane, ali = http_login(server, JANE), http_login(server, ALI)
    url = f"{server}/api/bookings"
    results = post_together([(jane, url, seat_body("1A")), (ali, url, seat_body("1A"))])
    assert sorted(results, key=lambda r: r[0]) == [(201, None), (409, "SEAT_TAKEN")]
    assert active_tickets(sql, "1A") == 1 and available(sql) == 3


def test_twenty_bookings_for_four_seats(server, sql):
    users = [http_login(server, e) for e in (JANE, ALI, ZEYNEP)]
    clients = [same_session(users[i % 3]) for i in range(20)]
    results = post_together([(c, f"{server}/api/bookings", seat_body()) for c in clients])
    assert results.count((201, None)) == 4, results
    assert results.count((409, "FARE_FULL")) == 16, results
    assert available(sql) == 0 and active_tickets(sql) == 4
    seats = sql("SELECT seat_no FROM ticket WHERE trip_id = %s AND ticket_status = 'confirmed' ORDER BY seat_no", [BUS])
    assert [s["seat_no"] for s in seats] == ["1A", "1B", "2A", "2B"]


def test_two_cancellations_of_the_same_booking(server, sql):
    jane = http_login(server, JANE)
    body = booking(trips=(BUS,), passengers=[passenger(), passenger("John")])
    r = jane.post(f"{server}/api/bookings", json=body, timeout=TIMEOUT)
    assert r.status_code == 201, r.text
    bid, paid = r.json()["booking_id"], r.json()["total_price"]

    url = f"{server}/api/bookings/{bid}/cancel"
    results = post_together([(jane, url, {"reason": "a"}), (same_session(jane), url, {"reason": "b"})])

    assert sorted(results, key=lambda x: x[0]) == [(200, None), (409, "NOTHING_TO_CANCEL")]
    per_ticket = sql("SELECT ticket_no, COUNT(*) AS n FROM cancellation WHERE booking_id = %s "
                     "GROUP BY ticket_no ORDER BY ticket_no", [bid])
    assert per_ticket == [{"ticket_no": 1, "n": 1}, {"ticket_no": 2, "n": 1}]
    refund = sql("SELECT COUNT(*) AS n, SUM(amount) AS total FROM payment "
                 "WHERE booking_id = %s AND payment_type = 'refund'", [bid])[0]
    assert refund["n"] == 2 and float(refund["total"]) == paid   # > 24 h before departure: full refund
    assert available(sql) == 4
