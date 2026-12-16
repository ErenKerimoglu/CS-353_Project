<!--
Contribution table – every member fills ONLY their own row (keep it short; git history backs it up).
Columns: part, features, main files / endpoints, pages, tests, report sections.
-->

# Contributions

| Member | Part | Features | Main files and endpoints | Pages | Tests | Report sections |
|---|---|---|---|---|---|---|
| İsmet İnan | | | | | | |
| Eren Kerimoğlu | B | Trip search (one-way, round-trip, two-leg), trip details, seat map, reviews, price alerts | `b_search.sql`, `routes/search.py`, `routes/trips.py`, `routes/reviews.py`, `routes/alerts.py`, `db/seed_b.sql`; `/api/search*`, `/api/cities`, `/api/companies`, `/api/trips/*`, `/api/reviews*`, `/api/alerts*` | `/search`, `/trips/:id`, `/alerts`, `/reviews`, `/reviews/new`, `SeatMap` | `test_b_queries.py`, `test_b_trips.py`, `test_b_search.py`, `test_b_reviews_alerts.py` (106 tests) | Search, trip details, reviews, price alerts (implementation and customer guide) |
| Ege Ural | E | Loyalty program (additional functionality): programs, tiers and perks, joining, earning and redeeming points; system-level tests; report assembly | `e_loyalty.sql`, `routes/loyalty.py`, `services/loyalty.py`, `db/seed_e.sql`; `/api/loyalty/*`, `/api/company/loyalty/*` | `/loyalty`, `/loyalty/:no`, `/company/loyalty`, `RedeemPoints` | `test_e_loyalty.py`, `test_concurrency.py`, Playwright E2E | Loyalty, testing, report template and table list |
| Volkan Toprak Yıldızeli | | | | | | |
| Ahmet Fatih Öztürk | | | | | | |
