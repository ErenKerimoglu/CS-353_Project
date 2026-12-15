# 00 – Shared Contract (read this first, everyone)

This file fixes everything the five parts share, so that **A, B, C, D and E can work in parallel without
waiting for each other**. If you need to change something in this file, announce it in the group first.

Source of truth for the database: `db/schema.sql`, `db/advanced.sql`, `db/seed.sql` and the design report
(`docs/design/group_4_design_report.pdf`, SQL in `docs/design/sql/queries.sql`).

| Part | Owner | Scope (vertical slice: back end + front end + tests + report) | Detail file |
|---|---|---|---|
| **A** | _name_ | Platform skeleton, authentication, account, notifications, administrator | `PART_A_platform_auth_admin.md` |
| **B** | _name_ | Trip search (one-way, round-trip, two-leg), trip details, seat map, reviews, price alerts | `PART_B_search_trips_reviews.md` |
| **C** | _name_ | Booking & payment, waiting list, my reservations, cancellation & refund | `PART_C_booking_reservations.md` |
| **D** | _name_ | Transportation company operations (routes, vehicles, policies, trips, fares, discounts, trip cancellation) | `PART_D_company_operations.md` |
| **E** | _name_ | Loyalty program (additional functionality), system-level tests (concurrency, E2E), report assembly | `PART_E_loyalty_testing.md` |

Each part is a **vertical slice**: the same person writes the SQL, the Flask endpoints, the React pages, the
tests and the report/manual sections of that feature. This is what makes the parts independent.

---

## 1. Only dependency: Phase 0 skeleton (Part A, first 1–2 days)

Everything below is created by **Part A in step A0** and merged to `main` first. While A0 is in progress the
others can already write their SQL files, their endpoint logic and their page components against the
interfaces in this document (they are fixed). After A0 is merged, everyone rebases and plugs in.

---

## 2. Technology (fixed)

| Layer | Choice |
|---|---|
| Database | PostgreSQL 16 (Docker) |
| Back end | Python 3.12, Flask 3, psycopg 3 (`psycopg[binary,pool]`), bcrypt. **No ORM.** |
| Front end | React 18 + Vite, `react-router-dom` 6, plain CSS (one shared `src/styles.css`). No UI framework. |
| Tests | pytest (API), Playwright (E2E, Part E) |

**New dependencies:** ask in the group; Part A adds them to `requirements.txt` / `package.json`.
Nobody else edits those two files.

---

## 3. Repository layout and file ownership

```
docker-compose.yml                    A
db/schema.sql, advanced.sql, seed.sql A (only A edits; changes announced in the group)
db/init.sh                            A   runs schema → advanced → seed → every db/seed_*.sql (alphabetical)
db/seed_b.sql … db/seed_e.sql         B…E  extra sample data for your part (optional)
backend/
  requirements.txt, run.py, .env.example                       A
  app/__init__.py      create_app(), registers all blueprints  A
  app/db.py            q(), q1(), tx()                         A
  app/queries.py       named-query loader                      A
  app/errors.py        ApiError + DB-error → HTTP mapping      A
  app/auth.py          login_required, role(), current_user()  A
  app/jsonutil.py      JSON encoder (Decimal, date, interval)  A
  app/jobs.py          register_job(fn, every_minutes)         A
  app/sql/a_auth_admin.sql   app/routes/auth.py, account.py, notifications.py, admin.py     A
  app/sql/b_search.sql       app/routes/search.py, trips.py, reviews.py, alerts.py          B
  app/sql/c_booking.sql      app/routes/bookings.py, waitlist.py                            C
  app/sql/d_company.sql      app/routes/company.py                                          D
  app/sql/e_loyalty.sql      app/routes/loyalty.py, app/services/loyalty.py                 E
  tests/conftest.py                                            A
  tests/test_a_*.py … tests/test_e_*.py                        owner of the part
frontend/
  package.json, vite.config.js (proxy /api → :5000)            A
  src/main.jsx, src/App.jsx, src/styles.css                    A
  src/api/client.js, src/auth/AuthContext.jsx                  A
  src/components/*  (Layout, NavBar, Button, FormField, DataTable, ErrorBanner, ConfirmDialog, Spinner, Page)  A
  src/parts/a/  src/parts/b/  src/parts/c/  src/parts/d/  src/parts/e/   one folder per part, each exports routes.jsx
e2e/                                   E (Playwright)
docs/implementation/                   everyone (own files)
```

**Rule: you only edit files you own.** `App.jsx` already imports `src/parts/<x>/routes.jsx` for all five parts
and `app/__init__.py` already registers all blueprints (A0 creates empty stubs), so nobody needs to touch them.

Git: one branch per part (`part-a`, `part-b`, …). Small pull requests into `main`; another member reviews.
Rebase on `main` daily.

---

## 4. Back-end conventions

