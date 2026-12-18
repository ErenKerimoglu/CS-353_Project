<!--
Contribution table – every member fills ONLY their own row (keep it short; git history backs it up).
Columns: part, features, main files / endpoints, pages, tests, report sections.
-->

# Contributions

| Member | Part | Features | Main files and endpoints | Pages | Tests | Report sections |
|---|---|---|---|---|---|---|
| İsmet İnan | A | Project skeleton (Docker DB, query loader, `q`/`q1`/`tx`, error translation, auth decorators, React shell, shared components, test fixtures); login and registration; account page; notifications; administrator (company approval, user suspension, administrator accounts, review moderation, dashboard and popular-routes report); work split and contracts | `db/init.sh`, `app/{db,queries,errors,auth,validation,jobs}.py`, `a_auth_admin.sql`, `routes/{auth,account,notifications,admin}.py`; `/api/auth/*`, `/api/account/*`, `/api/notifications/*`, `/api/admin/*` | `/login`, `/register`, `/register/company`, `/account`, `/notifications`, `/admin`, `/admin/companies`, `/admin/users`, `/admin/reviews`; layout, nav bar, bell | `conftest.py`, `test_a_core.py`, `test_a_auth.py`, `test_a_account.py`, `test_a_admin.py` | Architecture, database access, authentication, installation; Part A implementation, advanced components and user manual |
| Eren Kerimoğlu | | | | | | |
| Ege Ural | E | Loyalty program (additional functionality): programs, tiers and perks, joining, earning and redeeming points; system-level tests; report assembly | `e_loyalty.sql`, `routes/loyalty.py`, `services/loyalty.py`, `db/seed_e.sql`; `/api/loyalty/*`, `/api/company/loyalty/*` | `/loyalty`, `/loyalty/:no`, `/company/loyalty`, `RedeemPoints` | `test_e_loyalty.py`, `test_concurrency.py`, Playwright E2E | Loyalty, testing, report template and table list |
| Volkan Toprak Yıldızeli | | | | | | |
| Ahmet Fatih Öztürk | | | | | | |
