"""Part A3 – administrator endpoints."""


def err(r):
    return r.status_code, r.get_json()["error"]["code"]


def test_admin_only(client, as_customer, as_company):
    for c, expected in ((client, 401), (as_customer, 403), (as_company, 403)):
        assert c.get("/api/admin/stats").status_code == expected
        assert c.get("/api/admin/users").status_code == expected


def test_stats_and_popular_routes(as_admin):
    s = as_admin.get("/api/admin/stats").get_json()
    assert s["customers"] >= 3 and s["companies_approved"] >= 2 and "revenue_this_month" in s
    routes = as_admin.get("/api/admin/reports/popular-routes").get_json()["items"]
    assert routes and {"route_name", "tickets_sold", "bookings", "revenue"} <= routes[0].keys()
    assert routes == sorted(routes, key=lambda r: (-r["tickets_sold"], -r["revenue"]))


def test_user_search_and_filters(as_admin):
    items = as_admin.get("/api/admin/users?q=jane").get_json()["items"]
    assert [u["email"] for u in items] == ["jane@example.com"]
    companies = as_admin.get("/api/admin/users?role=company").get_json()["items"]
    assert companies and all(u["role"] == "company" for u in companies)
    assert err(as_admin.get("/api/admin/users?role=pilot")) == (400, "VALIDATION")


def test_suspend_and_reactivate(isolated_db, as_admin, login, client):
    jane = login("jane@example.com")
    assert as_admin.post("/api/admin/users/4/suspend").get_json()["account_status"] == "suspended"
    assert jane.get("/api/auth/me").status_code == 401                          # kicked out immediately
    assert err(client.post("/api/auth/login", json={"email": "jane@example.com", "password": "Demo1234!"})) \
        == (403, "ACCOUNT_SUSPENDED")
    assert as_admin.get("/api/admin/users?status=suspended").get_json()["items"][0]["user_id"] == 4
    assert as_admin.post("/api/admin/users/4/reactivate").status_code == 200
    assert client.post("/api/auth/login", json={"email": "jane@example.com", "password": "Demo1234!"}).status_code == 200
    assert err(as_admin.post("/api/admin/users/4/reactivate")) == (400, "VALIDATION")   # not suspended any more


def test_cannot_suspend_self_or_unknown(as_admin):
    assert err(as_admin.post("/api/admin/users/1/suspend")) == (400, "VALIDATION")
    assert err(as_admin.post("/api/admin/users/999999/suspend")) == (404, "NOT_FOUND")


def test_create_admin_and_levels(isolated_db, as_admin, login):
    body = {"email": "second.admin@mttbms.com", "password": "Admin1234", "first_name": "Mert", "last_name": "Oz",
            "admin_level": 1}
    r = as_admin.post("/api/admin/admins", json=body)
    assert r.status_code == 201
    assert err(as_admin.post("/api/admin/admins", json=body)) == (409, "EMAIL_TAKEN")
    junior = login("second.admin@mttbms.com", "Admin1234")
    assert junior.get("/api/admin/stats").status_code == 200
    # a level-1 admin can neither create admins nor suspend the level-3 admin
    assert err(junior.post("/api/admin/admins", json={**body, "email": "third@mttbms.com"})) == (403, "FORBIDDEN")
    assert err(junior.post("/api/admin/users/1/suspend")) == (403, "FORBIDDEN")
    # but can suspend customers
    assert junior.post("/api/admin/users/6/suspend").status_code == 200


def test_review_moderation_changes_rating(isolated_db, as_admin, sql):
    sql("""INSERT INTO review (customer_id, trip_id, rating, comment) VALUES (4, 5, 1, 'Late and dirty')""")
    queue = as_admin.get("/api/admin/reviews").get_json()["items"]
    rid = next(r["review_id"] for r in queue if r["comment"] == "Late and dirty")

    def avg():   # company rating as shown by Part B's trip_header (hidden reviews excluded)
        return sql("""SELECT ROUND(AVG(rating), 1) AS a FROM review rv JOIN trip t ON t.trip_id = rv.trip_id
                      JOIN route r ON r.route_id = t.route_id
                      WHERE r.company_id = 2 AND rv.moderation_action IS DISTINCT FROM 'hidden'""")[0]["a"]
    with_review = avg()
    assert as_admin.post(f"/api/admin/reviews/{rid}/moderate", json={"action": "hidden"}).get_json()["moderation_action"] == "hidden"
    assert avg() != with_review or with_review is None
    hidden = as_admin.get("/api/admin/reviews?status=hidden").get_json()["items"]
    assert hidden[0]["review_id"] == rid and hidden[0]["moderated_by_name"] == "Ayse Kaya"
    assert err(as_admin.post(f"/api/admin/reviews/{rid}/moderate", json={"action": "delete"})) == (400, "VALIDATION")
    assert err(as_admin.post("/api/admin/reviews/999999/moderate", json={"action": "approved"})) == (404, "NOT_FOUND")
