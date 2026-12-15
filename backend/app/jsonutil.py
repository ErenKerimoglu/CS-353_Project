"""JSON conversion of database values (contract §4.4):
NUMERIC -> number, DATE / TIMESTAMP -> ISO string, INTERVAL -> integer minutes."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from flask.json.provider import DefaultJSONProvider


class DbJSONProvider(DefaultJSONProvider):
    sort_keys = False

    @staticmethod
    def default(o):
        if isinstance(o, Decimal):
            return float(o)
        if isinstance(o, datetime):
            return o.isoformat(timespec="seconds")
        if isinstance(o, (date, time)):
            return o.isoformat()
        if isinstance(o, timedelta):
            return int(o.total_seconds() // 60)
        return DefaultJSONProvider.default(o)
