# Part E – Loyalty Program (additional functionality), System Tests, Final-Report Assembly

**Read first:** `00_CONTRACT.md`. Design report: §3.3 (Company Loyalty Program), §4.1 view `v_membership_status`,
§4.2 triggers `trg_check_redeem`, `trg_update_tier`.
**You own:** `backend/app/sql/e_loyalty.sql`, `backend/app/routes/loyalty.py`, `backend/app/services/loyalty.py`
(replace A0's stubs, **keep the signatures**), `frontend/src/parts/e/` (incl. `RedeemPoints.jsx`),
`tests/test_e_*.py`, `tests/test_concurrency.py`, `e2e/`, `db/seed_e.sql`, `docs/final/` (template & scripts).
**Independent of others:** loyalty only reads bookings that already exist in `seed.sql`; C calls your service
functions, but the stubs keep C working until you merge. The E2E part runs at the end, but you can write the
scenarios from the routes in the part files before the pages exist.

---

## E1. Sample data (`db/seed_e.sql`)
- [x] Jane is a member of **Anadolu Club** (Silver) and **SkyMiles** (Bronze).
- [x] Point history for Jane in Anadolu Club that gives lifetime 1170 / balance 670 (as in the wireframe
      `loyalty_dashboard.png`): earn transactions linked to her bookings (add past bookings if needed, same pattern as
      `seed.sql`) and one redeem of 500.
- [x] Ali has no membership (to demonstrate joining).

## E2. SQL (`app/sql/e_loyalty.sql`)
Design ids (unchanged): `list_programs`, `enroll`, `loyalty_dashboard`, `tier_perks`, `point_history`, `earn_points`,
`program_report`. Split / new:

| id | purpose |
|---|---|
| `insert_program` | `INSERT INTO loyalty_program (...) RETURNING program_id` (from `company_create_program`) |
| `insert_tier`, `insert_perk`, `delete_perk` | tiers & perks |
| `company_programs` | the company's programs with tiers (`JSON_AGG` ordered by `min_points`) and perks, member count |
| `set_program_active` | `UPDATE loyalty_program SET is_active=:is_active WHERE program_id=:program_id AND company_id=:company_id` |
| `program_members` | members of a program: customer name, tier, balance, lifetime, enrollment date (from `v_membership_status`) |
| `membership_owner` | `SELECT m.*, lp.point_value, lp.company_id FROM membership m JOIN loyalty_program lp ... WHERE membership_no=:membership_no AND customer_id=:customer_id` |
| `membership_booking_match` | true if the membership's company operates a trip of the booking (via ticket → trip → route) |
| `insert_redeem_tx`, `insert_points_payment` | the two INSERTs of the design's `redeem_points` |
| `eligible_memberships` | customer's active memberships whose company operates one of `:trip_ids` (`= ANY(:trip_ids)`), with `points_balance`, `point_value` |

## E3. Service functions (`app/services/loyalty.py`) – exact behaviour
- `eligible_memberships(customer_id, trip_ids)` → rows of `eligible_memberships`.
- `redeem(membership_no, customer_id, booking_id, points)` (runs inside C's `tx()`; do not open a new one):
  1. `points` integer > 0 → else 400 VALIDATION.
  2. `membership_owner` → none → 404.
  3. `membership_booking_match` false → 400 "Points of this program cannot be used for this booking".
  4. `insert_redeem_tx` (**`trg_check_redeem`** raises → INSUFFICIENT_POINTS) then `insert_points_payment`.
  5. return `points × point_value` (float, 2 decimals).
- `earn_for_booking(booking_id)` → run `earn_points` with `RETURNING points`; return the sum (0 if no rows).
  **`trg_update_tier`** upgrades the tier automatically – do not do it in Python.

## E4. Endpoints
| Method & path | Role | SQL | Notes |
|---|---|---|---|
| `GET /api/company/loyalty` | company | `company_programs` | |
| `POST /api/company/loyalty/programs` | company | `insert_program`, `insert_tier`, `insert_perk` (one `tx()`) | `{program_name, points_per_try, point_value, tiers:[{tier_name, min_points, bonus_multiplier, perks:[...]}]}`; ≥ 1 tier; exactly one tier with `min_points = 0`; `min_points` distinct; `bonus_multiplier ≥ 1` and non-decreasing with `min_points`; duplicate name → 409 DUPLICATE |
| `POST /api/company/loyalty/programs/:id/tiers` | company | `insert_tier` | adding a tier later (min_points > 0) |
| `POST /api/company/loyalty/programs/:id/perks` · `DELETE .../perks` | company | `insert_perk`, `delete_perk` | `{tier_name, perk}` |
| `PATCH /api/company/loyalty/programs/:id` | company | `set_program_active` | `{is_active}`; inactive programs earn no points and are hidden from customers |
| `GET /api/company/loyalty/programs/:id/members` | company | `program_members` | |
| `GET /api/company/loyalty/report` | company | `program_report` | |
| `GET /api/loyalty/programs` | customer | `list_programs` | programs the customer can still join |
| `POST /api/loyalty/memberships` | customer | `enroll` | `{program_id}` → 201 `{membership_no}`; 409 ALREADY_MEMBER; inactive / unknown program → 404 |
| `GET /api/loyalty/memberships` | customer | `loyalty_dashboard` (+ `tier_perks` per row) | dashboard cards |
| `GET /api/loyalty/memberships/:no/history` | customer | `membership_owner`, `point_history` | 404 if not the customer's |
| `GET /api/loyalty/eligible?trip_ids=1,2` | customer | `eligible_memberships` | used by `RedeemPoints` |

## E5. Pages (`src/parts/e/`, wireframes `loyalty_company.png`, `loyalty_browse.png`, `loyalty_dashboard.png`, `loyalty_redeem.png`)
`navItems`: customer "Loyalty" `/loyalty`; company "Loyalty" `/company/loyalty`.
- **`/company/loyalty`** – program list (active toggle), "New program" form with a tier editor
  (name, min points, multiplier, perks), report table (members / outstanding points per tier), members table.
- **`/loyalty`** – "My memberships" cards (program, company, tier badge, balance, value in TRY, progress bar to
  the next tier "330 points to Gold", perks) + "Join a program" list with **Join** buttons.
- **`/loyalty/:membershipNo`** – history table (date, type earn/redeem, points ±, PNR).
- **`RedeemPoints.jsx`** (used inside C's payment step) – props `{tripIds, total, onChange}`; loads
  `/api/loyalty/eligible`; if none → renders nothing; otherwise a select of memberships and a points input
  limited to `min(balance, floor(total / point_value))`, shows "= 50,00 TRY", calls
  `onChange({membership_no, points, value})` or `onChange(null)`.

## E6. Loyalty tests (`tests/test_e_loyalty.py`)
- company creates a program with 3 tiers → customer sees it in `/loyalty/programs`; joins → starts at the
  `min_points = 0` tier; joins again → 409.
- invalid tier set (no 0 tier, decreasing multiplier) → 400.
- earn: book (insert via SQL or C's endpoint) a confirmed booking with that company → `earn_for_booking` gives
  `floor(Σ price_paid × points_per_try × multiplier)` points; crossing `min_points` upgrades the tier (trigger).
- redeem more than the balance → 409 INSUFFICIENT_POINTS and no payment row; valid redeem → payment `method=points`
  with `amount = points × point_value`.
- redeem with a membership of a company that does not operate the booking's trips → 400.
- history of another customer's membership → 404.
- inactive program → not listed, no points earned.

---

## E7. System-level tests

### E7.1 Concurrency (`tests/test_concurrency.py`)
- Two customers (two logged-in test clients, two threads, a `threading.Barrier`) book **the same last seat**
  of a trip at the same time → exactly one 201, the other 409 SEAT_TAKEN or FARE_FULL; the database has exactly
  one active ticket for that seat.
- 20 parallel bookings for a 4-seat fare (no seat chosen) → exactly 4 succeed, `v_fare_availability.available_seats = 0`,
  never negative.
- Two simultaneous cancellations of the same booking → refunds issued once (one `cancellation` row per ticket).
Run it against the real Flask server started in a fixture (threads), not the test client.
Document the result in the report (why it works: unique partial index + trigger check inside the transaction;
if the 20-booking test ever oversells, tell C and A — the fix is `SELECT ... FOR UPDATE` on the fare row in
`trg_check_ticket`, which then is a change to `advanced.sql` that A must merge).

### E7.2 End-to-end (Playwright, `e2e/`)
`npx playwright test` against the running app with a freshly reset database. One spec per scenario:
1. `auth.spec` – register customer → logout → login; company registers → admin approves → company logs in.
2. `search_book.spec` – Jane searches Ankara→Istanbul, opens trip details, books 2 passengers with seats and STUDENT10, sees the booking.
3. `round_two_leg.spec` – round-trip booking and two-leg booking.
4. `waitlist.spec` – fill a fare, Ali joins the waiting list, Jane cancels, Ali sees the offer and books it.
5. `cancel.spec` – refund preview and cancellation; seat free again in the seat map.
6. `company.spec` – company creates route, vehicle, policy, trip; trip appears in search; company cancels it;
   customer sees the refund and notification.
7. `loyalty.spec` – join program, book, points earned, redeem on the next booking.
8. `admin.spec` – suspend/reactivate, moderate a review, popular routes report.
- Each spec saves full-page screenshots (`deviceScaleFactor: 2`) of every page it visits to
  `docs/final/screenshots/<part>/<nn>_<page>.png` – **these are the user-manual images for everyone.**
- `scripts/test_all.sh`: reset DB → pytest → start servers → Playwright → print a summary (numbers go into the report).

---

## E8. Final-report assembly (`docs/final/`)
- [x] `docs/final/latex/` – copy the design report's preamble (cover, TOC, page numbers, Times) and create
      `main.tex` with the final structure (`docs/implementation/ROADMAP.md` §4).
- [x] `docs/final/sections/` – one Markdown file per part (`a.md` … `e.md`); you convert them with pandoc
      (`pandoc a.md -o a.tex`) and `\input` them, so the others only write Markdown.
- [x] `scripts/table_list.py` (in `docs/final/scripts/`) – generates the **final list of tables** automatically from `db/schema.sql`
      (table name, columns, PK underlined, FKs as `→ table`) as a LaTeX longtable, so it always matches the code.
- [ ] Contribution table – each member fills their own row (features, files, endpoints, pages, tests, sections).
- [ ] Final E/R: re-export from `docs/design/er_diagram.drawio`; ask every part whether they changed a table;
      if nothing changed write "No changes after the design report".
- [ ] Your own sections (`e.md`): loyalty implementation, `trg_check_redeem` / `trg_update_tier` /
      `v_membership_status` in action, testing chapter (approach, number of tests per part, concurrency results,
      E2E scenarios), loyalty user manual (customer + company).
- [ ] Final check against the course checklist: description, contributions, final E/R, final tables (PK/FK),
      implementation details, advanced components in action, user manual for all user groups; file name
      `group_4_final_report.pdf`; AI note at the end.
