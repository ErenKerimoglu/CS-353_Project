# Interfaces available from Part A (A0 skeleton) – exact names

Everything here exists on branch `part-a` / `main` after the merge and **will not be renamed**.
Use it as a cheat sheet; the contract (`00_CONTRACT.md`) explains the rules behind it.

## Run it

```bash
docker compose up -d                       # database (or: python backend/reset_db.py with a local PostgreSQL)
cd backend && pip install -r requirements.txt && cp .env.example .env && python run.py     # http://localhost:5000
cd frontend && npm install && npm run dev                                                   # http://localhost:5173
cd backend && pytest                       # tests (creates/drops the database mttbms_test)
```
Demo accounts (password `Demo1234!`): `admin@mttbms.com`, `ops@anadolubus.com` (Anadolu Bus), `ops@skyline.com`
(Skyline Air), `jane@example.com`, `ali@example.com`, `zeynep@example.com`.

---

## Back end (`backend/app/`)

### Your files (already created, empty)
| Part | Routes module(s) – each defines `bp = Blueprint(..., url_prefix="/api")` | SQL file |
|---|---|---|
| B | `routes/search.py`, `routes/trips.py`, `routes/reviews.py`, `routes/alerts.py` | `sql/b_search.sql` |
| C | `routes/bookings.py`, `routes/waitlist.py` | `sql/c_booking.sql` |
| D | `routes/company.py` | `sql/d_company.sql` |
| E | `routes/loyalty.py`, `services/loyalty.py` (replace stub bodies only) | `sql/e_loyalty.sql` |

All blueprints are already registered in `app/__init__.py` – just add `@bp.get(...)` / `@bp.post(...)` functions.
Paths inside a blueprint start after `/api`, e.g. `@bp.get("/search")` → `GET /api/search`.

### SQL files
```sql
-- @my_reservations
SELECT ... FROM v_booking_overview WHERE customer_id = :customer_id AND period = :period;
```
One statement per `-- @id`, no `BEGIN/COMMIT`, ids unique across all files (the app refuses to start on a
duplicate and tells you which files). `::date` casts and `'08:00'` literals are safe; `--` comments are removed.

### `app.db`
| Name | Signature | Use |
|---|---|---|
| `q` | `q(qid: str, **params) -> list[dict]` | run a named query; `[]` when there are no rows / no RETURNING |
| `q1` | `q1(qid: str, **params) -> dict \| None` | first row or `None` |
| `tx` | `with tx(): ...` | one transaction; any exception rolls everything back; nested `tx()` = savepoint |
| `execute_raw` | `execute_raw(sql_text, params=None)` | **tests/scripts only** |

Outside `tx()` each statement commits immediately. Pass every parameter the query uses (use `None` for "no filter").

### `app.auth`
| Name | Use |
|---|---|
| `@login_required` | any logged-in, active user (401 otherwise) |
| `@role("customer")`, `@role("company")`, `@role("admin")`, `@role("company", "admin")` | 401 if not logged in, 403 if wrong role |
| `current_user()` | `{"user_id", "role", "email", "display_name"}` or `None` – **take ids from here, never from the request** |

### `app.errors`
`ApiError(status, code, message, hint=None)` – `raise ApiError(400, "VALIDATION", "Passengers must be 1–9")`.
Database errors are converted automatically (`SEAT_TAKEN`, `EMAIL_TAKEN`, `ALREADY_WAITLISTED`, `ALREADY_MEMBER`,
`ALREADY_REVIEWED`, `VEHICLE_BUSY`, `FARE_FULL` + hint `join_waitlist`, `INSUFFICIENT_POINTS`, `RULE_VIOLATION`,
`DUPLICATE`, `INVALID_DATA`, `INVALID_REFERENCE`). Response body: `{"error": {"code", "message", "hint"}}`.

### `app.validation` (all raise `ApiError(400, "VALIDATION", ...)`)
| Name | Example |
|---|---|
| `get_json()` | `data = get_json()` – dict, never `None` |
| `require(data, *fields)` | `require(data, "trip_id", "fare_class")` |
| `int_param(name, default=None, min_value=None, max_value=None, required=False)` | `int_param("passengers", 1, 1, 9)` (query string) |
| `float_param(name, default=None)` | `float_param("max_price")` |
| `str_param(name, default=None, required=False, choices=None)` | `str_param("sort", "price", choices=["price","duration","departure"])` |
| `int_list_param(name, required=False)` | `?trip_ids=1,2` → `[1, 2]` |
| `date_param(name, required=False, default=None)` | `date_param("date", required=True)` → `date` |
| `int_value(v, name, min_value, max_value)`, `date_value(v, name)`, `datetime_value(v, name)` | for JSON body values |

### Responses
Return `jsonify(...)`. Lists as `{"items": rows}`, created → `jsonify({...}), 201`.
`Decimal` → number, dates → ISO strings, `INTERVAL` → **integer minutes** (name such keys `..._min`).

### Notifications (Part A)
Plain notification for any user: `q1("insert_notification", user_id=..., title="...", message="...")` → `{notification_id}`.
They appear on `/notifications` and in the bell. Notifications created by triggers (booking, cancellation, alert,
waiting list) are shown with a link to the related page automatically. After marking notifications read in your own
page, call `notifyUnreadChanged()` from `src/components/NotificationBell.jsx` to refresh the bell.

### Account (Part A)
`GET /api/account` → profile of the logged-in user: `role, email, first_name, last_name, date_of_birth, gender,
nationality` (customer) / `company_name, tax_number, street, city, country, website, approval_status` (company) /
`admin_level` (admin), plus `phones: [...]`.

