# MTTBMS – Implementation Roadmap (Group 4)

The database is already designed and tested (`db/schema.sql`, `db/advanced.sql`, `db/seed.sql`,
60+ statements in `docs/design/sql/queries.sql`). Implementation means building the API and the UI on
top of it, testing the whole system, and writing the final report.

---

## 1. Key Decisions

1. **Stack (same as the design report):** PostgreSQL 16 · Flask + psycopg 3 (raw parameterized SQL, no ORM) · React (Vite). Docker Compose for the database.
2. **`queries.sql` is the single source of truth.** The back end loads each `-- @id` block by name at startup and calls it as `q("create_booking", params)`. Code and report never drift apart.
3. **The database enforces the rules; Flask translates the errors.** Triggers and constraints already prevent double booking, vehicle overlaps, over-refunds and overselling.
   - One transaction per request: `with conn.transaction():`
   - Errors are mapped to clear HTTP 409 messages (e.g. unique violation on `ux_active_seat_per_trip` → "seat just taken"; `join_waitlist` hint → UI offers the waiting list).
4. **Authentication:** bcrypt hashes, Flask session cookie, `@role("customer" | "company" | "admin")` decorator.
5. **Scope priority**
   - **Must have:** login/registration for all roles + company approval · search with filters · trip detail & seat map · round-trip and two-leg search · booking with seat selection · waiting list · my reservations · cancellation with refund · loyalty program (additional functionality).
   - **Needed to create data:** company pages (routes, trips, fares, discounts, trip cancellation).
   - **If time permits:** price alerts, reviews & moderation, admin reports.
   - Anything written in the user manual must actually work.

---

## 2. Phases

### Phase 1 – Foundation
- Docker Compose: PostgreSQL loads `schema.sql`, `advanced.sql`, `seed.sql`
- Flask skeleton: config, connection pool, named-query loader, error mapping
- Auth endpoints: register (customer / company), login, logout, current user
- React skeleton: router, layout, navigation bar per role, login & registration pages
- **Done when:** all three roles can register, log in and log out; an admin approves a pending company.

### Phase 2 – Company & Search
- Company endpoints + pages: routes and stops, trips, fares, discount codes, cancel a trip
- Admin pages: pending companies, create admin, suspend / reactivate accounts
- Search endpoints + pages: filtered search, round-trip search, two-leg search
- **Done when:** a company creates a trip and a customer finds it in all three search modes.

### Phase 3 – Booking & Reservation Management (core topic)
- Trip detail page: schedule, fares, company info, seat map
- Booking transaction: passengers, seat selection, discount code, payment, notification
- Waiting list: join, position, offers, accept / expire
- My reservations: active / past, tickets
- Cancellation: refund preview, cancel, seat released, waitlist offer created
- **Done when:** the complete customer flow works end to end, including failure cases (full fare, seat taken).

### Phase 4 – Loyalty Program (additional functionality)
- Company: create program and tiers, program report
- Customer: browse & join programs, dashboard, point history
- Earn points after a paid booking, redeem points as payment, automatic tier upgrade
- **Done when:** points are earned and redeemed, and tiers update automatically.

### Phase 5 – Testing & Polish
- **SQL:** `run_tests.py` on a freshly built database
- **API:** pytest for every endpoint, including failure paths (full fare, taken seat, insufficient points, refund on a cancelled trip)
- **Concurrency:** two simultaneous bookings for the last seat → exactly one succeeds
- **End to end:** Playwright scenarios for the main flows (screenshots reused in the user manual)
- UI polish: empty states, error messages, loading states
- **Done when:** all tests pass on a clean database.

### Phase 6 – Final Report & Demo
- Write the final report (structure below)
- Prepare the demo: clean seed, scripted scenario, rehearsal

---

## 3. Work Split

The work is split into five **independent vertical slices** (each member writes SQL, API, pages, tests and report
sections of one feature area). Details per member:

| Part | Scope | Detail |
|---|---|---|
| – | Shared rules, interfaces, file ownership – **everyone reads this first** | [`00_CONTRACT.md`](00_CONTRACT.md) |
| A | Platform skeleton (Phase 0, merged first), authentication, account, notifications, administrator | [`PART_A_platform_auth_admin.md`](PART_A_platform_auth_admin.md) |
| B | Trip search (one-way, round-trip, two-leg), trip details, seat map, reviews, price alerts | [`PART_B_search_trips_reviews.md`](PART_B_search_trips_reviews.md) |
| C | Booking & payment, waiting list, reservations, cancellation & refund | [`PART_C_booking_reservations.md`](PART_C_booking_reservations.md) |
| D | Company operations: routes, vehicles, policies, trips, fares, discounts, trip cancellation | [`PART_D_company_operations.md`](PART_D_company_operations.md) |
| E | Loyalty program, concurrency & end-to-end tests, final-report assembly | [`PART_E_loyalty_testing.md`](PART_E_loyalty_testing.md) |

Order: A finishes **A0** (skeleton) first; meanwhile B–E write their SQL and logic against the fixed interfaces
in the contract. After A0 is merged all five parts run in parallel (Phases 1–5 happen inside each slice).
Everyone writes the report and user-manual sections of their own part.

---

## 4. Final Report Structure

1. **System description** (~1 page): purpose, user types, main flows.
2. **Contribution of each member:** table per member – features, files / endpoints, report sections, tests (backed by git history).
3. **Final E/R diagram:** diagram + "changes since the design report" table (or "no changes").
4. **Final list of tables:** one line per table, primary keys underlined, foreign keys as `→ table`; changes marked. No CREATE TABLE statements.
5. **Implementation details**
   - Architecture: React → REST/JSON → Flask → psycopg → PostgreSQL
   - Database access: connection pool, named-query loader, parameter binding (short code excerpt), transactions
   - How constraints are enforced (database + UI) and how errors reach the user
   - Authentication and roles
   - GUI construction: components and API calls
   - Testing approach and results (number of tests, concurrency test)
   - Problems and limitations (e.g. simulated payments, no real e-mail)
6. **Advanced database components in action:** for each view, trigger and constraint – which user operation fires it and its effect, with a before/after screenshot or query result
   (e.g. customer cancels → `trg_after_cancellation` → ticket cancelled, seat released, first waiting customer receives an offer).
7. **User's manual**
   - Installation & maintenance: prerequisites, `docker compose up`, reset / reseed the database, run tests, configuration, demo accounts
   - Customer, company and administrator guides: every task step by step with screenshots, possible error messages and their meaning
8. Note: AI tools assisted this report.
