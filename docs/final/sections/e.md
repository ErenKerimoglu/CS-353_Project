<!--
Part E – loyalty program (additional functionality), system-level tests, report assembly.
Screenshots are added when the Playwright loyalty.spec produces docs/final/screenshots/e/*.png.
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
tests** start the real Flask server and send simultaneous requests from several threads. **End-to-end tests**
(Playwright) drive the browser through complete user scenarios and save the screenshots used in this manual.

## API tests per part

| Part | Test file(s) | Tests |
|---|---|---|
| A – platform, authentication, administrator | `test_a_*.py` | 47 |
| B – search, trips, reviews, alerts | `test_b_*.py` | 106 |
| C – booking, waiting list, cancellation | `test_c_*.py` | 83 |
| D – company operations | `test_d_company.py` | 33 |
| E – loyalty program | `test_e_loyalty.py` | 39 |
| **Total** | | **308**, all passing |

The loyalty tests check, among others: creating a three-tier program and joining it (starting tier, second join
`409 ALREADY_MEMBER`); eleven invalid programs (`400`); earning with the exact formula and the automatic tier upgrade;
earning in several programs of one booking; redeeming above the balance (`409`, no payment written) and a valid
redemption (payment with method `points`); redeeming with a program of another company (`400`); another customer's
history (`404`); an inactive program (not listed, cannot be joined, earns nothing); and two simultaneous
redemptions or earnings of the same customer (see `trg_check_redeem` above).

## Concurrency

Several tests send simultaneous requests from threads that wait at a `threading.Barrier`, so they really reach the
database at the same moment:

- **No overselling.** Six customers book one seat of the 4-seat bus trip at the same time (`test_c_booking.py`):
  exactly four bookings succeed, the other two get `409 FARE_FULL`, and `v_fare_availability` shows 0 free seats,
  never a negative number. The capacity check of `trg_check_ticket` and the partial unique index
  `ux_active_seat_per_trip` run inside each booking transaction, so a ticket that would exceed the capacity or take a
  seat that another transaction has just taken makes the whole booking roll back.
- **One refund per ticket.** The same booking is cancelled from several sessions at once (`test_c_reservations.py`):
  one request succeeds, the others get `409 NOTHING_TO_CANCEL`, and every ticket has exactly one cancellation and one
  refund (`UNIQUE (booking_id, ticket_no)` in `cancellation`).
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
|---|---|---|
| Registration and login | customer registration (e-mail already used, then success), log out / log in, wrong password; company registration → *waiting for approval* → administrator approves → company logs in and has a notification | passed |
| Search and booking | search with a transport filter; trip details; booking two passengers with `STUDENT10` (total 1 170 TRY); both seats shown as taken; confirmation notification | passed |
| Round trip and two-leg | a round trip and a two-leg journey are each booked as one reservation with two segments | passed |
| Waiting list | the bus is booked full; a second customer joins the waiting list (position 1); the first booking is cancelled; the waiting customer receives the offer and books the seat | passed |
| Cancellation | refund preview with the policy rule (80 % − 50 TRY = 1 070 TRY), cancellation, refund payment, seat free again | passed |
| Company trip life cycle | a trip that would overlap another trip of the same train is rejected (`VEHICLE_BUSY`); the trip is created, booked by a customer and cancelled by the company; the customer is refunded and notified | passed |
| Loyalty | joining a program, earning 325 points with a booking, paying 10 TRY of the next booking with 100 points | passed |
| Administrator | suspending a customer (login refused), reactivating, hiding a review | passed |

All 13 end-to-end tests pass (about 35 seconds). They are run with `cd e2e && npm install && npm test`, which also
starts the back end and the front end when they are not running.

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

*Possible message:* "You are already a member of this program." – you joined it before (for example in another tab).

## Following your points

Each card under **My memberships** shows your tier and its point multiplier, your balance and its value in TRY, your
lifetime points, a progress bar with the points still needed for the next tier, and the perks of your tier. Click
**Point history →** to see every earning and redemption with its date and booking code (PNR).

You earn points automatically when a booking with the program's company is confirmed. When your lifetime points reach
the minimum of a higher tier, you move up at once and earn more points per TRY from then on.

## Paying with points

In the payment step of a booking, a box **Use … points** appears if you have points in a program of a company that
operates one of your trips. Enter the number of points (at most your balance and at most the amount to pay) – the
value in TRY is shown next to it – and click **Apply**. The amount charged to your card is reduced by that value.
Click **Remove** to pay without points.

*Possible message:* "Insufficient points: balance …, requested …" – your balance changed since the page was opened;
enter a smaller number.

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

## Managing a program

- **Tiers and perks:** type a perk next to a tier and click **Add**; click **×** on a perk to remove it. **Add a tier**
  under the table adds a higher tier; members who already have enough lifetime points move up immediately.
- **Deactivate / Activate:** an inactive program is hidden from customers, cannot be joined and earns no points.
- **Members (n):** shows each member's tier, balance, lifetime points and enrollment date.
- **Members per tier:** the number of members and the outstanding (unredeemed) points per tier of every program.