### 4.1 Named queries
* Every SQL statement lives in your part's file `backend/app/sql/<part>.sql`, in the same format as
  `docs/design/sql/queries.sql`:
  ```sql
  -- @search_trips
  SELECT ... WHERE origin_city = :origin_city ...;
  ```
* **One statement per `-- @id`.** No `BEGIN/COMMIT` inside a file: the multi-statement blocks of the design
  report (e.g. `register_customer`, `create_booking`) are split into single statements and run inside one
  `tx()` in Python.
* Ids are globally unique. Reuse the design-report id when the statement is from the report.
* Parameters are written `:name` (the loader converts them to psycopg's `%(name)s`; `::type` casts are left alone).
  **Never** build SQL with f-strings or `+`.

### 4.2 Database helper (`app/db.py`, created in A0)
```python
from app.db import q, q1, tx

rows = q("search_trips", origin_city="Ankara", ...)   # -> list[dict] (empty list if no rows)
row  = q1("trip_header", trip_id=3)                   # -> dict | None
with tx():                                            # one transaction; commit at the end, rollback on exception
    b = q1("insert_booking", ...)
    q("insert_ticket", booking_id=b["booking_id"], ...)
```
Outside `tx()` every `q()` runs in its own transaction (autocommit). One DB connection per request (pool).

### 4.3 Authentication (`app/auth.py`, A0)
* Session cookie (Flask session, HttpOnly, SameSite=Lax). Session holds `user_id`, `role`.
* `@login_required` → 401 if not logged in. `@role("customer")`, `@role("company")`, `@role("admin")`
  (also accepts several: `@role("company", "admin")`) → 403 otherwise.
* `current_user()` → `{"user_id": 4, "role": "customer", "display_name": "Jane Doe", "email": "..."}`.
* **Ownership is checked in SQL**: every query for "my" data has `AND customer_id = :user_id` /
  `AND r.company_id = :user_id` with `user_id` taken from the session, never from the request body.

### 4.4 JSON format
* Request and response bodies are JSON, keys in `snake_case`.
* `NUMERIC` → number, `DATE` → `"2026-12-20"`, `TIMESTAMP` → `"2026-12-20T08:00:00"`,
  `INTERVAL` → **integer minutes**, with the key suffixed `_min` (e.g. `duration_min`). Rename interval
  columns in SQL accordingly (`... AS duration_min`) or let the encoder convert (`jsonutil.py`).
* Lists are returned as `{"items": [...]}`; single objects as the object itself.
* Created resources → HTTP 201 with the new id(s).

### 4.5 Errors (`app/errors.py`, A0)
All errors have the same body: `{"error": {"code": "SEAT_TAKEN", "message": "human readable text", "hint": null}}`.

| Situation | HTTP | code |
|---|---|---|
| `raise ApiError(400, "VALIDATION", "...")` – your own input checks | 400 | VALIDATION |
| not logged in / wrong role / not found | 401 / 403 / 404 | UNAUTHENTICATED / FORBIDDEN / NOT_FOUND |
| unique violation `ux_active_seat_per_trip` | 409 | SEAT_TAKEN |
| unique violation `app_user_email_key` | 409 | EMAIL_TAKEN |
| unique violation `ux_active_waitlist_entry` | 409 | ALREADY_WAITLISTED |
| unique violation `membership_customer_id_program_id_key` | 409 | ALREADY_MEMBER |
| unique violation `review_customer_id_trip_id_key` | 409 | ALREADY_REVIEWED |
| trigger exception with `HINT = 'join_waitlist'` (fare full) | 409 | FARE_FULL (hint `join_waitlist`) |
| trigger message starting `Insufficient points` | 409 | INSUFFICIENT_POINTS |
| exclusion violation `ex_vehicle_no_overlap` | 409 | VEHICLE_BUSY |
| any other trigger `RAISE EXCEPTION` | 409 | RULE_VIOLATION (message = trigger text) |
| other unique violation | 409 | DUPLICATE |
| check violation | 400 | INVALID_DATA |
| foreign-key violation | 400 | INVALID_REFERENCE |

If your part needs a new mapping, ask A (one line in `errors.py`).

### 4.6 Background jobs (`app/jobs.py`, A0)
`register_job(fn, every_minutes=1)` – a daemon thread calls `fn()` periodically; each call runs in its own
transaction. Used by C (`expire_offers`) and B (`match_price_alerts`).

### 4.7 Cross-part Python interface (Part E → Part C)
`app/services/loyalty.py` – A0 creates it with **stub** bodies; E replaces the bodies, C calls them. Signatures are fixed:
```python
def eligible_memberships(customer_id: int, trip_ids: list[int]) -> list[dict]:
    """Memberships of the customer in programs of companies operating these trips.
    [{"membership_no", "program_name", "company_name", "points_balance", "point_value"}]  (stub: [])"""

def redeem(membership_no: int, customer_id: int, booking_id: int, points: int) -> float:
    """Inside the caller's tx(): checks the membership belongs to the customer and its company operates a
    trip of the booking, inserts the redeem point_transaction and the 'points' payment.
    Returns the TRY value of the points. Raises ApiError / DB error (INSUFFICIENT_POINTS). (stub: raise ApiError(400,'VALIDATION','Loyalty not available'))"""

def earn_for_booking(booking_id: int) -> int:
    """Inside the caller's tx(): design query earn_points. Returns points earned (0 if no membership). (stub: 0)"""
```

---

## 5. Front-end conventions

* `src/api/client.js` (A0): `api.get(path, params)`, `api.post(path, body)`, `api.patch`, `api.del`.
  Paths are relative to `/api`. Resolves with the JSON body; rejects with
  `ApiErrorObj {status, code, message, hint}`.
* `useAuth()` (A0) → `{user, login(email, pw), logout(), refresh()}`; `user` is `current_user()` or `null`.
* `<RequireRole role="customer">…</RequireRole>` wraps protected routes (redirects to `/login`).
* Shared components (A0, in `src/components/`): `Page title`, `FormField label error`, `Button variant`,
  `DataTable columns rows empty`, `ErrorBanner error` (shows `error.message`), `ConfirmDialog`, `Spinner`.
  Use them for a uniform look; if A0 is not merged yet, write plain HTML and switch later.
* Each part exports from `src/parts/<x>/routes.jsx`:
  ```jsx
  export const routes = [{ path: "/search", element: <SearchPage/> }, ...];
  export const navItems = [{ role: "customer", label: "Search", to: "/search" }, ...];
  ```
* Every page handles three states: loading (`Spinner`), error (`ErrorBanner`), empty (`DataTable empty="..."`).
* Money is shown as `1.234,50 TRY` with `formatTRY()` from `src/api/format.js` (A0); dates as `21 Dec 2026 08:00`
  with `formatDateTime()`; durations with `formatMinutes(330)` → `5 h 30 min`.

### 5.1 Cross-part URLs and components (fixed)

| From → To | Contract |
|---|---|
| B → C (start a booking) | navigate to `/book?type=one_way&trips=3&class=economy&passengers=2` · round trip: `type=round_trip&trips=1,2&class=economy` (class may be a list `class=economy,business`, one per trip) · two-leg: `type=two_leg&trips=3,4&class=economy` · from a waiting-list offer: add `&waitlist_entry=7` |
| C → B (rate a past trip) | link to `/reviews/new?trip_id=5` |
| C → B (trip info) | link to `/trips/5` |
| C uses B's endpoints | `GET /api/trips/:id` (header), `GET /api/trips/:id/fares`, `GET /api/trips/:id/seats` – response shapes in Part B §2. Until B's code is merged, C uses the fixture `src/parts/c/fixtures.js` with exactly those shapes. |
| C embeds B's component | `import SeatMap from "../b/SeatMap"`; props `{seats, selectable, selected, allowedClass, onToggle}` (Part B §4). A0 creates a stub; until B merges, C may use its own grid with the same props. |
| C embeds E's component | `import RedeemPoints from "../e/RedeemPoints"`; props `{tripIds: number[], total: number, onChange: ({membership_no, points, value} \| null) => void}`. A0 creates a stub that renders nothing. |
| D's trip cancellation → customers | handled by trigger `trg_after_trip_cancellation` (no code in C needed) |
| Notifications | any part may insert notifications with A's helper query `insert_notification` (A §2) – but most are created by triggers |

---

## 6. Demo accounts (A0 replaces the placeholder hashes in `seed.sql`)

All passwords: **`Demo1234!`**

| Email | Role | Notes |
|---|---|---|
| admin@mttbms.com | admin | level 3 |
| ops@anadolubus.com | company | Anadolu Bus (bus), approved |
| ops@skyline.com | company | Skyline Air (airline), approved |
| jane@example.com | customer | has a past trip (review), Anadolu Club/SkyMiles via E's seed |
| ali@example.com | customer | |
| zeynep@example.com | customer | |

Seed trips are relative to `CURRENT_DATE` (+10, +14 days), so the data never goes stale.
Extra seed files (`db/seed_b.sql` …) must **not hard-code ids**: look them up
(`(SELECT user_id FROM app_user WHERE email='ops@skyline.com')`).

Reset everything: `docker compose down -v && docker compose up -d`.

---

## 7. Definition of done (every part)

1. All endpoints of your part implemented exactly as in your detail file, with role and ownership checks.
2. All pages implemented, each with loading / error / empty states, and reachable from the nav bar.
3. `pytest tests/test_<part>_*.py` passes on a freshly reset database, including the failure cases listed.
4. Your SQL ids that come from the design report are unchanged (or the change is written in your report notes).
5. Screenshots of every page of your part in `docs/final/screenshots/<part>/` (Part E's Playwright can produce them).
6. Your report and user-manual sections written in `docs/final/sections/<part>.md` (see your detail file).
