"""Shared pytest fixtures (Part A). Everyone's tests use these.

The test database (TEST_DATABASE_URL, default mttbms_test) is dropped and re-created from db/*.sql
once per test session. Use the `reset_db` fixture in a test that must start from the original sample data.

Fixtures
    app            Flask app connected to the test database
    client         anonymous test client
    login(email)   -> new test client logged in as that user (password Demo1234!)
    as_customer    client logged in as jane@example.com    (user_id 4)
    as_customer2   client logged in as ali@example.com     (user_id 5)
    as_company     client logged in as ops@anadolubus.com  (user_id 2, Anadolu Bus)
    as_company2    client logged in as ops@skyline.com     (user_id 3, Skyline Air)
    as_admin       client logged in as admin@mttbms.com    (user_id 1)
    reset_db       re-create the test database before this test
    isolated_db    re-create it before AND after this test (use when your test leaves data others could trip on)
    sql(text, params=None) -> list[dict]   run raw SQL on the test database (for setup and checks)
"""
import os

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg.rows import dict_row

from app import create_app
from app import db as appdb
from app.dbsetup import recreate_database

load_dotenv()
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://mttbms:mttbms@localhost:5432/mttbms_test")
DEMO_PASSWORD = "Demo1234!"

CUSTOMER, CUSTOMER2 = "jane@example.com", "ali@example.com"
COMPANY, COMPANY2 = "ops@anadolubus.com", "ops@skyline.com"
ADMIN = "admin@mttbms.com"


@pytest.fixture(scope="session")
def app():
    recreate_database(TEST_DB_URL)
    application = create_app({"TESTING": True, "DATABASE_URL": TEST_DB_URL, "SECRET_KEY": "test"})
    yield application
    appdb.close_pool()


@pytest.fixture
def reset_db(app):
    appdb.close_pool()
    recreate_database(TEST_DB_URL)
    appdb.init_pool(TEST_DB_URL)


@pytest.fixture
def isolated_db(reset_db):
    yield
    appdb.close_pool()
    recreate_database(TEST_DB_URL)
    appdb.init_pool(TEST_DB_URL)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(app):
    def _login(email, password=DEMO_PASSWORD):
        c = app.test_client()
        r = c.post("/api/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.get_json()
        return c
    return _login


@pytest.fixture
def as_customer(login):
    return login(CUSTOMER)


@pytest.fixture
def as_customer2(login):
    return login(CUSTOMER2)


@pytest.fixture
def as_company(login):
    return login(COMPANY)


@pytest.fixture
def as_company2(login):
    return login(COMPANY2)


@pytest.fixture
def as_admin(login):
    return login(ADMIN)


@pytest.fixture
def sql(app):
    def _sql(text, params=None):
        with psycopg.connect(TEST_DB_URL, autocommit=True, row_factory=dict_row) as conn:
            cur = conn.execute(text, params)
            return cur.fetchall() if cur.description else []
    return _sql
