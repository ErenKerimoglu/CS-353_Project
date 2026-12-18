# Part A – Platform, Authentication, Account, Notifications, Administrator

**Read first:** `00_CONTRACT.md`. Design report: §3.1 (Login & Registration), §5 (Implementation plan).
**You own:** everything marked "A" in the contract §3.

Your first task (A0) unblocks the others, so do it first and merge it within **1–2 days**.

---

## A0. Skeleton (merge first)

### A0.1 Docker & database
- [x] `docker-compose.yml`: service `db` = `postgres:16`, env `POSTGRES_DB=mttbms`, `POSTGRES_USER=mttbms`,
      `POSTGRES_PASSWORD=mttbms`, port `5432:5432`, volume `pgdata`, mounts `./db:/db:ro` and
      `./db/init.sh:/docker-entrypoint-initdb.d/init.sh`.
- [x] `db/init.sh`: `psql -v ON_ERROR_STOP=1` on `/db/schema.sql`, `/db/advanced.sql`, `/db/seed.sql`, then every
      `/db/seed_*.sql` in alphabetical order.
- [x] `seed.sql`: replace the six placeholder hashes `$2b$12$hashA…F` with one real bcrypt hash of `Demo1234!`
      (generate once with `python -c "import bcrypt;print(bcrypt.hashpw(b'Demo1234!',bcrypt.gensalt(12)).decode())"`).
- [x] Check `docker compose up -d` builds the database without errors.

### A0.2 Back-end skeleton (`backend/`)
- [x] `requirements.txt`: `flask>=3`, `psycopg[binary,pool]>=3.1`, `bcrypt`, `python-dotenv`, `pytest`, `requests`.
- [x] `.env.example`: `DATABASE_URL=postgresql://mttbms:mttbms@localhost:5432/mttbms`, `SECRET_KEY=change-me`.
- [x] `run.py`: `create_app().run(port=5000, debug=True)`.
- [x] `app/queries.py`: at start-up read every `app/sql/*.sql`, split on `^-- @(\w+)`, drop comment-only lines,
      convert `:name` → `%(name)s` with regex `(?<![:\w]):(\w+)` (so `::date` is untouched), store in a dict;
      **fail at start-up** if an id appears twice.
- [x] `app/db.py`: `ConnectionPool(DATABASE_URL)`; `q(id, **params)` → list of dicts (`row_factory=dict_row`),
      `q1()` → first row or `None`, `tx()` context manager (nested `tx()` inside `tx()` just joins).
      Connection is taken per request (`flask.g`) and returned in `teardown_appcontext`.
- [x] `app/jsonutil.py`: Flask JSON provider: `Decimal`→float, `date/datetime`→ISO, `timedelta`→int minutes.
- [x] `app/errors.py`: `class ApiError(Exception)(status, code, message, hint=None)` + error handlers implementing
      **every row** of contract §4.5 (use `e.diag.constraint_name`, `e.diag.message_hint`, `e.diag.message_primary`
      of `psycopg.errors.UniqueViolation`, `ExclusionViolation`, `CheckViolation`, `ForeignKeyViolation`,
      `RaiseException`). Unknown errors → 500 `INTERNAL` (log the traceback, never send it).
- [x] `app/auth.py`: `login_required`, `role(*roles)`, `current_user()` as in contract §4.3.
- [x] `app/jobs.py`: `register_job(fn, every_minutes=1)`; started in `create_app()` unless `app.testing`.
- [x] `app/services/loyalty.py`: the three **stub** functions with the exact signatures of contract §4.7.
- [x] `app/__init__.py`: `create_app()` loads config, queries, JSON provider, errors; registers blueprints
      `auth, account, notifications, admin, search, trips, reviews, alerts, bookings, waitlist, company, loyalty`
      (create each `app/routes/<name>.py` as an empty `Blueprint` with `url_prefix="/api"` for the other parts).
- [x] Empty files `app/sql/b_search.sql`, `c_booking.sql`, `d_company.sql`, `e_loyalty.sql`.
- [x] `GET /api/health` → `{"status":"ok","db":true}` (runs `SELECT 1`).
- [x] `tests/conftest.py`: before the test session, drop & recreate a database `mttbms_test` and run the same
      scripts as `init.sh`; fixtures `client` (Flask test client), `login(client, email)` helper (password
      `Demo1234!`), `as_customer`, `as_company`, `as_admin` (logged-in clients for jane / Anadolu Bus / admin),
      and `reset_db` fixture (function-scoped, recreate the DB) for tests that need a clean state.

