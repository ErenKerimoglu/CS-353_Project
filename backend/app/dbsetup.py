"""Create a database (time zone Europe/Istanbul) and load db/schema.sql, advanced.sql, seed.sql and seed_*.sql (same order as db/init.sh)."""
from pathlib import Path

import psycopg
from psycopg import sql

DB_DIR = Path(__file__).resolve().parents[2] / "db"


def script_files():
    files = [DB_DIR / "schema.sql", DB_DIR / "advanced.sql", DB_DIR / "seed.sql"]
    files += sorted(DB_DIR.glob("seed_*.sql"))
    return files


def recreate_database(url: str):
    """Drop the database of `url` (if it exists), create it again and load all scripts."""
    info = psycopg.conninfo.conninfo_to_dict(url)
    dbname = info["dbname"]
    admin_url = psycopg.conninfo.make_conninfo(url, dbname="postgres")
    with psycopg.connect(admin_url, autocommit=True) as conn:
        # close other client sessions (e.g. a running dev server); autovacuum workers are left alone –
        # DROP DATABASE stops them itself, and a non-superuser may not terminate them
        conn.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                     "WHERE datname = %s AND pid <> pg_backend_pid() AND backend_type = 'client backend'", [dbname])
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(dbname)))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname)))
        # trip times are Turkish local time: CURRENT_DATE / CURRENT_TIMESTAMP must use the same zone
        conn.execute(sql.SQL("ALTER DATABASE {} SET timezone TO 'Europe/Istanbul'").format(sql.Identifier(dbname)))
    with psycopg.connect(url, autocommit=True) as conn:
        for f in script_files():
            # no parameters -> sent with the simple query protocol, so a file may contain many statements
            conn.execute(f.read_text(encoding="utf-8"))
