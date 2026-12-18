"""Create the database if needed and (re)load db/schema.sql, advanced.sql, seed.sql and seed_*.sql
(same order as db/init.sh). The database time zone is Europe/Istanbul."""
from pathlib import Path

import psycopg
from psycopg import sql

DB_DIR = Path(__file__).resolve().parents[2] / "db"


def script_files():
    files = [DB_DIR / "schema.sql", DB_DIR / "advanced.sql", DB_DIR / "seed.sql"]
    files += sorted(DB_DIR.glob("seed_*.sql"))
    return files


def recreate_database(url: str):
    """Reset the database of `url` to the sample data.

    An existing database is not dropped: its schema `public` is dropped and created again. This keeps the
    connections of a running server alive (the next request simply sees the new data), which matters for the
    end-to-end tests that reset the data while Flask is running.
    """
    info = psycopg.conninfo.conninfo_to_dict(url)
    dbname = info["dbname"]
    admin_url = psycopg.conninfo.make_conninfo(url, dbname="postgres")
    with psycopg.connect(admin_url, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", [dbname]).fetchone()
        if not exists:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname)))
        # trip times are Turkish local time: CURRENT_DATE / CURRENT_TIMESTAMP must use the same zone
        conn.execute(sql.SQL("ALTER DATABASE {} SET timezone TO 'Europe/Istanbul'").format(sql.Identifier(dbname)))
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("SET timezone TO 'Europe/Istanbul'")
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")
        for f in script_files():
            # no parameters -> sent with the simple query protocol, so a file may contain many statements
            conn.execute(f.read_text(encoding="utf-8"))