### A0.3 Front-end skeleton (`frontend/`)
- [x] Vite React app; `vite.config.js` proxy `/api` → `http://localhost:5000`.
- [x] `src/api/client.js`, `src/api/format.js` (`formatTRY`, `formatDateTime`, `formatDate`, `formatMinutes`).
- [x] `src/auth/AuthContext.jsx`: on load calls `GET /api/auth/me`; `useAuth()`; `RequireRole`.
- [x] `src/components/`: `Layout` (nav bar with items from all parts' `navItems` filtered by role, user name,
      notification bell with unread count, logout), `Page`, `FormField`, `Button`, `DataTable`, `ErrorBanner`,
      `ConfirmDialog`, `Spinner`.
- [x] `src/App.jsx`: router combining `routes` of `src/parts/a…e/routes.jsx`; `/` redirects by role
      (customer → `/search`, company → `/company`, admin → `/admin`, guest → `/login`).
- [x] Stub `routes.jsx` (empty arrays) in `src/parts/b…e/`, stub `src/parts/e/RedeemPoints.jsx` (returns `null`), stub `src/parts/b/SeatMap.jsx` (simple grid of buttons with the props of Part B §4).
- [x] `README.md` (root): how to run – `docker compose up -d`, `cd backend && pip install -r requirements.txt && python run.py`,
      `cd frontend && npm i && npm run dev`, demo accounts, how to run tests.

**A0 done when:** a fresh clone runs with the README commands, `/api/health` is ok, the empty app opens.

---

## A1. Authentication (design §3.1)

### SQL (`app/sql/a_auth_admin.sql`) – design ids
`login`, `login_display_name`, `email_taken`, plus the register blocks split into single statements:
`insert_app_user` (`INSERT INTO app_user (email,password_hash,account_status) VALUES (:email,:password_hash,:account_status) RETURNING user_id`),
`insert_customer`, `insert_user_phone`, `insert_company`, `insert_admin`.

### Endpoints
| Method & path | Role | Body / query | Response |
|---|---|---|---|
| `POST /api/auth/register/customer` | guest | `email, password, first_name, last_name, date_of_birth, gender, nationality, phone_number` | 201 `{user_id}` – also logs the user in |
| `POST /api/auth/register/company` | guest | `email, password, company_name, tax_number, street, city, country, website` | 201 `{user_id, account_status:"pending"}` – **not** logged in |
| `POST /api/auth/login` | guest | `email, password` | 200 `current_user()` |
| `POST /api/auth/logout` | any | – | 204 |
| `GET /api/auth/me` | any | – | 200 `current_user()` or 401 |
| `GET /api/auth/email-taken?email=` | guest | – | `{email_taken: bool}` |

Rules
- Validation (400 VALIDATION): email format; password ≥ 8 chars with a letter and a digit; customer ≥ 18 years old
  is **not** required (children are passengers, not account holders – but date of birth must be in the past);
  tax number 10 digits; phone `+` and 10–15 digits.
- Register customer = `insert_app_user` (status `active`) + `insert_customer` + `insert_user_phone` in one `tx()`.
- Register company = `insert_app_user` (status `pending`) + `insert_company` in one `tx()`.
- Login: wrong email **or** wrong password → 401 `INVALID_CREDENTIALS` (same message for both);
  `pending` → 403 `ACCOUNT_PENDING` "Your company account is waiting for administrator approval";
  `suspended` → 403 `ACCOUNT_SUSPENDED`. Password check with `bcrypt.checkpw`.
- On login `session.clear()` then set `user_id`, `role`.

### Pages (`src/parts/a/`)
- `/login` – email, password, error banner, links to both registration pages (wireframe `login.png`).
- `/register` – customer form (wireframe `register_customer.png`); live "email already used" check on blur.
- `/register/company` – company form (wireframe `register_company.png`); after success show
  "Your account will be active after an administrator approves it."

---

## A2. Account & notifications

### SQL (new ids)
`my_profile` (join app_user + customer/company/admin + `STRING_AGG(phone_number)`), `update_customer_profile`,
`update_company_profile`, `add_phone`, `delete_phone`, `get_password_hash`, `update_password`,
`my_notifications` (latest 50, newest first, with `is_read`; LEFT JOIN the four subclass tables to return a
`kind` = booking / cancellation / alert / waitlist and the related `booking_id`/`entry_id`),
`unread_count`, `mark_read` (`WHERE notification_id=:id AND user_id=:user_id`), `mark_all_read`,
`insert_notification` (for other parts, `RETURNING notification_id`).

