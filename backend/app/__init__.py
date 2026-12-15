"""Flask application factory."""
import importlib
import logging
import os
from datetime import timedelta

from dotenv import load_dotenv
from flask import Flask

from . import db
from .errors import register_error_handlers
from .jobs import start_jobs
from .jsonutil import DbJSONProvider
from .queries import load_queries

# one module per blueprint in app/routes/ – owner in brackets (see docs/implementation/00_CONTRACT.md)
BLUEPRINT_MODULES = [
    "auth", "account", "notifications", "admin",      # Part A
    "search", "trips", "reviews", "alerts",           # Part B
    "bookings", "waitlist",                           # Part C
    "company",                                        # Part D
    "loyalty",                                        # Part E
]


def create_app(test_config: dict | None = None) -> Flask:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__)
    app.json = DbJSONProvider(app)
    app.config.update(
        DATABASE_URL=os.environ.get("DATABASE_URL", "postgresql://mttbms:mttbms@localhost:5432/mttbms"),
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        JSON_SORT_KEYS=False,
    )
    if test_config:
        app.config.update(test_config)

    load_queries()
    db.init_pool(app.config["DATABASE_URL"])
    app.teardown_appcontext(db.release_conn)
    register_error_handlers(app)

    for name in BLUEPRINT_MODULES:
        module = importlib.import_module(f".routes.{name}", __name__)
        app.register_blueprint(module.bp)

    # background jobs: not in tests, and only once when the debug reloader is active
    if not app.testing and (not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true"):
        start_jobs(app)
    return app
