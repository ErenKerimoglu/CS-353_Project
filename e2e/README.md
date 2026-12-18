# End-to-end tests (Playwright)

They drive the real application in a browser: React front end, Flask API and PostgreSQL together.
Every spec file first re-creates the database from `db/*.sql` (`backend/reset_db.py`), so the runs are repeatable.
**They overwrite the data of your development database `mttbms`.**

| Spec | Covers |
|---|---|
| `01_auth` | customer registration, login / logout, wrong password, company registration → admin approval → company login |
| `02_search_book` | search with filters, trip details, booking 2 passengers with `STUDENT10`, seats taken, notification |
| `03_round_two_leg` | round-trip and two-leg bookings as one reservation |
| `04_waitlist` | full fare → waiting list → cancellation → offer → booking the offered seat |
| `05_cancel` | refund preview (policy rule), cancellation, refund payment, seat released |
| `06_company` | company creates a trip (vehicle-overlap error first), customer books, company cancels → refund + notification |
| `07_loyalty` | join a program, earn points, redeem points on the next booking |
| `08_admin` | dashboard, suspend / reactivate a customer, hide a review |

## Run

Requirements: the database running (`docker compose up -d`) and the back-end requirements installed.

```bash
cd e2e
npm install
npx playwright install chromium      # once
npm test                             # starts Flask (:5000) and Vite (:5173) if they are not running
npm run report                       # HTML report with screenshots / traces of failures
```

`PYTHON=python3 npm test` if your Python command is not `python` (Windows) / `python3` (macOS, Linux).
