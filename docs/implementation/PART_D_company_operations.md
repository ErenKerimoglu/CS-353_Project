# Part D – Transportation Company Operations

**Read first:** `00_CONTRACT.md`. Design report: §2 tables `station, route, route_stop, vehicle, bus/train/aircraft,
seat, vehicle_amenity, cancellation_policy, policy_rule, trip, fare, discount, trip_cancellation`; §4.2 trigger
`trg_after_trip_cancellation`; §4.3 constraint `ex_vehicle_no_overlap`.
**You own:** `backend/app/sql/d_company.sql`, `backend/app/routes/company.py`, `frontend/src/parts/d/`,
`tests/test_d_*.py`, `db/seed_d.sql`.
**Independent of others:** you write the data that B searches and C books, but B and C work on `seed.sql`
data, so nobody waits for you. Most statements are new (the report mostly shows customer queries), so write
them carefully and keep them in your SQL file with clear ids.

**Every endpoint is `@role("company")` and every statement filters by the logged-in company**
(`company_id = :company_id`, taken from the session). A company must never see or change another company's data
→ return 404 (not 403) for foreign ids.

---

## D1. Sample data (`db/seed_d.sql`)
- [x] A third approved company **Rail Express** (`ops@railexpress.com`, password hash = the demo hash from A0, approved by the admin).
- [x] Stations: `Ankara YHT Gari` (train_station, Ankara), `Eskisehir Gari` (train_station), `Istanbul Sogutlucesme` (train_station).
- [x] A train (`train_code` YHT-01, 8 wagons) with 40 seats: business rows 1–2 `ABC`, economy rows 3–12 `ABCD`.
- [x] Route Ankara YHT → Istanbul Sogutlucesme with stop Eskisehir Gari (90 min); 3 trips on days +10, +11, +12 with economy & business fares.
- [x] A cancellation policy with 2 rules for Rail Express.
- [x] A **pending** company `Ege Express` (`info@egeexpress.com`) so the admin approval can be demonstrated.

## D2. SQL & endpoints

