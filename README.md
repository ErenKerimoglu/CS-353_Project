# MTTBMS – Multi-modal Travel Ticket Booking and Management System

CS 353 Database Systems – Fall 2026 – Group 4
İsmet İnan · Eren Kerimoğlu · Ege Ural · Volkan Toprak Yıldızeli · Ahmet Fatih Öztürk

One web application to search, compare, book and manage **bus, train and flight** tickets.
Customers book and manage trips, transportation companies publish routes, trips and prices, administrators
approve companies and oversee the platform. Additional functionality: a company **loyalty program**.

| Layer | Technology |
|---|---|
| Database | PostgreSQL 16 (views, triggers, constraints in `db/`) |
| Back end | Python 3.12 · Flask · psycopg 3 (raw parameterized SQL, no ORM) |
| Front end | React 18 · Vite |

---

## Quick start

Requirements: Docker (or a local PostgreSQL 16), Python 3.12+, Node.js 20+.

```bash
# 1) database  (loads db/schema.sql, advanced.sql, seed.sql, seed_*.sql on the first start)
docker compose up -d

# 2) back end   -> http://localhost:5000/api/health
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                     # Windows: copy .env.example .env
python run.py

# 3) front end  -> http://localhost:5173
cd frontend
npm install
npm run dev
```

**Without Docker:** create a user `mttbms` (password `mttbms`, with CREATEDB) in your PostgreSQL and run
`python reset_db.py` in `backend/` – it creates the database and loads all scripts.

### Demo accounts (password `Demo1234!`)

| E-mail | Role |
|---|---|
| admin@mttbms.com | Administrator |
| ops@anadolubus.com | Company – Anadolu Bus |
| ops@skyline.com | Company – Skyline Air |
| ops@railexpress.com | Company – Rail Express (train) |
| info@egeexpress.com | Company – Ege Express, waiting for approval |
| jane@example.com · ali@example.com · zeynep@example.com | Customers |

### Reset the data
```bash
docker compose down -v && docker compose up -d     # Docker
python backend/reset_db.py                          # local PostgreSQL
```

### Tests
```bash
cd backend && pytest        # uses a separate database mttbms_test (dropped and re-created on every run)
```

---

## Repository layout

```
db/                  schema.sql · advanced.sql (views, triggers, constraints) · seed.sql · seed_<part>.sql · init.sh
backend/
  app/               Flask app: db.py (q, q1, tx) · auth.py · errors.py · validation.py · jobs.py
  app/sql/           named SQL queries, one file per part
  app/routes/        API endpoints (blueprints)
  app/services/      loyalty service
  tests/             pytest
frontend/src/
  api/ auth/ components/    shared code (Part A)
  parts/a … parts/e/        pages of each part
docs/
  proposal_v2/ design/      earlier reports
  implementation/           roadmap, contract, per-part task lists, INTERFACES.md
```

Team workflow: read `docs/implementation/00_CONTRACT.md` and `docs/implementation/INTERFACES.md`,
then your own `PART_<X>_*.md`.
