"""Database access – the only way the application talks to PostgreSQL.

    from app.db import q, q1, tx

    rows = q("search_trips", origin_city="Ankara", ...)   # list[dict]; [] if no rows
    row  = q1("trip_header", trip_id=3)                   # dict | None
    with tx():                                            # one transaction, rollback on exception
        b = q1("insert_booking", ...)
        q("insert_ticket", booking_id=b["booking_id"], ...)

Outside tx() every statement commits on its own. One connection per request (taken from a pool).
"""
from contextlib import contextmanager

from flask import current_app, g
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .queries import get_query

_pool: ConnectionPool | None = None


def init_pool(url: str):
    global _pool
    if _pool is not None:
        _pool.close()
    # check=: a connection that died (e.g. the database was reset while the server runs) is replaced
    # before it is handed to a request instead of failing that request
    _pool = ConnectionPool(url, min_size=1, max_size=10, open=True, check=ConnectionPool.check_connection,
                           kwargs={"autocommit": True, "row_factory": dict_row})


def close_pool():
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def get_conn():
    """The connection of the current request / app context."""
    if "db_conn" not in g:
        g.db_conn = _pool.getconn()
        g.db_tx_depth = 0
    return g.db_conn


def release_conn(exc=None):
    conn = g.pop("db_conn", None)
    if conn is not None:
        _pool.putconn(conn)


def q(qid: str, **params) -> list[dict]:
    """Run the named query and return all rows (empty list for statements without RETURNING)."""
    with get_conn().cursor() as cur:
        cur.execute(get_query(qid), params or None)
        return cur.fetchall() if cur.description else []


def q1(qid: str, **params) -> dict | None:
    """Run the named query and return the first row or None."""
    rows = q(qid, **params)
    return rows[0] if rows else None


def execute_raw(sql_text: str, params=None) -> list[dict]:
    """For tests and scripts only – application code must use named queries."""
    with get_conn().cursor() as cur:
        cur.execute(sql_text, params)
        return cur.fetchall() if cur.description else []


@contextmanager
def tx():
    """Run the enclosed statements in one transaction (a nested tx() becomes a savepoint)."""
    conn = get_conn()
    with conn.transaction():
        yield conn
