<!--
Part E – loyalty program (additional functionality), system-level tests, report assembly.
Screenshots: scripts/test_all.sh --screenshots (e2e/tests/09_loyalty_pages.spec.js) saves docs/final/screenshots/e/*.png.
-->

# Implementation

## Loyalty Program (Additional Functionality)

A transportation company can run one or more loyalty programs. A program defines how many points a customer earns per
TRY paid (`points_per_try`), what one point is worth when it is redeemed (`point_value`), and a ladder of tiers. Each
tier has a minimum number of *lifetime* points, a bonus multiplier and a list of perks. Customers join a program,
start at the entry tier, earn points on every confirmed booking with the company and can pay part of a later booking
with their points.

**Company endpoints** (role *company*; every query is restricted to `company_id` from the session):

| Endpoint | Purpose | SQL |
|---|---|---|
| `GET /api/company/loyalty` | programs with tiers, perks and member count | `company_programs` |
| `POST /api/company/loyalty/programs` | create a program with its tiers and perks in one transaction | `insert_program`, `insert_tier`, `insert_perk` |
| `POST .../programs/:id/tiers` | add a tier later; members who already qualify move up | `insert_tier`, `retier_members` |
| `POST` / `DELETE .../programs/:id/perks` | add or remove a perk of a tier | `insert_perk`, `delete_perk` |
| `PATCH .../programs/:id` | activate / deactivate a program | `set_program_active` |
| `GET .../programs/:id/members` | members with tier, balance and lifetime points | `program_members` |
| `GET /api/company/loyalty/report` | members and outstanding points per tier | `program_report` |

**Customer endpoints** (role *customer*):

| Endpoint | Purpose | SQL |
|---|---|---|
| `GET /api/loyalty/programs` | active programs the customer has not joined | `list_programs` |
| `POST /api/loyalty/memberships` | join a program at its entry tier | `enroll` |
| `GET /api/loyalty/memberships` | dashboard cards | `loyalty_dashboard`, `tier_perks` |
| `GET /api/loyalty/memberships/:no/history` | point history of one membership | `membership_owner`, `point_history` |
| `GET /api/loyalty/eligible?trip_ids=1,2` | memberships usable for a booking | `eligible_memberships` |

When a program is created, the API checks the tier set before anything is written: there must be at least one tier,
exactly one tier must start at 0 points, minimum points and names must be distinct, and the multiplier may not
decrease when the minimum grows. A duplicate program name of the same company is rejected by the unique constraint
`(company_id, program_name)` and reported as `409 DUPLICATE`.

**Booking integration.** The booking code (Part C) calls three service functions inside its own booking transaction,
so a failure anywhere rolls back the whole booking:

```python
eligible_memberships(customer_id, trip_ids)               # used by the payment step
redeem(membership_no, customer_id, booking_id, points)    # -> TRY value of the points
earn_for_booking(booking_id)                              # -> points earned
```

`redeem` checks that the membership belongs to the customer and that its company operates a trip of the booking
(`membership_booking_match`), then inserts a negative *redeem* point transaction and a payment with method `points`
of `points × point_value` TRY. It does not check the balance itself: that is the job of the trigger
`trg_check_redeem`, which sees the committed balance inside the same transaction. `earn_for_booking` runs the design
query `earn_points`, which gives every matching membership
`floor(Σ price_paid × points_per_try × tier multiplier)` points; the tier upgrade is left to `trg_update_tier`.

**Pages.** `/loyalty` shows a card per membership (tier, balance and its TRY value, a progress bar to the next tier,
perks) and the programs the customer can still join. `/loyalty/:no` shows the point history. `/company/loyalty`
lets a company manage its programs, tiers and perks, see its members and the members-per-tier report and create a new
program with a tier editor. The component `RedeemPoints` is embedded in the payment step of the booking page; it
limits the points to `min(balance, ⌊total / point_value⌋)` and shows their value before the customer applies them.

### Changes to the queries of the design report

| Query | Change | Reason |
|-------------|-----------------|-----------------|
| `company_create_program`, `redeem_points` | Split into single statements that run in one transaction | One statement per named query; a program can have any number of tiers and perks |
| `list_programs` | `point_value` and the tier list with multipliers and perks; sorted by program name as well | Shown on the cards under *Join a program* |
| `enroll` | Only active programs of approved companies | The design query would also accept the number of a program that is not listed |
| `loyalty_dashboard` | Program and tier details, `program_active`; sorted by membership number | Progress bar; mark of a paused program |
| `point_history` | No `LIMIT 20`; `transaction_no` | The history page shows every transaction |
| `earn_points` | Skips a membership that already has an *earn* row for the booking; no row for 0 points | Calling it twice for a booking cannot earn twice |
| `redeem_points` | Membership and booking are checked first (`membership_booking_match`) | Points are only valid for trips of the program's company |
| `program_report` | `program_id` | Identifies the program of a row |

New queries: `lock_memberships_of_customer` and `lock_memberships_of_booking` (see `trg_check_redeem` in the next
chapter), `retier_members` (when a company adds a tier, members who already have enough lifetime points move up; the
trigger would only do this at their next point transaction), and the queries for managing perks, programs and members.

**Deactivated programs.** In the design queries an inactive program is not listed (`list_programs`) and earns no
points (`earn_points`). Customers who are already members still see it: their card is marked *Program paused* and keeps the
balance and the point history, so that their points do not seem to disappear. Nobody can join, earn or redeem until
the company activates the program again.

# Advanced database components

## View `v_membership_status`

The points balance and the lifetime points are never stored; they are derived from the point transactions by the
view `v_membership_status` (sum of all points, and sum of the positive ones). Every loyalty page, the eligibility check
of the payment step and the company report read this view, so the numbers are always consistent with the history.
For the demo customer Jane the view returns:

| Program | Tier | Balance | Lifetime |
|---|---|---|---|
| Anadolu Club | Silver | 670 | 1 170 |
| SkyMiles | Bronze | 0 | 0 |

which is exactly the sum of her history `+650 (X7K2QA)`, `+300 (PAST01)`, `−500 (K4M9PZ)`, `+220 (K4M9PZ)`.

## Trigger `trg_check_redeem`

Fired by: a customer applies loyalty points in the payment step of a booking. Before the *redeem* row is inserted,
the trigger computes the current balance of the membership and raises an exception if the redemption would make it
negative. The API turns the exception into `409 INSUFFICIENT_POINTS`, and because the payment row is inserted in the
same transaction after the point transaction, nothing is written:

| | Balance | Payments of the booking |
|---|---|---|
| Before: redeem 671 points with a balance of 670 | 670 | – |
| After: *"Insufficient points: balance 670, requested 671"* | 670 | none |
| Redeem 500 points instead | 170 | `points`, 50.00 TRY |

**Concurrency.** Under PostgreSQL's default isolation (*read committed*) the trigger alone is not enough: two
bookings that redeem at the same moment would both compute the balance from committed rows and both pass. The
service therefore first locks the customer's membership rows (`SELECT ... FOR UPDATE`, always in `membership_no`
order so that redeem and earn cannot deadlock). The second booking waits for the first one to commit, and its
trigger then sees the reduced balance. The test `test_simultaneous_redeems_cannot_spend_the_same_points` runs two
redemptions of 400 points from a balance of 670 in parallel threads: exactly one succeeds and the other receives
`INSUFFICIENT_POINTS`. Without the lock the same test shows the second redemption failing with a primary-key
collision instead, and two simultaneous *earn* transactions losing one booking.

## Trigger `trg_update_tier`

Fired by: every point transaction, i.e. when a booking is confirmed and points are earned. After the insert, the
trigger moves the membership to the highest tier whose minimum is not above the lifetime points. The Python code never
changes a tier. Example from the tests (program with Bronze 0, Silver 500 ×1.5, Gold 1 500 ×2.0, 1 point per TRY):

| Booking | Points earned | Lifetime | Tier after the trigger |
|---|---|---|---|
| 2 × 400 TRY at Bronze (×1.0) | 800 | 800 | Silver |
| 650.33 TRY at Silver (×1.5) | 975 | 1 775 | Gold |

Since only lifetime points count, redeeming points never moves a member down.

# Testing


## Approach

Testing has three levels. **API tests** (pytest) call every endpoint of a part through Flask's test client against a
separate database `mttbms_test`, which is re-created from the SQL scripts at the start of the run (and before tests
that change shared data). They cover the successful cases and every documented failure: validation errors, wrong
role, someone else's data, and each database rule (unique indexes, triggers, check constraints). **Concurrency
tests** send simultaneous requests from several threads: some through the test client or directly to the service
functions, and those in `test_concurrency.py` over HTTP to a real multi-threaded server. **End-to-end tests**
(Playwright) drive the browser through complete user scenarios.

`scripts/test_all.sh` runs everything: it resets the database, runs pytest, starts the back end and the front end,
runs Playwright and prints the numbers used in this chapter.

## API tests per part

| Part | Test file(s) | Tests |
|---|---|---|
| A – platform, authentication, administrator | `test_a_*.py` | 47 |
| B – search, trips, reviews, alerts | `test_b_*.py` | 106 |
| C – booking, waiting list, cancellation | `test_c_*.py` | 83 |
| D – company operations | `test_d_company.py` | 33 |
| E – loyalty program | `test_e_loyalty.py` | 39 |
| System – simultaneous requests to a real server | `test_concurrency.py` | 4 |
| **Total** | | **312**, all passing |

The loyalty tests check, among others: creating a three-tier program and joining it (starting tier, second join
`409 ALREADY_MEMBER`); eleven invalid programs (`400`); earning with the exact formula and the automatic tier upgrade;
earning in several programs of one booking; redeeming above the balance (`409`, no payment written) and a valid
redemption (payment with method `points`); redeeming with a program of another company (`400`); another customer's
history (`404`); an inactive program (not listed, cannot be joined, earns nothing); and two simultaneous
redemptions or earnings of the same customer (see `trg_check_redeem` above).

## Concurrency

These tests send simultaneous requests from threads that wait at a `threading.Barrier`, so that they reach the
database at the same moment (the price-alert test uses two overlapping transactions instead):

- **No overselling.** Twenty booking requests for one seat each reach the 4-seat bus trip at the same time
  (`test_concurrency.py`): exactly four succeed, the other sixteen get `409 FARE_FULL`, each of the four seats is sold
  once and `v_fare_availability` shows 0 free seats. `test_c_booking.py` checks the same with six bookings. The
  booking transaction first locks the fare row (`SELECT … FOR UPDATE`, query `lock_fare_for_booking`), so bookings of
  the same fare run one after the other and each one sees the seats sold before it. Behind this lock, the capacity
  check of `trg_check_ticket` and the partial unique index `ux_active_seat_per_trip` reject any ticket that would
  still exceed the capacity or take a sold seat, and the whole booking rolls back.
- **One customer per seat.** Two customers book the same seat at the same time (`test_concurrency.py`), once when it
  is the last seat of the trip and once while other seats are free. One booking succeeds; the other gets a `409` error
  and leaves nothing in the database.
- **One refund per ticket.** The same booking is cancelled from several sessions at once (two in
  `test_concurrency.py`, four in `test_c_reservations.py`): one request succeeds, the others get
  `409 NOTHING_TO_CANCEL`, and every ticket has exactly one cancellation and one refund. The cancellation locks the booking row first, and `UNIQUE (booking_id, ticket_no)`
  in `cancellation` would reject a second one.
- **One price-alert notification.** Two runs of the alert-matching job at the same time notify each alert once
  (`test_b_queries.py`; the job locks the alerts with `FOR UPDATE SKIP LOCKED`).
- **No double spending of points.** Two simultaneous redemptions of the same membership (`test_e_loyalty.py`): only
  one succeeds when the balance covers just one of them. The redemption first locks the membership row
  (`SELECT … FOR UPDATE`, query `lock_memberships_of_customer`), so `trg_check_redeem` always reads the up-to-date balance.
- **No lost points.** Two simultaneous earnings of the same membership both count.

## End-to-end scenarios

The end-to-end tests (`e2e/`, Playwright) drive the real application in a browser – React front end, Flask API and
PostgreSQL together – starting every scenario from freshly loaded sample data:

| Scenario | What is checked | Result |
|-----------|----------------------------------|-----|
| Registration and login | customer registration (e-mail already used, then success), log out / log in, wrong password; company registration → *waiting for approval* → administrator approves → company logs in and has a notification | passed |
| Search and booking | search with a transport filter; trip details; booking two passengers with `STUDENT10` (total 1 170 TRY); both seats shown as taken; confirmation notification | passed |
| Round trip and two-leg | a round trip and a two-leg journey are each booked as one reservation with two segments | passed |
| Waiting list | the bus is booked full; a second customer joins the waiting list (position 1); the first booking is cancelled; the waiting customer receives the offer and books the seat | passed |
| Cancellation | refund preview with the policy rule (80 % − 50 TRY = 1 070 TRY), cancellation, refund payment, seat free again | passed |
| Company trip life cycle | a trip that would overlap another trip of the same train is rejected (`VEHICLE_BUSY`); the trip is created, booked by a customer and cancelled by the company; the customer is refunded and notified | passed |
| Loyalty | joining a program, earning 325 points with a booking, paying 10 TRY of the next booking with 100 points | passed |
| Loyalty pages | customer: join, point history, more points than the balance cannot be applied, paying 50 TRY with 500 points. Company: a program with a falling multiplier is rejected, then created; perks added and removed; a new tier moves a member up; a deactivated program is paused for its members and hidden from others | passed |
| Administrator | suspending a customer (login refused), reactivating, hiding a review | passed |

All 15 end-to-end tests pass (about 45 seconds). They are run by `scripts/test_all.sh`, or alone with
`cd e2e && npm install && npm test`.

# Limitations

- Points earned for a booking that is cancelled later are not taken back, and redeemed points are not returned on
  cancellation; the refund is computed on the ticket price only.
- Points do not expire. The schema allows *expire* transactions, but no job creates them.
- A deactivated program keeps its members and their balances, but they can neither earn nor redeem until the company
  activates it again.

# Customer guide

## Joining a loyalty program

1. Choose **Loyalty** in the top menu.
2. Under **Join a program** every active program you have not joined yet is listed with its company, the points per
   TRY, its tiers and the perks of the highest tier.
3. Click **Join**. The program appears under **My memberships** at its entry tier with 0 points.

![Programs you can join](../screenshots/e/01_join_a_program.png)

![After joining Anadolu Club](../screenshots/e/02_joined.png)

*Possible message:* "You are already a member of this program." – you joined it before (for example in another tab).

## Following your points

Each card under **My memberships** shows your tier and its point multiplier, your balance and its value in TRY, your
lifetime points, a progress bar with the points still needed for the next tier, and the perks of your tier. Click
**Point history →** to see every earning and redemption with its date and booking code (PNR).

![Membership cards](../screenshots/e/03_my_memberships.png)

![Point history of a membership](../screenshots/e/04_point_history.png)

You earn points automatically when a booking with the program's company is confirmed. When your lifetime points reach
the minimum of a higher tier, you move up at once and earn more points per TRY from then on.

If a card is marked **Program paused**, the company has deactivated the program. You keep your tier and your points,
but you cannot earn or use points until the company activates it again.

![Card of a paused program](../screenshots/e/11_program_paused.png)

## Paying with points

In the payment step of a booking, a box **Use (program name) points** appears if you have points in a program of a company that
operates one of your trips. Enter the number of points (at most your balance and at most the amount to pay) – the
value in TRY is shown next to it – and click **Apply**. The amount charged to your card is reduced by that value.
Click **Remove** to pay without points.

![Payment step with 500 points applied](../screenshots/e/06_pay_with_points.png)

*Possible messages:*

- "Enter a whole number between 1 and …" – you entered more points than you can use; **Apply** stays disabled.
- "Insufficient points: balance …, requested …" – your balance changed since the page was opened; enter a smaller
  number.

![More points than the balance](../screenshots/e/05_too_many_points.png)

# Company guide

## Creating a loyalty program

1. Choose **Loyalty** in the top menu.
2. In **Create a loyalty program** enter the program name, the points a customer earns per TRY and the value of one
   point in TRY.
3. Fill in the tiers: exactly one tier must start at 0 points; every further tier needs more lifetime points and at
   least the multiplier of the tier below it. Perks are separated by commas. **+ Add tier** adds a row.
4. Click **Save program**.

*Possible messages:* "Exactly one tier must start at 0 points", "The multiplier of 'Gold' cannot be lower than that of
'Silver'", "A record with these values already exists" (you already have a program with this name).

![A program with a wrong multiplier is not saved](../screenshots/e/08_new_program_error.png)

![The new program with its tiers and perks](../screenshots/e/09_program_created.png)

## Managing a program

- **Tiers and perks:** type a perk next to a tier and click **Add**; click **×** on a perk to remove it. **Add a tier**
  under the table adds a higher tier; members who already have enough lifetime points move up immediately.
- **Deactivate / Activate:** an inactive program cannot be joined, and its points can be neither earned nor used. It is
  hidden from other customers; its members still see it, marked **Program paused**.
- **Members (n):** shows each member's tier, balance, lifetime points and enrollment date.
- **Members per tier:** the number of members and the outstanding (unredeemed) points per tier of every program.

![Loyalty page of a company with the members of a program](../screenshots/e/07_company_program_members.png)

![An inactive program](../screenshots/e/10_program_inactive.png)