### Endpoints
| Method & path | Role | Notes |
|---|---|---|
| `GET /api/account` | any logged in | profile incl. phones |
| `PATCH /api/account` | customer, company | editable: names, nationality / street, city, website |
| `POST /api/account/phones` · `DELETE /api/account/phones/:phone` | customer, company | keep at least one phone for customers |
| `POST /api/account/password` | any | `old_password, new_password`; wrong old → 400 |
| `GET /api/notifications` | any | `{items:[{notification_id,title,message,created_at,is_read,kind,booking_id,entry_id}]}` |
| `GET /api/notifications/unread-count` | any | `{count}` (the bell polls it every 30 s) |
| `POST /api/notifications/:id/read` · `POST /api/notifications/read-all` | any | 204 |

### Pages
- `/account` – profile form, phone list, change password.
- `/notifications` – list; unread in bold; click marks read; waitlist notifications show a link to `/waitlist`,
  booking/cancellation ones to `/bookings/:booking_id`.

---

## A3. Administrator (design §3.1 "Administrator Accounts")

### SQL – design ids
`pending_companies`, `approve_company` (split into `approve_company_row` + `activate_user`), `create_admin`
(split), `suspend_account`, `reactivate_account`, `report_popular_routes`.
New ids: `reject_company` (`approval_status='rejected', approved_by=:admin_id, approval_date=CURRENT_DATE`
– the CHECK requires `approved_by` for every non-pending status; user stays `pending` so login is refused),
`all_users` (email, role, display name, status, registration date; filters `:q` on email/name with `ILIKE`,
`:role`, `:status`, each optional via `CAST(:x AS TEXT) IS NULL OR ...`), `unmoderated_reviews`
(review + customer name + trip code + company, `moderated_by IS NULL`, oldest first),
`moderate_review` (`SET moderated_by=:admin_id, moderation_action=:action, moderated_at=now()`),
`admin_stats` (counts: customers, companies by status, trips upcoming, bookings this month, revenue this month
= charges − refunds).

### Endpoints (all `@role("admin")`)
| Method & path | Notes |
|---|---|
| `GET /api/admin/stats` | dashboard numbers |
| `GET /api/admin/companies?status=pending` | |
| `POST /api/admin/companies/:id/approve` · `/reject` | 404 if not pending |
| `GET /api/admin/users?q=&role=&status=` | |
| `POST /api/admin/users/:id/suspend` · `/reactivate` | cannot suspend yourself (400) |
| `POST /api/admin/admins` | `email, password, first_name, last_name, admin_level`; only `admin_level = 3` may create admins (403) |
| `GET /api/admin/reviews?status=unmoderated` | |
| `POST /api/admin/reviews/:id/moderate` | `{action: "approved" \| "hidden"}` |
| `GET /api/admin/reports/popular-routes` | view `v_popular_routes` |

### Pages (wireframe `admin_accounts.png`)
- `/admin` – stats cards + top-10 popular routes table.
- `/admin/companies` – tabs Pending / Approved / Rejected; Approve / Reject buttons with `ConfirmDialog`.
- `/admin/users` – search box, role & status filters, Suspend / Reactivate; "Create administrator" form.
- `/admin/reviews` – queue of unmoderated reviews, Approve / Hide.

---

## A4. Tests (`tests/test_a_auth.py`, `tests/test_a_admin.py`)
- register customer → 201, then `/auth/me` returns role customer; same email again → 409 EMAIL_TAKEN.
- register company → login refused with ACCOUNT_PENDING → admin approves → login works, role company.
- wrong password → 401; suspended user → 403 ACCOUNT_SUSPENDED; reactivated → login works.
- customer calling `/api/admin/stats` → 403; guest → 401.
- password change: old password no longer works.
- notifications: insert one via `insert_notification`, list shows it unread, mark read → unread count decreases;
  user B cannot mark user A's notification (no row changed → 404).
- moderation: hidden review no longer counted in `company_rating` of B's `trip_header` (query directly).
- error mapping unit tests: one test per row of contract §4.5 that A can trigger directly in SQL.

## A5. Final report & manual sections (`docs/final/sections/a.md`)
- Implementation details: architecture diagram (React → Flask → psycopg → PostgreSQL), how SQL is sent to the DB
  (named-query loader + parameter binding, with a short code excerpt), transactions (`tx()`), error mapping
  table, authentication & roles, password hashing, how the GUI is structured (router, shared components).
- Installation & maintenance part of the user manual: prerequisites, start/stop, reset & reseed, run tests,
  configuration (`.env`), demo accounts, troubleshooting (port in use, DB not ready).
- User manual: registration (customer, company), login, account page, notifications, every admin page – with screenshots.
- Advanced components triggered by your part: constraint `CHECK ((approval_status='pending') = (approved_by IS NULL))`
  in action (approve / reject), review moderation affecting the rating.
