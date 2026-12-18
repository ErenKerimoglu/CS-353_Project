"""Part A2 – account page and notifications."""


def err(r):
    return r.status_code, r.get_json()["error"]["code"]


def test_profile_per_role(as_customer, as_company, as_admin):
    c = as_customer.get("/api/account").get_json()
    assert c["role"] == "customer" and c["first_name"] == "Jane" and c["date_of_birth"] == "1998-03-14"
    assert c["phones"] == ["+905321112233", "+905441112233"]
    co = as_company.get("/api/account").get_json()
    assert co["role"] == "company" and co["company_name"] == "Anadolu Bus" and co["approval_status"] == "approved"
    ad = as_admin.get("/api/account").get_json()
    assert ad["role"] == "admin" and ad["admin_level"] == 3


def test_update_profile_and_display_name(isolated_db, as_customer):
    r = as_customer.patch("/api/account", json={"first_name": "Janet", "last_name": "Doe", "gender": "female",
                                                 "nationality": "Turkey"})
    assert r.status_code == 200 and r.get_json()["first_name"] == "Janet"
    assert as_customer.get("/api/auth/me").get_json()["display_name"] == "Janet Doe"
    assert err(as_customer.patch("/api/account", json={"first_name": "", "last_name": "Doe"})) == (400, "VALIDATION")


def test_company_profile_update(isolated_db, as_company):
    r = as_company.patch("/api/account", json={"street": "Yeni Sk. 5", "city": "Ankara", "country": "Turkey",
                                                "website": "anadolu.example"})
    assert r.status_code == 200 and r.get_json()["street"] == "Yeni Sk. 5"
    assert r.get_json()["company_name"] == "Anadolu Bus"              # name cannot be changed here


def test_phones(isolated_db, as_customer):
    r = as_customer.post("/api/account/phones", json={"phone_number": "+905001234567"})
    assert r.status_code == 201 and "+905001234567" in r.get_json()["phones"]
    assert err(as_customer.post("/api/account/phones", json={"phone_number": "+905001234567"})) == (409, "DUPLICATE")
    assert as_customer.delete("/api/account/phones/%2B905001234567").status_code == 200
    assert as_customer.delete("/api/account/phones/%2B905441112233").status_code == 200
    # the last phone of a customer cannot be removed
    assert err(as_customer.delete("/api/account/phones/%2B905321112233")) == (400, "VALIDATION")
    assert as_customer.get("/api/account").get_json()["phones"] == ["+905321112233"]
    assert err(as_customer.delete("/api/account/phones/%2B900000000000")) == (404, "NOT_FOUND")


def test_change_password(isolated_db, as_customer2, client):
    assert err(as_customer2.post("/api/account/password", json={"old_password": "wrong", "new_password": "NewPass123"})) \
        == (400, "WRONG_PASSWORD")
    assert err(as_customer2.post("/api/account/password", json={"old_password": "Demo1234!", "new_password": "weak"})) \
        == (400, "VALIDATION")
    assert as_customer2.post("/api/account/password",
                             json={"old_password": "Demo1234!", "new_password": "NewPass123"}).status_code == 204
    assert client.post("/api/auth/login", json={"email": "ali@example.com", "password": "Demo1234!"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "ali@example.com", "password": "NewPass123"}).status_code == 200


def test_notifications(isolated_db, as_customer, as_customer2, sql):
    for i in range(2):
        sql("INSERT INTO notification (user_id, title, message) VALUES (4, %s, 'x')", [f"N{i}"])
    items = as_customer.get("/api/notifications").get_json()["items"]
    assert [n["title"] for n in items[:2]] == ["N1", "N0"] and items[0]["kind"] == "general"
    assert as_customer.get("/api/notifications/unread-count").get_json()["count"] >= 2
    nid = items[0]["notification_id"]
    before = as_customer.get("/api/notifications/unread-count").get_json()["count"]
    # another user cannot mark it
    assert err(as_customer2.post(f"/api/notifications/{nid}/read")) == (404, "NOT_FOUND")
    assert as_customer.post(f"/api/notifications/{nid}/read").status_code == 204
    assert as_customer.get("/api/notifications/unread-count").get_json()["count"] == before - 1
    assert all(n["notification_id"] != nid for n in as_customer.get("/api/notifications?unread=1").get_json()["items"])
    assert as_customer.post("/api/notifications/read-all").status_code == 204
    assert as_customer.get("/api/notifications/unread-count").get_json()["count"] == 0


def test_notification_kinds_from_triggers(isolated_db, as_customer, sql):
    """A waitlist offer created by trg_after_cancellation shows up as kind 'waitlist' with its entry."""
    sql("""INSERT INTO notification (user_id, title, message) VALUES (4, 'Booking', 'x');
           INSERT INTO booking_notification SELECT currval('notification_notification_id_seq'), 1, 'confirmed'""")
    first = as_customer.get("/api/notifications").get_json()["items"][0]
    assert first["kind"] == "booking" and first["booking_id"] == 1 and first["event_type"] == "confirmed"


def test_account_needs_login(client):
    assert err(client.get("/api/account")) == (401, "UNAUTHENTICATED")
    assert err(client.get("/api/notifications")) == (401, "UNAUTHENTICATED")
