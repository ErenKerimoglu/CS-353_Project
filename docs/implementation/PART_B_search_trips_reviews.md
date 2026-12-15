# Part B – Trip Search, Trip Details, Seat Map, Reviews, Price Alerts

**Read first:** `00_CONTRACT.md`. Design report: §3.2 (a.i)–(a.iv), §4.1 views `v_trip_search`, `v_fare_availability`.
**You own:** `backend/app/sql/b_search.sql`, `backend/app/routes/{search,trips,reviews,alerts}.py`,
`frontend/src/parts/b/`, `tests/test_b_*.py`, `db/seed_b.sql`.
**Independent of others:** you only read tables that `seed.sql` already fills. Your endpoints `GET /api/trips/:id`,
`/fares`, `/seats` are **used by Part C**, so keep their response shapes exactly as in §2.

---

## B1. Sample data (`db/seed_b.sql`)
Seed has only 5 trips. Add enough to make search interesting (look ids up, never hard-code):
- [ ] Use the two existing companies (a train company is added by Part D's seed): 4–6 more Anadolu Bus trips Ankara↔Istanbul and Istanbul→Izmir on days +10…+15 (bus vehicle 1 has 4
      seats – add a second bus with 40 seats `1A…10D`, window = A/D, aisle = B/C, plate `06 AB 202`, class standard),
      2–3 more Skyline Air flights.
- [ ] At least one combination that only works as **two-leg with a station change** (bus arrives Istanbul Esenler,
      flight leaves Istanbul Airport ≥ 2 h later) and one that is rejected (< 2 h).
- [ ] 3–4 reviews of the past trip 5 by different customers (need past tickets for them: add a past booking for
      ali & zeynep the same way `seed.sql` does for Jane).

## B2. Endpoints

All query parameters are strings in the URL; convert and validate in Python (400 VALIDATION on bad values).
Search endpoints are **public** (guest allowed); a guest who clicks "Book" is sent to `/login?next=...`.

| Method & path | SQL id (design) | Params → response `items[]` fields |
|---|---|---|
| `GET /api/search` | `search_trips` | `origin_city, destination_city, date` (required); `transport_type` (bus\|train\|aircraft), `max_price`, `max_hours`, `company_id`, `passengers` (default 1 – add `AND available_seats >= :passengers`), `sort` (price\|duration\|departure, default price) → `trip_id, trip_code, transport_type, company_name, origin_station, destination_station, departure_time, arrival_time, duration_min, min_price, available_seats` |
| `GET /api/search/round-trip` | `search_round_trip` | `origin_city, destination_city, out_date, return_date, passengers` → `outbound_trip, outbound_company, outbound_departure, return_trip, return_company, return_departure, total_price` (+ add `outbound_code, return_code, outbound_arrival, return_arrival` to the SELECT) |
| `GET /api/search/two-leg` | `search_two_leg` | `origin_city, destination_city, date, passengers, min_connection_min=45, max_connection_min=360` → `first_trip, first_code, first_arrives_at, second_trip, second_code, second_departs_from, connection_city, connection_time_min, total_price, total_duration_min` |
| `GET /api/cities` | new `cities` | `SELECT DISTINCT city FROM station ORDER BY city` → `items: ["Ankara", ...]` |
| `GET /api/companies` | new `approved_companies` | `user_id, company_name` of approved companies (for the filter) |
| `GET /api/trips/:id` | `trip_header` + `trip_schedule` | object: `trip_id, trip_code, departure_time, arrival_time, duration_min, trip_status, origin, destination, company_id, company_name, website, vehicle_model, transport_type, amenities` (array – split the string), `policy_name, policy_rules: [{min_hours_before, refund_percentage, cancellation_fee}]` (new id `policy_rules_of_trip`), `company_rating, schedule: [{stop_order, station_name, time}]`. 404 if the trip does not exist. |
| `GET /api/trips/:id/fares` | `trip_fares` | `items: [{fare_class, price, baggage_allowance, total_seats, available_seats}]` |
| `GET /api/trips/:id/seats` | `seat_map` | `items: [{seat_no, seat_class, seat_position, is_taken}]` |
| `GET /api/trips/:id/reviews` | new `trip_company_reviews` | latest 20 reviews of **the company** of this trip, excluding `moderation_action = 'hidden'`: `rating, comment, review_date, customer_first_name, trip_code` |
| `POST /api/reviews` | new `insert_review` | customer; `trip_id, rating (1–5), comment (≤ 1000 chars)`. Allowed only if the customer has a ticket on that trip with status `used`/`confirmed` and the trip departed in the past (new id `can_review`) → else 403 `NOT_ELIGIBLE`. Duplicate → 409 ALREADY_REVIEWED (unique (customer_id, trip_id)). |
| `GET /api/reviews/mine` | new `my_reviews` | customer's reviews incl. moderation status |
| `GET /api/alerts` | new `my_alerts` | customer; `alert_id, origin_city, destination_city, start_date, end_date, transport_type, max_price, is_active` |
| `POST /api/alerts` | new `insert_alert` | customer; validation: start ≤ end, end ≥ today, cities differ (CHECKs also catch it → INVALID_DATA) |
| `DELETE /api/alerts/:id` | new `deactivate_alert` | sets `is_active = false` (`AND customer_id = :user_id`) |

