<!--
Shared chapters of the final report. Assembled by Part E; everyone may suggest changes.
Keep the top-level "# ..." headings – each one goes to a fixed place in latex/main.tex.
-->

# System description

MTTBMS (Multi-modal Travel Ticket Booking and Management System) is a web application in which customers search,
compare, book and manage **bus, train and flight** tickets in one place. It has three kinds of users:

- **Customers** search one-way, round-trip and two-leg journeys, choose seats, book for up to nine passengers, pay
  (simulated), use discount codes and loyalty points, join a waiting list when a fare class is sold out, cancel with a
  refund computed from the company's cancellation policy, review completed trips and set price alerts.
- **Transportation companies** register and, once approved, define their stations' routes, vehicles with seat maps,
  cancellation policies, trips with fares per class, discount codes and a loyalty program; they can cancel a trip,
  which refunds and notifies every passenger automatically.
- **Administrators** approve or reject companies, suspend and reactivate accounts, moderate reviews and see reports
  such as the most popular routes.

The main flows are: *search → trip details → booking → payment → my reservations → cancellation*, the waiting list
(*fare full → join → a seat is released → offer → book*), and the company flow (*route → vehicle → policy → trip →
fares*). The additional functionality of the project is a **company loyalty program** with tiers, perks, point
earning and redemption.

# E/R changes

<!-- Ask every part whether they changed a table. If nothing changed, keep the sentence below. -->
No changes were made to the E/R diagram after the design report. The list of tables in the next section is generated
from the submitted `db/schema.sql` and marks every table or column added since the design report (none).

# Architecture

The system has three layers:

```
React (Vite) single-page app  --REST/JSON-->  Flask API (Python 3.12)  --psycopg 3-->  PostgreSQL 16
```

The browser talks only to the Flask API under `/api`. The API is organised in one Flask blueprint per feature
(`backend/app/routes/`), and every SQL statement lives in a named-query file per feature (`backend/app/sql/`).
All business rules that must hold under concurrent use – seat uniqueness, capacity, refund limits, loyalty balance,
waiting-list offers – are enforced in the database by constraints, views and triggers (`db/advanced.sql`); the
Python code checks input, ownership and the order of the steps of a transaction.

# Database access

The application uses no ORM. SQL statements are kept in `.sql` files as named blocks:

```sql
-- @loyalty_dashboard
SELECT ms.membership_no, ms.program_name, ms.tier_name, ms.points_balance, ...
FROM   v_membership_status ms ...
WHERE  ms.customer_id = :customer_id;
```

At start-up a loader reads all files, checks that every id is unique and converts `:name` parameters to psycopg's
bound parameters, so values are never concatenated into SQL (no SQL injection). Three helpers run them:
`q(id, **params)` returns all rows as dictionaries, `q1(...)` the first row, and `with tx():` groups several
statements into one transaction that is rolled back if any of them fails. A connection pool gives each request its
own connection; outside `tx()` every statement commits on its own.

# Constraints and errors

Rules are enforced in two places. The user interface prevents obvious mistakes (required fields, number ranges,
disabled buttons), and the API validates every input again. The database is the final authority: when a constraint
or trigger rejects a statement, a single error handler translates the PostgreSQL error into an HTTP status and a
stable error code, for example

| Database error | HTTP | Code shown to the client |
|---|---|---|
| unique index `ux_active_seat_per_trip` | 409 | `SEAT_TAKEN` |
| trigger `trg_check_ticket` (fare full, hint `join_waitlist`) | 409 | `FARE_FULL` |
| trigger `trg_check_redeem` | 409 | `INSUFFICIENT_POINTS` |
| unique `membership(customer_id, program_id)` | 409 | `ALREADY_MEMBER` |
| exclusion constraint `ex_vehicle_no_overlap` | 409 | `VEHICLE_BUSY` |
| any other check constraint | 400 | `INVALID_DATA` |

Every error has the same JSON body `{"error": {"code", "message", "hint"}}`, and every page shows the message in a red
banner, so the user always learns why an action failed.

# Authentication

Passwords are stored only as bcrypt hashes. After login the server keeps the user's id and role in a signed,
HTTP-only session cookie. Each endpoint is protected by a decorator (`@role("customer")`, `@role("company")`,
`@role("admin")`) and re-checks that the account is still active, so a suspended user is logged out at the next
request. Ownership is always checked in SQL with the user id taken from the session (for example
`WHERE m.membership_no = :membership_no AND m.customer_id = :customer_id`), never from the request.

# GUI

The front end is a React 18 single-page application built with Vite. A shared layer provides the API client, the
login state and a small set of components (`Page`, `DataTable`, `FormField`, `Button`, `ErrorBanner`,
`ConfirmDialog`, `Spinner`) and one style sheet, so all pages look alike. Each feature lives in its own folder and
registers its pages and navigation entries; the navigation bar shows only the entries of the logged-in user's role.
Every page handles three states – loading, error and empty – and formats money as `1.234,50 TRY`.

# Limitations

<!-- Shared limitations; each part adds its own under "# Limitations" in its file. -->
- Payments are simulated: card data is validated but never stored or sent anywhere.
- Notifications are shown inside the application only; no e-mail or SMS is sent.

# Advanced database components

<!-- Optional introduction; every part documents its own components in its file. -->
The following subsections show, for every view, trigger and constraint of `db/advanced.sql`, which user operation
fires it and what it changes, with the state before and after.

# Installation and maintenance

**Requirements:** Docker (or a local PostgreSQL 16), Python 3.12 or newer, Node.js 20 or newer.

1. **Database.** `docker compose up -d` starts PostgreSQL and, on the first start, loads `db/schema.sql`,
   `db/advanced.sql`, `db/seed.sql` and every `db/seed_*.sql`. Without Docker, create a user `mttbms` (password
   `mttbms`, with `CREATEDB`) and run `python reset_db.py` in `backend/`.
2. **Back end.** In `backend/`: `python -m venv .venv`, activate it, `pip install -r requirements.txt`,
   `cp .env.example .env`, then `python run.py` (<http://localhost:5000/api/health>).
3. **Front end.** In `frontend/`: `npm install`, then `npm run dev` (<http://localhost:5173>).

**Resetting the data:** `docker compose down -v && docker compose up -d`, or `python backend/reset_db.py`.
**Time zone:** the database runs in `Europe/Istanbul` (set by `db/init.sh` and `reset_db.py`), because trip times are
Turkish local time.
**Configuration:** `backend/.env` holds `DATABASE_URL`, `TEST_DATABASE_URL` and `SECRET_KEY`.
**Tests:** `cd backend && pytest` (uses a separate database `mttbms_test` that is re-created for every run).
`scripts/test_all.sh` also runs the end-to-end tests and prints a summary; it resets the development database.

**Demo accounts** (password `Demo1234!`):

| E-mail | Role |
|---|---|
| admin@mttbms.com | Administrator |
| ops@anadolubus.com | Company – Anadolu Bus |
| ops@skyline.com | Company – Skyline Air |
| ops@railexpress.com | Company – Rail Express (train) |
| info@egeexpress.com | Company – Ege Express, waiting for approval |
| jane@example.com, ali@example.com, zeynep@example.com | Customers |

# AI note

<!-- Adjust to what the group actually used. -->
AI tools were used to assist in writing parts of the code, the tests and this report. All generated material was
reviewed, tested and edited by the group members, who take full responsibility for the submitted work.
