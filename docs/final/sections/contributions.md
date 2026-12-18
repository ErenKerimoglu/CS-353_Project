<!--
Contribution table – every member fills ONLY their own row (keep it short; git history backs it up).
Columns: part, features, main files / endpoints, pages, tests, report sections.
-->

# Contributions

| Member | Part | Features | Main files and endpoints | Pages | Tests | Report sections |
|---|---|---|---|---|---|---|
| İsmet İnan | A | Project skeleton (Docker DB, query loader, `q`/`q1`/`tx`, error translation, auth decorators, React shell, shared components, test fixtures); login and registration; account page; notifications; administrator (company approval, user suspension, administrator accounts, review moderation, dashboard and popular-routes report); work split and contracts | `db/init.sh`, `app/{db,queries,errors,auth,validation,jobs}.py`, `a_auth_admin.sql`, `routes/{auth,account,notifications,admin}.py`; `/api/auth/*`, `/api/account/*`, `/api/notifications/*`, `/api/admin/*` | `/login`, `/register`, `/register/company`, `/account`, `/notifications`, `/admin`, `/admin/companies`, `/admin/users`, `/admin/reviews`; layout, nav bar, bell | `conftest.py`, `test_a_core.py`, `test_a_auth.py`, `test_a_account.py`, `test_a_admin.py` | Architecture, database access, authentication, installation; Part A implementation, advanced components and user manual |
| Eren Kerimoğlu | B | Trip search (one-way, round-trip, two-leg), trip details, seat map, reviews, price alerts | `b_search.sql`, `routes/search.py`, `routes/trips.py`, `routes/reviews.py`, `routes/alerts.py`, `db/seed_b.sql`; `/api/search*`, `/api/cities`, `/api/companies`, `/api/trips/*`, `/api/reviews*`, `/api/alerts*` | `/search`, `/trips/:id`, `/alerts`, `/reviews`, `/reviews/new`, `SeatMap` | `test_b_queries.py`, `test_b_trips.py`, `test_b_search.py`, `test_b_reviews_alerts.py` (106 tests) | Search, trip details, reviews, price alerts (implementation and customer guide) |
| Ege Ural | E | Loyalty program (additional functionality): programs, tiers and perks, joining, earning and redeeming points; system-level tests; report assembly | `e_loyalty.sql`, `routes/loyalty.py`, `services/loyalty.py`, `db/seed_e.sql`; `/api/loyalty/*`, `/api/company/loyalty/*` | `/loyalty`, `/loyalty/:no`, `/company/loyalty`, `RedeemPoints` | `test_e_loyalty.py`, `test_concurrency.py`, Playwright E2E | Loyalty, testing, report template and table list |
| Volkan Toprak Yıldızeli | | | | | | |
| Ahmet Fatih Öztürk | | | | | | |