Notes
- Keep `search_trips` exactly as in the report except for the added `passengers` filter; mention that change
  in your report notes.
- Interval columns: rename in SQL to `duration_min` with `EXTRACT(EPOCH FROM ...)/60` **or** rely on the
  encoder (contract §4.4) – but the JSON keys must be the ones above.

## B3. Price-alert matching job
- [ ] New id `match_price_alerts` – one statement (data-modifying CTE):
  for every active alert, the cheapest trip in `v_trip_search` with `origin_city`, `destination_city`,
  `departure_time::date BETWEEN start_date AND end_date`, `transport_type` (if set) and `min_price <= max_price`;
  insert a `notification` ("Price alert: Ankara → Istanbul from 1.100 TRY on 21 Dec, trip SK-301") + an
  `alert_notification (notification_id, alert_id, matched_price)` and set the alert `is_active = false`
  (one notification per alert, so the user is not spammed).
- [ ] Register with `register_job(match_price_alerts_job, every_minutes=1)` in `alerts.py`.
- [ ] Also run it once right after `POST /api/alerts` (inside the same request) so the demo shows an immediate match.

## B4. Pages (`src/parts/b/`, wireframes `search.png`, `trip_detail.png`, `round_trip.png`, `two_leg.png`)

`navItems`: customer + guest → "Search" (`/search`), customer → "Price alerts" (`/alerts`), "My reviews" (`/reviews`).

- **`/search`** – tabs **One way · Round trip · Two-leg journey**. Shared fields: From (city dropdown from
  `/api/cities`), To, date(s), passengers (1–9). One-way tab has the filters: transport type, max price,
  max duration (hours), company, sort. Keep the form state in the URL query string so Back works and results can be linked.
  - One-way results: table/cards with code, company, transport icon/text, departure → arrival, duration,
    "from X TRY", seats left; buttons **Details** (`/trips/:id`) and **Book** (→ `/book?type=one_way&trips=ID&class=<cheapest class>&passengers=N`).
  - Round-trip results: one row per pair, both legs + total; **Book** → `/book?type=round_trip&trips=OUT,RET&class=economy,economy&passengers=N`.
  - Two-leg results: leg 1, connection (city, wait time, "station change" badge when the stations differ), leg 2,
    total price & duration; **Book** → `/book?type=two_leg&trips=L1,L2&class=...&passengers=N`.
  - Empty result: "No trips found" + suggestion to try the two-leg tab or create a price alert (link to `/alerts` pre-filled).
- **`/trips/:id`** – header (company, rating ★, vehicle, amenities chips), schedule timeline with intermediate
  stops, cancellation policy rules table ("≥ 24 h before: 100 % refund, fee 0 TRY"), fares table with free
  seats and a **Book this class** button per class (when `available_seats = 0` the button reads **Join waiting list** and goes to the same `/book` URL – Part C's page offers the waiting list), seat map (grid by row, taken seats grey, business seats
  highlighted – read-only here), company reviews list.
  Export the seat map as a reusable component **`src/parts/b/SeatMap.jsx`** with props
  `{seats, selectable=false, selected=[], allowedClass=null, onToggle}` – Part C will import it for selection.
- **`/alerts`** – list of alerts (active/inactive), "New alert" form, Deactivate button.
- **`/reviews/new?trip_id=`** – trip summary + 1–5 stars + comment; on 403 NOT_ELIGIBLE show the message.
- **`/reviews`** – my reviews with status (Pending moderation / Approved / Hidden).

## B5. Tests (`tests/test_b_search.py`, `tests/test_b_reviews_alerts.py`)
- search Ankara→Istanbul at +10 returns trips 1 (bus) and 3 (flight); `transport_type=bus` returns only bus;
  `max_price=1000` excludes the flight; `sort=duration` puts the flight first.
- past trip 5 and cancelled trips never appear; trips of a pending company never appear (insert one in the test).
- round trip +10/+14 returns pair (1, 2); `passengers` larger than free seats → empty.
- two-leg Ankara→Izmir +10 returns (3, 4); a connection with station change shorter than 120 min is not returned (your seed).
- `/trips/999999` → 404; `/trips/3/seats` marks a seat taken after you insert a confirmed ticket for it.
- review: Jane on past trip 5 → 201; again → 409 ALREADY_REVIEWED; Jane on future trip 1 → 403 NOT_ELIGIBLE;
  hidden review not listed in `/trips/:id/reviews`.
- alert with max_price 2000 for Ankara→Istanbul → after creation a notification exists and the alert is inactive;
  alert with max_price 10 → no notification.
- start_date > end_date → 400.

## B6. Final report & manual sections (`docs/final/sections/b.md`)
- Implementation: how the search query is built with optional filters (`CAST(:x AS ...) IS NULL OR ...` instead of
  string concatenation), round-trip and two-leg self-joins of `v_trip_search`, interval handling, the alert job.
- Advanced components in action: `v_trip_search` and `v_fare_availability` (show a search result and the view
  rows behind it), seats freed after a cancellation appearing again in the seat map.
- User manual: searching (all three tabs, filters, sorting), reading the trip page, price alerts, writing reviews – with screenshots.
- Final table list: none of your tables changed unless you add one (then list it).