### Stations (shared by all companies)
| Method & path | SQL id | Notes |
|---|---|---|
| `GET /api/stations?city=` | `list_stations` | public (also used by B's filters if wanted) |
| `POST /api/company/stations` | `insert_station` | `station_name, station_code (unique, ≤10), station_type, city, country` → 409 DUPLICATE on code |

### Routes & stops
| Method & path | SQL ids | Notes |
|---|---|---|
| `GET /api/company/routes` | `company_routes` | route + origin/destination names + number of stops + number of trips |
| `GET /api/company/routes/:id` | `company_route`, `route_stops` | stops ordered by `stop_order` |
| `POST /api/company/routes` | `insert_route`, `insert_route_stop` (in one `tx()`) | body `{route_name, origin_station_id, destination_station_id, distance_km, stops:[{station_id, minutes_from_origin}]}`; `stop_order` = position in the list (1, 2, …); validation: origin ≠ destination, stops distinct and not origin/destination, `minutes_from_origin` strictly increasing |
| `PUT /api/company/routes/:id/stops` | `route_has_trips`, `delete_route_stops`, `insert_route_stop` | replaces all stops; only if the route has **no trips** → else 409 `ROUTE_IN_USE` (schedules of existing trips would change) |

### Vehicles & seats
| Method & path | SQL ids | Notes |
|---|---|---|
| `GET /api/company/vehicles` | `company_vehicles` | `vehicle_id, type (bus/train/aircraft from the subclass tables), model, manufacture_year, identifier (plate / train_code / tail_number), seats per class, amenities[]` |
| `GET /api/company/vehicles/:id/seats` | `vehicle_seats` | for the preview grid |
| `POST /api/company/vehicles` | `insert_vehicle`, `insert_bus` \| `insert_train` \| `insert_aircraft`, `insert_seat`, `insert_amenity` (one `tx()`) | body `{type, model, manufacture_year, plate_number, bus_class \| train_code, wagon_count \| tail_number, aircraft_type, amenities:[...], seat_blocks:[{seat_class, from_row, to_row, letters:"ABCD"}]}` |
| `PUT /api/company/vehicles/:id/amenities` | `delete_amenities`, `insert_amenity` | |

Seat generation (Python): for every row r in `from_row..to_row` and every letter L: `seat_no = f"{r}{L}"`;
position: first or last letter → `window`; for 6 letters the 2nd and 5th → `middle`; all others → `aisle`.
Rows of different blocks must not overlap (400). At least one seat in total. The disjoint/total specialization is
respected because exactly one subclass row is inserted in the same transaction.

### Cancellation policies
| Method & path | SQL ids | Notes |
|---|---|---|
| `GET /api/company/policies` | `company_policies`, `policy_rules` | policies with their rules (ordered by `min_hours_before DESC`) |
| `POST /api/company/policies` | `insert_policy`, `insert_policy_rule` | `{policy_name, description, rules:[{min_hours_before, refund_percentage, cancellation_fee}]}`; `rule_no` = 1..n; at least one rule; different `min_hours_before` (UNIQUE) |
Policies are **immutable** once created (refund history refers to `(policy_id, rule_no)`); a company creates a new one instead.

### Trips & fares
| Method & path | SQL ids | Notes |
|---|---|---|
| `GET /api/company/trips?status=upcoming\|past\|cancelled` | `company_trips` | code, route name, departure, arrival, vehicle, status, sold / total seats (from `v_fare_availability`), revenue (Σ active `price_paid`) |
| `GET /api/company/trips/:id` | `company_trip`, `company_trip_fares` | + fares with sold/available |
| `POST /api/company/trips` | `owns_route`, `owns_vehicle`, `owns_policy`, `vehicle_seat_classes`, `insert_trip`, `insert_fare` (one `tx()`) | `{trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time, fares:[{fare_class, price, baggage_allowance}]}`; departure in the future; arrival > departure; ≥ 1 fare; each fare class must have seats in the vehicle (400 "vehicle has no business seats"); same vehicle overlapping another trip → **409 VEHICLE_BUSY** from `ex_vehicle_no_overlap`; same code + departure → 409 DUPLICATE |
| `PATCH /api/company/trips/:id/fares/:class` | `update_fare_price` | `{price}`; only for scheduled/delayed future trips; already sold tickets keep their `price_paid` |
| `POST /api/company/trips/:id/delay` | `delay_trip`, `notify_trip_delayed` | `{new_departure_time, new_arrival_time}` (later than the old ones) → `trip_status='delayed'`; one `booking_notification` (`event_type='trip_delayed'`) for every booking with an active ticket on the trip (single CTE statement, like the design's confirmation notification). Overlap → VEHICLE_BUSY |
| `POST /api/company/trips/:id/complete` | `complete_trip`, `use_tickets` | only after `arrival_time`; status `completed`, active tickets → `used` (this is what lets customers review) |
| `POST /api/company/trips/:id/cancel` | `company_cancels_trip` (design id), `trip_cancellation_summary` | `{reason}` required; the trigger `trg_after_trip_cancellation` cancels every ticket with a full refund, notifies customers and closes the waiting list. 0 rows inserted → 404 (not your trip) ; already cancelled → 409 DUPLICATE. Response `{tickets_cancelled, refund_total, customers_notified}` |
| `GET /api/company/trips/:id/passengers` | `trip_manifest` | active tickets: PNR, passenger name, type, seat, class, segment, customer email |

### Discounts
| Method & path | SQL ids | Notes |
|---|---|---|
| `GET /api/company/discounts` | `company_discounts` | + `times_used` (non-cancelled bookings) and `status` (upcoming / active / expired) |
| `POST /api/company/discounts` | `insert_discount` | code upper-cased, `[A-Z0-9]{3,30}`; percent ≤ 100 (CHECK); valid_from ≤ valid_until |
| `DELETE /api/company/discounts/:id` | `discount_used`, `delete_discount`, `end_discount` | unused → delete; used → `valid_until = GREATEST(valid_from, CURRENT_DATE)` (ends today, history stays) |

### Dashboard
`GET /api/company/dashboard` – `company_dashboard`: upcoming trips, tickets sold (last 30 days), revenue (charges −
refunds, last 30 days), average occupancy of upcoming trips, average rating (non-hidden reviews), next 5 trips with
occupancy.

## D3. Pages (`src/parts/d/`)

`navItems` (company): "Dashboard" `/company`, "Trips" `/company/trips`, "Routes" `/company/routes`,
"Vehicles" `/company/vehicles`, "Policies" `/company/policies`, "Discounts" `/company/discounts`.
(Part E adds "Loyalty" `/company/loyalty`.)

- **`/company`** – stat cards + next trips table with an occupancy bar.
- **`/company/routes`** – list; "New route" form: name, origin, destination (station dropdowns with a
  "+ new station" inline form), distance, dynamic stop list (station + minutes) with up/down buttons.
- **`/company/vehicles`** – list; "New vehicle" form: type selector that shows the right subtype fields,
  amenities as tags, seat blocks editor with a **live seat-grid preview** before saving.
- **`/company/policies`** – list with rules; "New policy" with a rules editor
  ("≥ __ hours before → __ % refund, fee __ TRY").
- **`/company/trips`** – tabs Upcoming / Past / Cancelled; "New trip" button.
- **`/company/trips/new`** – route, vehicle, policy dropdowns; departure/arrival date-times; one fare row per seat
  class available in the chosen vehicle; on VEHICLE_BUSY show "This vehicle already runs a trip at that time".
- **`/company/trips/:id`** – details; fares with sold/available and inline price edit; **Delay** dialog;
  **Mark completed** (enabled after arrival); **Cancel trip** dialog (reason, warning "All N passengers will be
  refunded in full") → shows the summary; passenger manifest table.
- **`/company/discounts`** – list with usage; create form; Delete/End.

## D4. Tests (`tests/test_d_company.py`)
- company A cannot read/modify company B's route, vehicle, trip, discount (404 each).
- create route with 1 stop → schedule of a new trip on it (B's `trip_schedule` query) lists the stop; editing stops after a trip exists → 409.
- create bus with blocks rows 1–10 `ABCD` → 40 seats, A/D window, B/C aisle; overlapping blocks → 400.
- create trip; second trip with the same vehicle overlapping → 409 VEHICLE_BUSY; non-overlapping → 201.
- fare for a class without seats → 400; arrival before departure → 400.
- new trip appears in `GET /api/search` for its date (end-to-end check across parts, read-only).
- book a ticket with SQL in the test, then cancel the trip → ticket cancelled, refund = price_paid, customer
  has a `trip_cancelled` notification, waiting entries `expired`; cancelling again → 409.
- delay → status delayed + notification per booking.
- discount used once → DELETE ends it instead of deleting.

## D5. Final report & manual sections (`docs/final/sections/d.md`)
- Implementation: ownership checks in SQL, seat generation, how the ISA (bus/train/aircraft) is inserted in one transaction.
- Advanced components in action: `ex_vehicle_no_overlap` (screenshot of the error), `trg_after_trip_cancellation`
  (before/after: tickets, refunds, notifications), CHECK constraints on discounts and policy rules.
- User manual: the complete company guide – every page above, step by step with screenshots.
