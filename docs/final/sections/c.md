# Part C: Booking, Reservations and Waiting List

Author: Ahmet Fatih Öztürk. Branch `part-c`.

## C.1 Scope

Part C covers everything a customer does from choosing a trip to managing the booking:

* booking a one-way, round-trip or two-leg journey for 1 to 9 passengers, with seat choice, discount code,
  loyalty points (through Part E's interface) and a simulated card payment;
* "My reservations": active and past bookings, booking detail, refund preview and cancellation;
* the waiting list: joining a fully booked fare, the queue position, seat offers with a two-hour deadline,
  booking an offered seat and leaving the list.

| Layer | Files |
|---|---|
| SQL (named queries) | `backend/app/sql/c_booking.sql` |
| Pure rules (no database, no Flask) | `backend/app/services/c_booking_rules.py` |
| Services | `c_booking.py` (quote, booking transaction), `c_reservations.py`, `c_waitlist.py` |
| HTTP | `backend/app/routes/bookings.py`, `backend/app/routes/waitlist.py` |
| Tests | `backend/tests/test_c_rules.py`, `test_c_booking.py`, `test_c_reservations.py`, `test_c_waitlist.py` |
| Front end | `frontend/src/parts/c/` (pages `/book`, `/bookings`, `/bookings/:id`, `/waitlist`) |

### Endpoints (all require the `customer` role; the customer id always comes from the session)

| Method and path | Purpose |
|---|---|
| `POST /api/bookings/quote` | price of a planned booking (subtotal, discount, total) without writing anything |
| `POST /api/bookings` | create and pay a booking, `201` with PNR, tickets and seats |
| `GET /api/bookings?period=active\|past` | my reservations, from view `v_booking_overview` |
| `GET /api/bookings/:id` | detail: tickets per segment, payments, cancellations |
| `GET /api/bookings/:id/refund-preview` | refund per ticket according to the company's cancellation policy |
| `POST /api/bookings/:id/cancel` | cancel all remaining tickets of the booking, refund to the card used |
| `POST /api/waitlist` | join the waiting list of a full fare, `201` with the queue position |
| `GET /api/waitlist`, `GET /api/waitlist/offers` | my entries (with queue position and seconds left of an offer), open offers |
| `POST /api/waitlist/:id/leave` | leave the waiting list, `204` |

A background job (`expire_and_reoffer`, every minute) expires unanswered offers and offers the seat to the
next customer in the queue.

## C.2 Implementation

### The booking transaction

`POST /api/bookings` runs in one database transaction (`tx()`), in this order:

1. **Validate the request** (pure rules): trip type and segment count, 1 to 9 passengers, names, birth dates,
   card number (Luhn check, expiry, CVC), requested seats. Itinerary rules: the return trip departs after
   the outbound trip arrives and goes back to the city of departure; a two-leg journey needs at least
   45 minutes to change at the same station and 120 minutes with a station change.
2. **Load the segments** (`segment_info`): every trip must exist (`404`) and be open for booking (`409
   TRIP_NOT_BOOKABLE`).
3. **Lock the fares** (`lock_fare_for_booking`, `SELECT … FOR UPDATE`, always in trip/class order to avoid
   deadlocks). Two customers booking the same fare at the same moment are serialised here, so the automatic
   seat assignment never hands out the same seat twice.
4. **Check a waiting-list offer** if the booking answers one (`waitlist_entry_for_booking`): the offer must
   belong to the customer, be for these trips and still be valid (`409 OFFER_NOT_VALID`).
5. **Price the tickets**: price of the fare per segment and passenger; a discount code is checked with
   `check_discount` (valid dates, usage limit, minimum amount, company) and the discount is shared among the
   tickets in proportion to their prices. Every share is rounded to cents and the rounding difference goes
   to the last ticket, so the sum of `price_paid` always equals the booking's total exactly.
6. **Insert the booking** with a new 6-character PNR (alphabet without the look-alike characters `0 O 1 I`).
   If the PNR already exists (`booking_pnr_code_key`), the whole transaction is retried with a new code (at
   most 5 times).
7. **Insert one ticket per segment and passenger.** `ticket_no = (segment − 1) · passengers + passenger`.
   Requested seats are kept; the other passengers get the first free seats of their class (`free_seats`) that
   nobody in the same booking requested. If there are not enough, `409 FARE_FULL` with the hint
   `join_waitlist`. Every insert passes `trg_check_ticket`, and a seat that someone else took in the
   meantime is rejected by the unique index `ux_active_seat_per_trip`.
8. **Redeem loyalty points** if requested, through `services/loyalty.redeem` (Part E; `trg_check_redeem`
   checks the balance).
9. **Charge the card** for the rest (`insert_charge`, reference `TX-<PNR>`). Payments are simulated: the card
   is validated but never stored.
10. **Confirm** the booking and its tickets and **notify** the customer (`Booking confirmed` notification).
11. **Earn points** through `loyalty.earn_for_booking` (Part E; `trg_update_tier` may upgrade the tier).
12. **Close the waiting-list entry** (`accept_offer`) when the booking answers an offer.

Any error in any step rolls the whole booking back: no half-written booking, ticket or payment is ever left.

### From a database error to the right place on the screen

Triggers and constraints raise ordinary PostgreSQL errors. The shared error handler (`app/errors.py`, Part A)
turns them into the API error format `{"error": {"code", "message", "hint"}}`, and the `/book` page sends
every code back to the step where the customer can fix it:

| Raised by | API error | What the `/book` page does |
|---|---|---|
| unique index `ux_active_seat_per_trip` | `409 SEAT_TAKEN` | goes back to the seat step, reloads the seat map, puts the lost seat back to "automatic" and explains why |
| `trg_check_ticket` (`RAISE … HINT 'join_waitlist'`) or the service's own check | `409 FARE_FULL`, hint `join_waitlist` | goes back to the trip step and shows the "Join the waiting list" panel |
| `check_discount` finds no valid code | `400 INVALID_DISCOUNT` | message under the discount code field, price without discount |
| `trg_check_redeem` | `409 INSUFFICIENT_POINTS` | message under the loyalty points box |
| anything else | its own code and message | red banner above the form |

The service raises `FARE_FULL` itself when it cannot find enough free seats, with exactly the trigger's
message ("Fare class economy of trip 1 is fully booked"), so the customer sees the same text whichever of the
two detected it.

### Cancellation and refund

The refund preview (`refund_preview`) finds, for every ticket that has not departed, the rule of the
company's cancellation policy with the largest `min_hours_before` that still fits the time left, and
computes `price_paid · refund_percentage / 100 − cancellation_fee` (never below 0).
`POST /api/bookings/:id/cancel` first locks the booking row, then writes the refund payments and the
`cancellation` rows in one statement (`cancel_booking`). The triggers do the rest (see C.3). Because of the
lock, a second cancel request sent at the same moment waits and then receives `409 NOTHING_TO_CANCEL`; a
double refund is impossible anyway because of `UNIQUE (booking_id, ticket_no)` on `cancellation`.

### Waiting list

`POST /api/waitlist` is accepted only when the fare really has fewer free seats than requested; the partial
unique index `ux_active_waitlist_entry` stops a customer from waiting twice for the same fare
(`409 ALREADY_WAITLISTED`). The queue position is the number of earlier active entries plus one. When a seat
is released, `trg_after_cancellation` offers it to the first waiting customer for two hours. The job
`expire_and_reoffer` runs every minute: `expire_offers` closes offers whose deadline has passed and
`offer_next_after_expiry` offers the freed seats (free seats minus seats already offered) to the next
customers in the queue. The `/waitlist` page counts down from `offer_seconds_left`, a value the database
computes, so the countdown is right whatever the time zones of the browser and the server are.

### Front end

The four booking steps are separate components (`BookTripStep`, `BookPassengersStep`, `BookSeatsStep`,
`BookPaymentStep`). The validation, seat selection and request body live in plain functions
(`bookingState.js`) outside React; `BookPage` only holds the state and handles the errors listed above. The
seat map is Part B's `SeatMap` component and the points box is Part E's `RedeemPoints` component, both used
only through their agreed props. Until Part B's trip endpoints are merged, the pages fall back to sample data
for the seed trips 1 to 4 (shown with a small note), only when the trip endpoint answers `404`.

### Tests

82 automated tests (`pytest tests/test_c_*.py`, all passing on a freshly reset database):

| File | Tests | Covers |
|---|---|---|
| `test_c_rules.py` | 40 | request validation, itinerary rules, discount distribution, Luhn, PNR, seat assignment |
| `test_c_booking.py` | 23 | quote, one-way / round-trip / two-leg bookings, seats, discounts, every error code, rollback, 6 parallel bookings for 4 seats (exactly 4 succeed) |
| `test_c_reservations.py` | 10 | list, detail, ownership, refund preview, cancellation, 4 parallel cancellations (one refund) |
| `test_c_waitlist.py` | 9 | join, queue position, offer after cancellation, booking an offer, expiry and re-offer, leave |

The two parallel tests were checked to fail when the fare lock or the booking lock is removed.

## C.3 Advanced database components in action

The outputs below come from running the API against a freshly reset database (seed data; trip 1 is the
bus AB-101 Ankara → Istanbul with 4 economy seats, Jane, Ali and Zeynep are customers).

### `ux_active_seat_per_trip`: a seat is sold only once

Jane books seat 1A on trip 1. Ali then asks for the same seat:

```
POST /api/bookings  (Ali, seat 1A)  ->  HTTP 409
{"error": {"code": "SEAT_TAKEN",
           "message": "This seat has just been taken. Please choose another seat.", "hint": null}}

trip_id | seat_no | ticket_status | booking_id
1       | 1A      | confirmed     | 2
```

Inserting the ticket directly in SQL is refused by the index itself:

```
UniqueViolation: duplicate key value violates unique constraint "ux_active_seat_per_trip"
```

On the page, the customer is taken back to the seat step (screenshot 10 in C.4).

### `trg_check_ticket`: a full fare leads to the waiting list

```
Before (v_fare_availability):  trip 1 economy  total_seats 4  available_seats 3
Zeynep books 3 seats           ->  HTTP 201
After:                         trip 1 economy  total_seats 4  available_seats 0

POST /api/bookings  (Ali, 1 seat)  ->  HTTP 409
{"error": {"code": "FARE_FULL", "message": "Fare class economy of trip 1 is fully booked",
           "hint": "join_waitlist"}}

Direct INSERT INTO ticket  ->  RaiseException: Fare class economy of trip 1 is fully booked

POST /api/waitlist  (Ali)  ->  HTTP 201  {"entry_id": 1, "queue_position": 1}
```

### `trg_after_cancellation` and `trg_check_refund`: seat released, refund, offer, notifications

Zeynep cancels her 3 tickets 232 hours before departure (policy "Flexible bus": full refund until 24 h):

```
GET  /api/bookings/5/refund-preview  ->  3 tickets, 100 %, refund_total 1950.00
POST /api/bookings/5/cancel          ->  {"booking_id": 5, "cancelled_tickets": [1, 2, 3], "refund_total": 1950.0}

After (v_fare_availability):  trip 1 economy  total_seats 4  available_seats 3

cancellation:   booking_id | ticket_no | refund_amount | refund_payment_id
                5          | 1         | 650.00        | 4
                5          | 2         | 650.00        | 5
                5          | 3         | 650.00        | 6

waitlist_entry: entry_id | customer_id | trip_id | fare_class | entry_status
                1        | 5 (Ali)     | 1       | economy    | offered

notification:   user_id    | title               | message
                6 (Zeynep) | Ticket cancelled    | Ticket 1 was cancelled. Refund: 650.00 TRY
                5 (Ali)    | A seat is available | A seat in economy class on trip 1 is now available for you.
                6 (Zeynep) | Ticket cancelled    | Ticket 2 was cancelled. Refund: 650.00 TRY
                6 (Zeynep) | Ticket cancelled    | Ticket 3 was cancelled. Refund: 650.00 TRY
```

The trigger cancelled the tickets (the seats became free), closed the booking, notified Zeynep for every
ticket and offered one seat to Ali, the only waiting customer, until two hours later
(`GET /api/waitlist/offers` shows the deadline). A refund larger than the price paid is refused by
`trg_check_refund`:

```
INSERT INTO cancellation (…, refund_amount = price_paid + 1)
  ->  RaiseException: Refund 601.00 exceeds the price paid 600.00
```

### View `v_booking_overview`

"My reservations" reads this view; it adds the first departure, the number of active tickets and the period
(active or past) to every booking:

```
pnr_code | booking_status | trip_type | total_price | first_departure     | active_tickets | period
59A4JR   | cancelled      | one_way   | 1950.00     | 2026-12-25 08:00:00 | 0              | past
```

A cancelled booking moves to the "Past" tab even though its trip is still in the future.

## C.4 User manual (customer)

All screenshots are in `docs/final/screenshots/c/`.

### Booking a trip

A booking starts from a trip found in the search (Part B), which opens
`/book?type=one_way|round_trip|two_leg&trips=…&class=…&passengers=…`. Booking needs a customer account; a
visitor is sent to the login page first and comes back afterwards. The page has four steps; the summary on the
right always shows the price.

**Step 1, Trip.** Check the trips, times, class, price and free seats. A round trip shows "Outbound" and
"Return", a two-leg journey "Leg 1" and "Leg 2". Click **Continue**.

![Trip step of a round trip](../screenshots/c/01_book_trip.png)

![Trip step of a two-leg journey](../screenshots/c/09_book_two_leg.png)

**Step 2, Passengers.** Enter the first name, last name, birth date and type (adult, child, student, senior)
of every passenger. Passenger 1 is filled in with your own name. Missing or wrong fields are marked in red when
you click **Continue**.

![Missing passenger data](../screenshots/c/02_book_passengers_errors.png)

![Passengers filled in](../screenshots/c/03_book_passengers.png)

**Step 3, Seats.** Choose a passenger with the tabs, then click a free seat of your class (taken seats are grey,
seats of another class cannot be chosen). Clicking the seat again undoes the choice. Passengers without a chosen
seat get the first free seat automatically; **Assign automatically** clears all choices of a trip.

![Seat selection](../screenshots/c/04_book_seats.png)

**Step 4, Payment.** Enter a discount code and click **Apply**; the summary shows the discount. **Remove** takes
the code off again. If you are a member of the company's loyalty program, you can pay part of the price with
points. Then enter the card details and click **Confirm and pay**. Payments are simulated and card details are
not stored.

![Invalid discount code](../screenshots/c/05_book_discount_invalid.png)

![Invalid card number](../screenshots/c/06_book_payment_card_error.png)

![Payment step with discount](../screenshots/c/07_book_payment.png)

After the payment the booking page opens with its PNR code, the tickets with their seats and the payment.

![Booking confirmed](../screenshots/c/08_booking_confirmed.png)

### When something goes wrong while booking

| Message | Meaning and what to do |
|---|---|
| "One of the chosen seats has just been taken by someone else…" | Another customer was faster. The page returns to the seat step, the seat is now taken and your passenger is back on "automatic": choose another seat or continue. |
| "Fare class … is fully booked. You can join the waiting list below." | No seats left in this class. Join the waiting list (see below) or search for another trip. |
| "… is not valid for this booking" under the discount code | The code does not exist, has expired, has been used up, or does not apply to this company or amount. |
| "Insufficient points …" under the points box | Your point balance is lower than the points you wanted to use. |
| "Enter a valid 16-digit card number", "Card has expired", "Use MM/YY", "3 digits" | Correct the card field shown in red. |
| "The link does not name the right trips." | The booking link is incomplete; start again from the search. |

![Seat taken](../screenshots/c/10_book_seat_taken.png)

![Fare fully booked](../screenshots/c/11_book_fare_full.png)

![Invalid booking link](../screenshots/c/22_book_invalid_link.png)

### My reservations

**My reservations** in the menu lists your bookings in two tabs: **Active** (trips still to come) and **Past**
(completed or cancelled). **Details** opens a booking; **Cancel** opens the cancellation directly.

![Active reservations](../screenshots/c/15_bookings_active.png)

![Past reservations](../screenshots/c/16_bookings_past.png)

The detail page shows the tickets per trip with passengers and seats, all payments and refunds, and the
cancellations. For a completed trip, **Rate this trip** opens the review form (Part B).

![Past booking with "Rate this trip"](../screenshots/c/17_booking_past_detail.png)

### Cancelling a reservation

Click **Cancel reservation**. The dialog shows, for every ticket, the hours left before departure, the rule of
the company's cancellation policy and the refund. Enter a reason if you like and click **Cancel all tickets**.
The refund goes back to the card used for the booking, and the page then shows the refunds and cancellations.
**Keep booking** closes the dialog without changes.

![Cancellation dialog](../screenshots/c/18_cancel_dialog.png)

![Cancelled booking](../screenshots/c/19_booking_cancelled.png)

### Waiting list

When a fare is fully booked, the trip step shows **Join the waiting list**. Choose how many seats you need and
join; the page tells you your place in the queue.

![Joined the waiting list](../screenshots/c/12_waitlist_joined.png)

**Waiting list** in the menu shows your offers, the trips you are waiting for with your place in the queue, and
your history. **Leave** removes you from a queue after confirmation.

![Waiting in the queue](../screenshots/c/13_waitlist_queue.png)

![Leaving the waiting list](../screenshots/c/14_waitlist_leave_dialog.png)

When a seat is released, the first customer in the queue receives an offer (and a notification). The offer is
valid for **2 hours**; the countdown shows the time left. **Book now** opens the booking page for the offered
trip; the booking is completed in the usual four steps. An offer that is not used in time expires and the seat
is offered to the next customer.

![Seat offer with countdown](../screenshots/c/20_waitlist_offer.png)

![Booking an offered seat](../screenshots/c/21_book_from_offer.png)

## C.5 Changes after the design report

* `reservation_tickets` also returns `trip_id`, `arrival_time` and `passenger_type`, `my_reservations` also
  returns `last_arrival`, and `my_waitlist` also returns `offer_seconds_left`, for the pages. The statements
  are otherwise unchanged.
* New query ids: `lock_fare_for_booking` and `lock_customer_booking` (the two row locks described in C.2) and
  `fare_seat_status` (free seats of a fare when joining the waiting list). No change to `schema.sql` or
  `advanced.sql` was needed.

## C.6 Limitations

* **Payments are simulated.** The card is checked (Luhn, expiry, CVC) but no payment provider is called; card
  data is never stored, only a reference `TX-<PNR>`.
* **Whole-booking cancellation only.** The cancellation always cancels all remaining tickets of a booking; the
  wireframe's "Cancel selected tickets only" is not implemented.
* **Earned loyalty points are not reversed** when a booking is cancelled.
* **Time zone.** Trip times are stored without a time zone and compared with the database clock. If the
  database container does not run in the local time zone (Europe/Istanbul), the hours left before departure
  and the booking times are off by the difference (reported to Part A: set `TZ` in `docker-compose.yml`).
