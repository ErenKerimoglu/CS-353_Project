# Part C – Progress & module plan

Branch: `part-c`. Spec: `PART_C_booking_reservations.md`. Shared rules: `00_CONTRACT.md`, `INTERFACES.md`.

## Module layout

| Layer | File | Responsibility |
|---|---|---|
| SQL | `backend/app/sql/c_booking.sql` | every statement of Part C (design ids kept) |
| Pure rules | `backend/app/services/c_booking_rules.py` | input validation, price/discount distribution, card (Luhn) check, PNR generation, seat-order helpers – no DB, no Flask |
| Booking service | `backend/app/services/c_booking.py` | quote + booking transaction (uses `q/tx` and `services/loyalty.py`) |
| Reservations service | `backend/app/services/c_reservations.py` | my reservations, detail, refund preview, cancellation |
| Waiting-list service | `backend/app/services/c_waitlist.py` | join, my entries, offers, leave, expire-and-reoffer job body |
| HTTP | `backend/app/routes/bookings.py` | booking, quote, my reservations, detail, refund preview, cancel |
| HTTP + job | `backend/app/routes/waitlist.py` | waiting list endpoints, `expire_offers` job |
| Tests | `backend/tests/test_c_rules.py`, `test_c_booking.py`, `test_c_reservations.py`, `test_c_waitlist.py` (helpers: `c_helpers.py`) | |
| Front end base | `frontend/src/parts/c/` | `api.js` (all calls; Part B trip data with fixture fallback on 404), `fixtures.js` (seed trips 1–4 in Part B's shapes), `bookUrl.js` (/book URL parse/build), `labels.js`, `useLoad.js`, `ui.jsx` (StatusBadge, Tabs), `c.css` (classes prefixed `c-`) |
| Front end pages | `frontend/src/parts/c/` | pages and booking-step components, registered in `routes.jsx` |

Cross-part points (contract §4.7, §5.1) are used only through their fixed interfaces:
`services/loyalty.py` (E), `SeatMap.jsx` (B), `RedeemPoints.jsx` (E), `GET /api/trips/:id[/fares|/seats]` (B).

## Steps

| # | Step | Status |
|---|---|---|
| 1 | SQL file `c_booking.sql` + check every statement against the seed DB | done |
| 2 | Pure rules module + unit tests | done |
| 3 | Booking service: `POST /api/bookings/quote`, `POST /api/bookings` + tests | done |
| 4 | Reservations: list, detail, refund preview, cancel + tests | done |
| 5 | Waiting list: join, list, offers, leave, expire job + tests | done |
| 6 | Front end base: `api.js`, fixtures, trip-data loader with fallback, helpers, styles | done |
| 7 | Pages: `/bookings`, `/bookings/:id`, cancel dialog (+ routes/nav) | done |
| 8 | Page: `/waitlist` (+ reusable `JoinWaitlistPanel`, `Countdown`) | done |
| 9 | Page: `/book` (4 steps, error handling; logic in `bookingState.js`) | done |
| 10 | Report & manual section `docs/final/sections/c.md` (+ screenshots in `docs/final/screenshots/c/`) | done |

## Design decisions (also for the report)

- **Fare lock:** the booking transaction locks the fare rows it books (`SELECT … FOR UPDATE`, ordered by
  trip/class to avoid deadlocks) before choosing seats. Parallel bookings of the same fare are serialised, so
  automatic seat assignment never collides and the capacity check of `trg_check_ticket` sees committed data.
  No change to `advanced.sql` is needed.
- **Booking lock on cancel:** a double refund is already impossible in the database (`UNIQUE (booking_id,
  ticket_no)` on `cancellation`). The cancellation additionally locks the booking row first, so a parallel second
  request waits, sees nothing left to cancel and gets the clear `409 NOTHING_TO_CANCEL` instead of a duplicate-key
  error.
- **Both locks are verified by tests:** with the lock removed, `test_parallel_bookings_never_oversell` and
  `test_parallel_cancellations_refund_once` fail; with it they pass.
- **Expiry job:** `expire_and_reoffer` (every minute) runs the design's `expire_offers` and then
  `offer_next_after_expiry`, which offers the freed seats (free seats minus open offers) to the next waiting
  customers – the same effect as the waiting-list part of `trg_after_cancellation`.
- **Front end without Part B:** `api.js` asks Part B's endpoints first and falls back to `fixtures.js` only when
  the answer is 404 and the trip is one of the seed trips 1–4, so nothing has to be switched when B merges.
  No new npm dependency; Part C's CSS is its own file (`c.css`) instead of edits to the shared `styles.css`.
- **Design-id changes:** `reservation_tickets` returns additional columns (`trip_id`, `arrival_time`,
  `passenger_type`) for the detail page; `my_reservations` additionally returns `last_arrival`;
  `my_waitlist` additionally returns `offer_seconds_left`. New ids: `lock_fare_for_booking`,
  `lock_customer_booking`, `fare_seat_status`. Statements are
  otherwise unchanged.
- **Offer countdown independent of time zones:** `my_waitlist` returns `offer_seconds_left`, computed by the
  database; the browser counts down from it instead of parsing `response_deadline`, which carries no time zone.
- **`/book` keeps its logic outside React:** validation, seat toggling and the request body live in
  `bookingState.js` (plain functions); every step is its own component (`BookTripStep`, `BookPassengersStep`,
  `BookSeatsStep`, `BookPaymentStep`) and `BookPage` only holds the state and maps server errors to steps:
  `SEAT_TAKEN` → seats step with fresh seat data, `FARE_FULL` → trip step with the waiting-list panel,
  `INVALID_DISCOUNT` → code field, `INSUFFICIENT_POINTS` → under `<RedeemPoints/>`.
- **`FARE_FULL` message equals the trigger's** ("Fare class economy of trip 1 is fully booked"), whether the
  service or `trg_check_ticket` detects it.
- **Cancellation is whole-booking only** (spec): the wireframe's "Cancel selected tickets only" button is not
  implemented; listed under limitations in the report.

## Notes for other parts (found while testing Part C)

| For | Issue | Suggested fix |
|---|---|---|
| A | `db/init.sh` is committed without the executable bit; on macOS Docker the container stops with `bad interpreter: Permission denied` and loads nothing. | `git update-index --chmod=+x db/init.sh` |
| A | The database runs in UTC, while trip times are stored as local time (`TIMESTAMP` without zone). Every comparison with `CURRENT_TIMESTAMP` (refund rule hours, "departed", booking/payment times) is 3 hours off in Turkey. | add `TZ: Europe/Istanbul` (and `PGTZ: Europe/Istanbul`) to the `db` service in `docker-compose.yml` |
| A (README) | On macOS the AirPlay Receiver also listens on port 5000; `curl localhost:5000` reaches AirPlay (403). The Vite proxy uses `127.0.0.1` and is fine. | mention in troubleshooting, or use `127.0.0.1:5000` in examples |