### `app.jobs`
`register_job(fn, every_minutes=1)` – call at module level in your routes file. The function runs inside app
context and its own `tx()`. Not started in tests (call the function directly there).

### `app.services.loyalty` (E implements, C calls – signatures fixed)
```python
eligible_memberships(customer_id: int, trip_ids: list[int]) -> list[dict]   # stub: []
redeem(membership_no: int, customer_id: int, booking_id: int, points: int) -> float   # stub: raises ApiError 400
earn_for_booking(booking_id: int) -> int                                     # stub: 0
```

### Tests (`backend/tests/conftest.py`)
Name your file `tests/test_<part letter>_<topic>.py` (e.g. `test_c_booking.py`).
| Fixture | What you get |
|---|---|
| `client` | anonymous Flask test client |
| `as_customer` / `as_customer2` | logged in as jane (id 4) / ali (id 5) |
| `as_company` / `as_company2` | Anadolu Bus (id 2) / Skyline Air (id 3) |
| `as_admin` | admin (id 1) |
| `login(email)` | new client logged in as any user |
| `reset_db` | re-creates the test DB before the test (use when your test changes data others rely on) |
| `isolated_db` | re-creates it before **and after** the test – use it when your test leaves rows behind that could break later test files |
| `sql(text, params=None)` | raw SQL on the test DB for setup / assertions → `list[dict]` |

```python
def test_cancel_twice(reset_db, as_customer, sql):
    r = as_customer.post("/api/bookings/1/cancel", json={"reason": "x"})
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "NOTHING_TO_CANCEL"
```

---

## Front end (`frontend/src/`)

### Your folder
`src/parts/<b|c|d|e>/` – put pages and components there. Register them in **`src/parts/<x>/routes.jsx`**:
```jsx
import { RequireRole } from "../../auth/AuthContext";
import SearchPage from "./SearchPage";
export const routes = [
  { path: "/search", element: <SearchPage /> },                                            // public
  { path: "/alerts", element: <RequireRole role="customer"><AlertsPage /></RequireRole> },  // protected
];
export const navItems = [
  { role: ["guest", "customer"], label: "Search", to: "/search" },
  { role: "customer", label: "Price alerts", to: "/alerts" },
];
```
Roles in `navItems`: `"guest"` (not logged in), `"customer"`, `"company"`, `"admin"` or an array.
Add `end: true` to an item that should only be highlighted on exactly its path (e.g. `/company` when
`/company/trips` has its own item).
`/` already redirects: customer → `/search`, company → `/company`, admin → `/admin`, guest → `/login`.

### `src/api/client.js`
```js
import { api, ApiErrorObj } from "../../api/client";
api.get(path, params)        // params object → query string (null/"" skipped, arrays joined with ",")
api.post(path, body)  api.put(path, body)  api.patch(path, body)  api.del(path, params)
```
Path without `/api` (`api.get("/trips/3/seats")`). Resolves with JSON (`null` for 204). Rejects with
`ApiErrorObj {status, code, message, hint}` – e.g. `if (err.code === "FARE_FULL") ...`.

### `src/api/format.js`
`formatTRY(1234.5)` → `1.234,50 TRY` · `formatDateTime(iso)` → `21 Dec 2026, 08:00` · `formatDate(iso)` ·
`formatTime(iso)` → `08:00` · `formatMinutes(330)` → `5 h 30 min` · `toISODate(date)` → `2026-12-21`.

### `src/auth/AuthContext.jsx`
`const { user, loading, login, logout, refresh } = useAuth();` – `user` = `{user_id, role, email, display_name}` or `null`.
`<RequireRole role="customer">…</RequireRole>` or `role={["company","admin"]}` – redirects guests to `/login?next=...`.
`homePathFor(user)`.

### `src/components/` (import with `../../components/<Name>`)
| Component | Props |
|---|---|
| `Page` | `title`, `actions` (node shown at the right of the title), `children` |
| `FormField` | `label`, `error`, `hint`, `children` (your `<input>`/`<select>`/`<textarea>`) |
| `Button` | `variant` = `primary` \| `secondary` \| `danger` \| `link`, `loading`, `disabled`, `type`, `onClick` |
| `DataTable` | `columns=[{key, label, align?, render?(row)}]`, `rows`, `rowKey`, `empty`, `onRowClick?` |
| `ErrorBanner` | `error` (ApiErrorObj / string / null), `onClose?` |
| `Notice` | `type` = `success` \| `info` \| `warning`, `children` |
| `ConfirmDialog` | `open`, `title`, `message?`, `confirmLabel`, `cancelLabel`, `danger`, `busy`, `onConfirm`, `onCancel`, `children?` |
| `Spinner` | `label?` |

CSS classes you can use (`src/styles.css`): `card`, `form`, `form-row`, `muted`, `small`, `table`, `empty`,
`banner banner-error|success|info|warning`.

### Cross-part components (placeholders now, real ones from the owner later – props fixed)
| Component | Owner | Props |
|---|---|---|
| `src/parts/b/SeatMap.jsx` | B | `seats=[{seat_no, seat_class, seat_position, is_taken}]`, `selectable`, `selected=[seat_no]`, `allowedClass`, `onToggle(seat_no)` |
| `src/parts/e/RedeemPoints.jsx` | E | `tripIds`, `total`, `onChange({membership_no, points, value} \| null)` |

### Rules
- Only edit files in your own part (`backend/app/routes/<yours>.py`, `backend/app/sql/<yours>.sql`,
  `backend/tests/test_<x>_*.py`, `frontend/src/parts/<x>/`, `db/seed_<x>.sql`).
  Need something in a shared file (new dependency, new error code, CSS)? Ask Part A.
- Branch `part-<x>`, small pull requests into `main`, rebase on `main` often.
