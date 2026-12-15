"""Part C – helpers shared by the test_c_*.py files (request bodies, error extraction)."""

CARD = {"method": "credit_card", "card_holder": "Jane Doe", "card_number": "4111111111111111",
        "expiry": "12/40", "cvc": "123"}


def passenger(first="Jane", last="Doe", birth="1998-03-14", ptype="adult", seats=None):
    return {"first_name": first, "last_name": last, "birth_date": birth, "passenger_type": ptype,
            "seats": seats or {}}


def booking(trip_type="one_way", trips=(1,), classes=None, passengers=None, **extra):
    """Body for POST /api/bookings (defaults: one passenger, economy, trip 1, valid card)."""
    classes = classes or ["economy"] * len(trips)
    b = {"trip_type": trip_type,
         "segments": [{"segment_no": i, "trip_id": t, "fare_class": c}
                      for i, (t, c) in enumerate(zip(trips, classes), start=1)],
         "passengers": passengers or [passenger()],
         "payment": dict(CARD)}
    b.update(extra)
    return b


def err(r):
    """(status, error code) of an error response."""
    return r.status_code, r.get_json()["error"]["code"]


def count(sql, table):
    return sql(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"]


def book(client, **kw):
    """Create a booking and return its JSON (asserts 201)."""
    r = client.post("/api/bookings", json=booking(**kw))
    assert r.status_code == 201, r.get_json()
    return r.get_json()
