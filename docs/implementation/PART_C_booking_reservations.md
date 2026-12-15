# Part C – Booking & Payment, Waiting List, My Reservations, Cancellation & Refund

**Read first:** `00_CONTRACT.md`. Design report: §3.2 (b.i)–(c.ii), §4.2 triggers `trg_check_ticket`,
`trg_after_cancellation`, §4.3 constraints (`ux_active_seat_per_trip`, `trg_check_refund`).
**You own:** `backend/app/sql/c_booking.sql`, `backend/app/routes/{bookings,waitlist}.py`, `frontend/src/parts/c/`,
`tests/test_c_*.py`, `db/seed_c.sql`.
**Independent of others:**
- trip/fare/seat data: call B's endpoints (`/api/trips/:id`, `/fares`, `/seats`); until they are merged use
  `src/parts/c/fixtures.js` with the shapes from Part B §2. Seat selection uses B's `SeatMap.jsx`
  (props in Part B §4); until merged, use your own minimal grid with the same props.
- loyalty: call the three functions of `app/services/loyalty.py` (contract §4.7); the stubs work until E merges.
- the database rules (capacity, seat, refund) are already enforced by triggers – your job is to call them correctly
  and show their errors nicely.

This is the core of the topic-specific functionality, so it is graded most carefully. Be exact.

---

## C1. SQL (`app/sql/c_booking.sql`)

From the design report (keep ids): `check_discount`, `join_waitlist`, `waitlist_position`, `my_reservations`,
`reservation_tickets`, `refund_preview`, `cancel_booking`, `waitlist_offers`, `accept_offer`, `expire_offers`.
`create_booking` is split into single statements:

| id | statement |
|---|---|
| `segment_info` | for a trip id: `trip_id, trip_code, vehicle_id, origin_city, destination_city, origin_station_id, destination_station_id, departure_time, arrival_time, bookable` (`bookable` = row exists in `v_trip_search`), plus the route's `company_id` |
| `fare_price` | `SELECT price FROM fare WHERE trip_id=:trip_id AND fare_class=:fare_class` |
| `free_seats` | seats of the trip's vehicle with `seat_class = :fare_class` that are not held by an active ticket, ordered by `seat_no` (used for automatic assignment) |
| `insert_booking` | `INSERT INTO booking (customer_id, pnr_code, trip_type, discount_id, discount_amount) ... RETURNING booking_id` |
| `insert_ticket` | one ticket row (all columns of the design's ticket insert; `price_paid` computed in Python, status `reserved`) |
| `insert_charge` | `INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref) VALUES (:booking_id, :amount, 'charge', :method, :transaction_ref)` |
| `confirm_booking`, `confirm_tickets` | the two UPDATEs of the design |
| `booking_confirmed_notification` | the `WITH n AS (INSERT INTO notification ...) INSERT INTO booking_notification ...` statement of the design |
| `booking_detail` | one booking of `v_booking_overview` + `discount_amount`, code of the discount, **`AND customer_id = :user_id`** |
| `booking_payments` | payments of the booking (charges and refunds, method, amount, time, ref) |
| `booking_cancellations` | cancellations of the booking: ticket_no, time, reason, refund_amount, caused by trip cancellation (bool) |
| `my_waitlist` | customer's entries with trip code, route cities, departure, fare_class, requested_seats, entry_status, joined_at, position (same logic as `waitlist_position`, only for `waiting`), `response_deadline` (for `offered`) |
| `waitlist_entry_for_booking` | the entry `WHERE entry_id=:id AND customer_id=:user_id AND entry_status='offered'` + its trip_id, fare_class, requested_seats, deadline |
| `leave_waitlist` | `UPDATE waitlist_entry SET entry_status='left' WHERE entry_id=:id AND customer_id=:user_id AND entry_status IN ('waiting','offered')` |
| `offer_next_after_expiry` | *(should-have)* after `expire_offers`, for each fare with `available_seats > 0` and a `waiting` entry, offer to the earliest `joined_at` entry (same inserts as `trg_after_cancellation`: status `offered`, notification + `waitlist_notification` with deadline +2 h) |

---

## C2. Booking endpoint – exact contract

`POST /api/bookings` – `@role("customer")`

```json
{
  "trip_type": "round_trip",
  "segments": [
    {"segment_no": 1, "trip_id": 1, "fare_class": "economy"},
    {"segment_no": 2, "trip_id": 2, "fare_class": "economy"}
  ],
  "passengers": [
    {"first_name": "Jane", "last_name": "Doe", "birth_date": "1998-03-14", "passenger_type": "adult",
     "seats": {"1": "2A", "2": "2A"}},
    {"first_name": "Ali",  "last_name": "Doe", "birth_date": "2015-06-01", "passenger_type": "child",
     "seats": {"1": null, "2": null}}
  ],
  "discount_code": "STUDENT10",
  "payment": {"method": "credit_card", "card_holder": "Jane Doe", "card_number": "4111111111111111",
              "expiry": "12/28", "cvc": "123",
              "redeem": {"membership_no": 1, "points": 500}},
  "waitlist_entry_id": null
}
```

Response 201:
```json
{"booking_id": 7, "pnr_code": "X7K2QA", "subtotal": 2600.0, "discount_amount": 260.0, "total_price": 2340.0,
 "points_value": 50.0, "charged_amount": 2290.0, "points_earned": 1170,
 "tickets": [{"ticket_no": 1, "segment_no": 1, "trip_id": 1, "seat_no": "2A", "passenger": "Jane Doe", "price_paid": 585.0}]}
```

### Validation (400 VALIDATION unless stated)
1. `trip_type` ∈ one_way / round_trip / two_leg; one_way → exactly 1 segment, the others → exactly 2 with segment_no 1 and 2.
2. 1–9 passengers; names 1–60 chars; birth date in the past; `passenger_type` ∈ adult/child/student/senior.
3. Every trip: `segment_info.bookable` must be true → else 409 `TRIP_NOT_BOOKABLE`.
4. round_trip: seg 2 origin city = seg 1 destination city **and** seg 2 destination = seg 1 origin **and** seg 2 departs after seg 1 arrives.
   two_leg: seg 2 origin city = seg 1 destination city, seg 2 destination ≠ seg 1 origin, and
   seg 2 departure ≥ seg 1 arrival + 45 min (same station) / + 120 min (station change).
5. Each `fare_class` exists for its trip (`fare_price` not null) → else 400.
6. Seats: if given, must be unique within the request per segment (the DB checks everything else).
7. Card: holder non-empty, number 16 digits passing the Luhn check, expiry `MM/YY` not in the past, cvc 3 digits.
   **The card data is never stored or logged** (only `transaction_ref`). Payments are simulated.
8. `waitlist_entry_id` (optional): `waitlist_entry_for_booking` must return a row whose trip/fare is one of the
   segments and whose deadline is in the future → else 409 `OFFER_NOT_VALID`.

### Prices
- `price_i` = fare price of the ticket's segment and class (same for all passenger types).
- `subtotal` = Σ price_i.
- Discount: `check_discount(code, subtotal, trip_id = segment 1's trip)`; no row → 400 `INVALID_DISCOUNT`.
- Distribute the discount D proportionally: `price_paid_i = round(price_i − D·price_i/subtotal, 2)`; add the
  rounding difference to the last ticket so that Σ price_paid = subtotal − D (this is what the design's
  `SUM(...) OVER ()` does; doing it in Python keeps it per-row).
- `total_price = subtotal − D`. Points value `V` from `loyalty.redeem` (must be ≤ total, else 400).
  `charged_amount = total − V`; if it is 0 no card payment row is inserted (`payment.amount > 0`).

### Transaction – exact order (all inside one `with tx():`)
1. `insert_booking` with a new PNR (6 chars from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`); on unique violation of
   `booking_pnr_code_key` retry with a new PNR (max 5) – do the retry around the whole `tx()`.
2. For each segment s and passenger p (ticket_no = (s−1)·n + p, max 18): seat = requested seat, or the first row of
   `free_seats` not yet used in this request (**always assign a seat** so capacity and seat map stay consistent);
   `insert_ticket` (status `reserved`). `trg_check_ticket` / `ux_active_seat_per_trip` may raise FARE_FULL /
   SEAT_TAKEN / RULE_VIOLATION → the whole transaction rolls back and the error goes to the client unchanged.
3. If `redeem`: `V = loyalty.redeem(membership_no, user_id, booking_id, points)`.
4. If `charged_amount > 0`: `insert_charge` with `transaction_ref = "TX-" + pnr`.
5. `confirm_booking`, `confirm_tickets`.
6. `booking_confirmed_notification`.
7. `points_earned = loyalty.earn_for_booking(booking_id)`.
8. If `waitlist_entry_id`: `accept_offer`.

### Other endpoints
| Method & path | Role | SQL | Notes |
|---|---|---|---|
| `POST /api/bookings/quote` | customer | `segment_info`, `fare_price`, `check_discount` | same body without payment → `{subtotal, discount_amount, total_price, per_ticket:[...]}`; used by the summary box while typing; nothing is written |
| `GET /api/bookings?period=active\|past` | customer | `my_reservations` | |
| `GET /api/bookings/:id` | customer | `booking_detail`, `reservation_tickets`, `booking_payments`, `booking_cancellations` | 404 if not the customer's |
| `GET /api/bookings/:id/refund-preview` | customer | `refund_preview` | `{items:[{ticket_no, price_paid, hours_left, refund_percentage, cancellation_fee, refund_amount}], refund_total}`; empty → nothing cancellable |
| `POST /api/bookings/:id/cancel` | customer | `cancel_booking` | body `{reason}`; first check ownership (`booking_detail`) and that `refund_preview` is not empty (else 409 `NOTHING_TO_CANCEL`); after the statement, return `{refund_total, cancelled_tickets}` read from `booking_cancellations` |
| `POST /api/waitlist` | customer | `join_waitlist` | `{trip_id, fare_class, requested_seats (1–9)}` → 201 `{entry_id, queue_position}`; duplicate → 409 ALREADY_WAITLISTED; reject if the fare still has ≥ requested free seats (400 "seats are available, book directly") |
| `GET /api/waitlist` | customer | `my_waitlist` | |
| `GET /api/waitlist/offers` | customer | `waitlist_offers` | |
| `POST /api/waitlist/:id/leave` | customer | `leave_waitlist` | 404 if nothing updated |

Job: `register_job(expire_offers_job, every_minutes=1)` running `expire_offers` (+ `offer_next_after_expiry`).

Whole-booking cancellation is what the design specifies; per-ticket cancellation is **not** required.
Points earned for a later-cancelled booking are not taken back – write this in the limitations.

---

## C3. Pages (`src/parts/c/`, wireframes `booking.png`, `waitlist.png`, `reservations.png`, `cancel.png`)

`navItems` (customer): "My reservations" (`/bookings`), "Waiting list" (`/waitlist`).

- **`/book`** (reads `type, trips, class, passengers, waitlist_entry` from the URL) – a 4-step page:
  1. **Trip summary**: for each segment `GET /api/trips/:id` (code, route, times) and the chosen class's price
     from `/fares`. If a fare has fewer free seats than passengers → banner "Not enough seats" + **Join waiting list** button (→ `POST /api/waitlist`).
  2. **Passengers**: one card per passenger (first/last name, birth date, type). Pre-fill passenger 1 from the
     logged-in customer (`GET /api/account`).
  3. **Seats**: per segment a `SeatMap` (`selectable`, `allowedClass` = chosen class); passenger tabs; "Assign
     automatically" leaves `null`.
  4. **Payment**: discount code field (Apply → `/bookings/quote`), `<RedeemPoints tripIds total onChange/>`,
     card form, summary box (subtotal, discount, points, **to pay**), **Confirm and pay**.
  - Errors: SEAT_TAKEN → go back to step 3 with that seat marked taken (refetch seats); FARE_FULL → offer the
    waiting list; INVALID_DISCOUNT / INSUFFICIENT_POINTS → message at the field.
  - Success → `/bookings/:id?new=1` with a green "Booking X7K2QA confirmed" banner.
- **`/bookings`** – tabs Active / Past (`period`); table: PNR, type (One way / Round trip / Two-leg), first
  departure, tickets, total, status; row → detail.
- **`/bookings/:id`** – tickets grouped by segment (Outbound / Return or Leg 1 / Leg 2) with trip link
  (`/trips/:trip_id`), seat, passenger, price, status; payments list; cancellations list; buttons:
  **Cancel reservation** (active only) and **Rate this trip** per past trip (→ `/reviews/new?trip_id=`).
- **Cancel dialog** – table from `refund-preview` (ticket, paid, hours left, refund %, fee, refund), total refund,
  reason field, confirm → shows "Refund of X TRY issued".
- **`/waitlist`** – Offers section on top (each with countdown to deadline and **Book now** → `/book?...&waitlist_entry=ID`
  with `passengers = requested_seats`), then my entries with position ("You are #2 in the queue") and **Leave**.

## C4. Tests (`tests/test_c_booking.py`, `tests/test_c_cancel_waitlist.py`) – use `reset_db` where state matters
- one-way booking for 2 passengers on trip 1 → 201, 2 tickets confirmed, payment = total, notification created,
  seats now `is_taken` in `seat_map`.
- round trip 1+2 with STUDENT10: Σ price_paid = total_price = subtotal × 0.9; every price_paid has 2 decimals.
- two-leg 3+4 → 201; two-leg with 4 then 3 (wrong order) → 400; round trip with two trips in the same direction → 400.
- same seat twice in one request → 400; seat already taken → 409 SEAT_TAKEN and **no** booking row left (rollback).
- fill bus trip 1 (4 seats) then book again → 409 FARE_FULL with hint `join_waitlist`; then join waitlist → 201, position 1;
  second customer joins → position 2; same customer again → 409 ALREADY_WAITLISTED.
- cancel the full trip's booking → refund payment rows exist, cancellation rows exist, tickets cancelled,
  booking cancelled, first waiting customer now has an offer in `/waitlist/offers`; booking with
  `waitlist_entry_id` → 201 and entry status `booked`.
- refund amount uses the right rule: set a trip's departure to now + 10 h in the test → 50 % − 10 TRY for policy 1.
- cancel someone else's booking → 404; cancel twice → 409 NOTHING_TO_CANCEL; cancel past booking → 409.
- 10 passengers → 400; invalid card number → 400 and nothing written.
- expired offer (set deadline in the past, run `expire_offers`) → entry `expired`.

## C5. Final report & manual sections (`docs/final/sections/c.md`)
- Implementation: the booking transaction step by step (the ordered list above), how the database triggers
  report errors and how they reach the UI, discount distribution, automatic seat assignment, simulated payment.
- Advanced components in action (with before/after screenshots or query output):
  `trg_check_ticket` (fare full → waiting list), `ux_active_seat_per_trip` (seat taken), `trg_after_cancellation`
  (seat released + waitlist offer + notification), `trg_check_refund`, view `v_booking_overview`.
- User manual: booking one-way / round-trip / two-leg, choosing seats, discount, paying, viewing and cancelling
  reservations, the waiting list and offers – with screenshots of every step and every error message.
- Limitations: payments simulated, whole-booking cancellation only, earned points not reversed on cancellation.
