"""Part A1 – registration and login rules."""
import pytest

CUSTOMER = {"email": "Ece.Yilmaz@Example.com", "password": "Secret123", "first_name": "Ece", "last_name": "Yilmaz",
            "date_of_birth": "2000-05-05", "gender": "female", "nationality": "Turkey", "phone_number": "+90 555 111 22 33"}
COMPANY = {"email": "info@egeexpress-test.com", "password": "Secret123", "company_name": "Ege Express Test",
           "tax_number": "3333333399", "street": "Alsancak 3", "city": "Izmir", "country": "Turkey",
           "website": "egeexpress.com"}


def err(r):
    return r.status_code, r.get_json()["error"]["code"]


def test_register_customer_logs_in(isolated_db, client, sql):
    r = client.post("/api/auth/register/customer", json=CUSTOMER)
    assert r.status_code == 201, r.get_json()
    me = client.get("/api/auth/me").get_json()
    assert me["role"] == "customer" and me["email"] == "ece.yilmaz@example.com" and me["display_name"] == "Ece Yilmaz"
    phone = sql("SELECT phone_number FROM user_phone WHERE user_id = %s", [me["user_id"]])
    assert phone == [{"phone_number": "+905551112233"}]
    # same e-mail (any case) again
    assert err(client.post("/api/auth/register/customer", json={**CUSTOMER, "email": "ECE.YILMAZ@example.com"})) == (409, "EMAIL_TAKEN")
    assert client.get("/api/auth/email-taken?email=ece.yilmaz@example.com").get_json() == {"email_taken": True}


@pytest.mark.parametrize("field,value", [
    ("email", "not-an-email"), ("password", "short1"), ("password", "lettersonly"), ("first_name", ""),
    ("date_of_birth", "2999-01-01"), ("date_of_birth", "05/05/2000"), ("gender", "x"), ("phone_number", "0555"),
])
def test_register_customer_validation(client, sql, field, value):
    before = sql("SELECT COUNT(*) AS n FROM app_user")[0]["n"]
    assert err(client.post("/api/auth/register/customer", json={**CUSTOMER, field: value})) == (400, "VALIDATION")
    assert sql("SELECT COUNT(*) AS n FROM app_user")[0]["n"] == before          # nothing written


def test_company_registration_and_approval_flow(isolated_db, client, as_admin, sql):
    r = client.post("/api/auth/register/company", json=COMPANY)
    assert r.status_code == 201 and r.get_json()["account_status"] == "pending"
    cid = r.get_json()["user_id"]
    assert client.get("/api/auth/me").status_code == 401                        # not logged in
    login = {"email": COMPANY["email"], "password": COMPANY["password"]}
    assert err(client.post("/api/auth/login", json=login)) == (403, "ACCOUNT_PENDING")

    pending = as_admin.get("/api/admin/companies?status=pending").get_json()["items"]
    assert "Ege Express Test" in [c["company_name"] for c in pending]       # seeds may add other pending ones
    assert as_admin.post(f"/api/admin/companies/{cid}/approve").status_code == 200
    assert as_admin.post(f"/api/admin/companies/{cid}/approve").status_code == 404   # no longer pending

    r = client.post("/api/auth/login", json=login)
    assert r.status_code == 200 and r.get_json()["role"] == "company"
    row = sql("SELECT approval_status, approved_by, approval_date IS NOT NULL AS dated FROM company WHERE user_id=%s", [cid])
    assert row == [{"approval_status": "approved", "approved_by": 1, "dated": True}]
    titles = [n["title"] for n in client.get("/api/notifications").get_json()["items"]]
    assert "Company approved" in titles


def test_rejected_company_cannot_log_in(isolated_db, client, as_admin):
    cid = client.post("/api/auth/register/company", json=COMPANY).get_json()["user_id"]
    assert as_admin.post(f"/api/admin/companies/{cid}/reject").status_code == 200
    r = client.post("/api/auth/login", json={"email": COMPANY["email"], "password": COMPANY["password"]})
    assert err(r) == (403, "ACCOUNT_REJECTED")
    rejected = as_admin.get("/api/admin/companies?status=rejected").get_json()["items"]
    assert rejected[0]["user_id"] == cid and rejected[0]["decided_by"] == "Ayse Kaya"


def test_company_duplicate_name_and_bad_tax_number(client):
    assert err(client.post("/api/auth/register/company", json={**COMPANY, "company_name": "Anadolu Bus"})) == (409, "DUPLICATE")
    assert err(client.post("/api/auth/register/company", json={**COMPANY, "tax_number": "12"})) == (400, "VALIDATION")


def test_login_is_case_insensitive_for_email(client):
    r = client.post("/api/auth/login", json={"email": "  JANE@example.com ", "password": "Demo1234!"})
    assert r.status_code == 200
