# Part B – Implementation plan

How we build [`PART_B_search_trips_reviews.md`](PART_B_search_trips_reviews.md) (the spec) under the rules of
[`00_CONTRACT.md`](00_CONTRACT.md). The spec stays the authority for endpoints, pages and tests; this file adds
the order of work, the problems found in the spec, and the decisions taken.

## Progress

| Step | State |
|---|---|
| 1 – Sample data (`db/seed_b.sql`) | done |
| 2 – SQL (`b_search.sql`) | done; `tests/test_b_queries.py`, 22 tests |
| 3 – API | done; `tests/test_b_trips.py`, `test_b_search.py`, `test_b_reviews_alerts.py` |
| 4 – Pages | done; checked by hand in the browser (desktop and phone width), no automated UI tests |
| 5 – Report and manual | done; `docs/final/sections/b.md`, 16 screenshots (pandoc conversion not tested) |

Checked on 2026-12-15 against PostgreSQL 16: the whole suite (125 tests, Part A's included) passes.

### Local database
Normal way: `docker compose up -d` (port 5432), see `INTERFACES.md`. Any other PostgreSQL 16 works too: set both
URLs in `backend/.env`, then load the sample data from `backend/` with `python reset_db.py`.

---

## 1. What we own

| Area | Files |
|---|---|
| SQL | `backend/app/sql/b_search.sql`, `db/seed_b.sql` |
| API | `backend/app/routes/search.py`, `trips.py`, `reviews.py`, `alerts.py` |
| UI | `frontend/src/parts/b/` (incl. `SeatMap.jsx`, used by Part C) |
| Tests | `backend/tests/test_b_search.py`, `test_b_reviews_alerts.py` |
| Report | `docs/final/sections/b.md`, `docs/final/screenshots/b/` |

Branch: `part-b`. Nothing outside this list is edited.

**Dependency:** none left. Part A's skeleton (A0) is merged and `part-b` is based on it; we fill in its stubs.

---

## 2. Problems in the spec and how we handle them

### Need an answer from the group
| # | Problem | Proposal | Ask |
|---|---|---|---|
| 1 | **Book needs a fare class the API does not return.** The button links to `/book?...&class=<cheapest class>`, but no search response contains a class. | Add `book_class` to one-way and one per leg to round-trip / two-leg: the cheapest class with at least `passengers` free seats (`null` → show only **Details**). Extra keys break nobody. | C (inform) |
| 2 | **The database runs on UTC, trip times are Turkish local time.** Trips stay searchable and bookable for up to 3 hours after departure, and from 00:00 to 03:00 `CURRENT_DATE` is still yesterday. Affects refunds and the waiting list too. | Set the time zone of the database to `Europe/Istanbul` in `docker-compose.yml`. | A |

### We solve ourselves
| # | Problem | Decision |
|---|---|---|
| 3 | `available_seats` in `v_trip_search` **sums all classes**, and `min_price` ignores whether that class is sold out. A trip can match 3 passengers when no class has 3 seats, or show a price nobody can buy. | Keep the view and the report's query. `book_class` (#1) covers booking; the trip page shows real per-class numbers. State it in the limitations. |
| 4 | **Past tickets cannot be inserted on trip 5:** `trg_check_ticket` rejects trips that are not `scheduled`/`delayed`, and trip 5 ends `completed` in `seed.sql`. | In `seed_b.sql`: set the trip to `scheduled`, insert tickets, set them to `used`, set the trip back to `completed`. |
| 5 | **"3–4 reviews of trip 5 by different customers" is impossible:** there are 3 customers, one review each per trip, and the test needs Jane to have none. | Ali and Zeynep review trip 5 and one additional past Anadolu Bus trip = 4 reviews. The page lists reviews per *company*, so all 4 appear. |
| 6 | **No bus station or bus route for Izmir** (only the airport). | `seed_b.sql` adds station `Izmir Otogar` (`IZM-B`) and the route Istanbul Esenler → Izmir Otogar. |
| 7 | **Seeds can break tests.** D adds Ankara→Istanbul trains on day +10, where our tests expect trips 1 and 3. | Our seed adds no trips on +10 or +14. Tests check that expected trips are *included*, and look them up by trip code, not id. |
| 8 | **Alert job can notify twice** (Flask's debug reloader can run two processes, and `POST /alerts` runs the job too). | Lock the alerts with `FOR UPDATE SKIP LOCKED` in the same statement that deactivates them. |
| 9 | `INSERT ... RETURNING` cannot say which notification belongs to which alert. | Draw the ids first with `nextval(...)` in a CTE, then use them in both inserts. |
| 10 | `trip_header` lacks `trip_id`, `company_id`, `transport_type`. | Add them to the SELECT; note it as a change to the report's query. |
| 11 | Seats sort as text (`10A` before `2A`). | `SeatMap` sorts by row number, then letter. |
| 12 | `/trips/:id` also opens cancelled and past trips. | Show the status and hide the booking buttons unless the trip is open and in the future. |
| 13 | `test_a_core.py` leaves a ticket on seat 1A of trip 1 in the shared test database. | Our test files re-create the database before they start. |
| 14 | Guests must see "Search" in the menu. | `navItems` accepts `role: "guest"` (see `Layout.jsx`). |
| 15 | Two-leg results did not say where leg 1 starts and leg 2 ends (the wireframe shows both). | `search_two_leg` also returns `first_departs_from` and `second_arrives_at`. |

---

## 3. Steps

### Step 1 – Sample data (`db/seed_b.sql`)
All ids looked up by email / code. Aircraft 2 and the new bus must never overlap (`ex_vehicle_no_overlap`).

- Bus `06 AB 202`, standard, 40 economy seats `1A…10D`; station and route from #6.
- Trips:

| Code | Day | Leg | Time | Purpose |
|---|---|---|---|---|
| AB-105 | +11 | Ankara → Istanbul, bus | 08:00–13:30 | first leg, arrives Esenler |
| SK-403 | +11 | Istanbul → Izmir, air | 14:30–15:40 | 60 min after the bus → **rejected** (station change) |
| SK-405 | +11 | Istanbul → Izmir, air | 16:00–17:10 | 150 min after the bus → **valid two-leg** |
| SK-303 | +12 | Ankara → Istanbul, air | 09:00–10:15 | price / duration comparison |
| AB-107 | +12 | Istanbul → Izmir, bus | 09:00–17:00 | bus vs. air |
| AB-109 | +13 | Ankara → Istanbul, bus | 08:00–13:30 | |
| AB-206 | +15 | Istanbul → Ankara, bus | 16:00–21:30 | second return option |
| AB-104 | −15 | Ankara → Istanbul, bus | 08:00–13:30 | past trip for reviews |

- Past bookings, payments and reviews for Ali and Zeynep (#4, #5). Jane gets no review.

**Done when:** schema → advanced → seed → seed_b loads on an empty database with no error.

### Step 2 – SQL (`b_search.sql`)
- From the report: `search_trips` (+ `passengers`), `search_round_trip` (+ codes, arrivals), `search_two_leg`,
  `trip_header`, `trip_schedule`, `trip_fares`, `seat_map`; plus `book_class` where needed.
- New: `cities`, `approved_companies`, `policy_rules_of_trip`, `trip_company_reviews`, `can_review`,
  `insert_review`, `my_reviews`, `my_alerts`, `insert_alert`, `deactivate_alert`, `match_price_alerts`.
- Intervals are returned as `duration_min`, `connection_time_min`, `total_duration_min`.
- Class columns: `book_class` (one-way), `outbound_class` / `return_class`, `first_class` / `second_class`.
  Round-trip and two-leg also return company, departure and arrival of each leg, which the pages need.

**Done when:** every statement runs with sample parameters and gives the results listed in spec §B5.

### Step 3 – API
Build in this order, because Part C waits for the first one:
1. `trips.py`: `/trips/:id`, `/fares`, `/seats`, `/reviews`. **Merge as its own small PR.**
2. `search.py`: three searches, `/cities`, `/companies`; shared helpers to validate date, integer and choice.
3. `reviews.py`: check `can_review` first (403), then insert (409 on duplicates).
4. `alerts.py`: list, create, deactivate, background job; creating runs the matching once in the same request.

Write each file's tests with it, including the failure cases.
**Done when:** `pytest tests/test_b_*.py` passes on a reset database.

### Step 4 – Pages
1. `SeatMap.jsx` with the fixed props `{seats, selectable, selected, allowedClass, onToggle}`. **Merge early for C.**
2. `/trips/:id`
3. `/search`: three tabs, form state in the URL
4. `/alerts`, pre-fillable from an empty search
5. `/reviews/new` and `/reviews`

Wireframes: `search.png`, `trip_detail.png`, `round_trip.png`, `two_leg.png` in `docs/design/wireframes/`.
**Done when:** every page has loading, error and empty states and works against the real API.

### Step 5 – Report and manual
Spec §B6, plus the query changes (`passengers`, `book_class`, `trip_header` columns) and limitation #3.

---

## 4. If time gets short
The roadmap marks price alerts and reviews as "if time permits". Search, trip details and `SeatMap` come first
because they are must-haves and Part C depends on them. Anything dropped must also leave the user manual.
