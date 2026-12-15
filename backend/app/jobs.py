"""Background jobs (contract §4.6).

    from app.jobs import register_job

    def expire_offers_job():
        q("expire_offers")

    register_job(expire_offers_job, every_minutes=1)     # call at import time of your routes module

A daemon thread runs every registered function periodically, each call inside app context + its own tx().
Jobs do not run in tests (call the function directly in your test instead).
"""
import logging
import threading
import time

log = logging.getLogger(__name__)
_JOBS: list[tuple] = []          # (fn, every_minutes)
_started = False


def register_job(fn, every_minutes: float = 1):
    _JOBS.append((fn, every_minutes))


def registered_jobs():
    return list(_JOBS)


def run_job_once(app, fn):
    from .db import tx
    with app.app_context():
        try:
            with tx():
                fn()
        except Exception:                     # a failing job must not stop the others
            log.exception("job %s failed", fn.__name__)


def start_jobs(app):
    global _started
    if _started or not _JOBS:
        return
    _started = True

    def loop():
        last = {fn: 0.0 for fn, _ in _JOBS}
        while True:
            now = time.monotonic()
            for fn, minutes in _JOBS:
                if now - last[fn] >= minutes * 60:
                    last[fn] = now
                    run_job_once(app, fn)
            time.sleep(5)

    threading.Thread(target=loop, name="mttbms-jobs", daemon=True).start()
