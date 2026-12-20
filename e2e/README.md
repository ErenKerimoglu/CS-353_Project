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
| `09_loyalty_pages` | loyalty pages of the customer (join, history, too many points, redeem) and the company (create a program, perks, tiers, deactivate) |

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

**macOS:** the AirPlay Receiver also listens on port 5000. Playwright takes its reply for a running back end, does not
start Flask, and every login fails. Start the back end yourself first (`cd backend && python run.py`), or use
`scripts/test_all.sh`, which does this for you.

## All tests of the project

`scripts/test_all.sh` (in the repository root; macOS / Linux) resets the database, runs pytest, starts both servers, runs these
tests and prints a summary. With `--screenshots` it also saves the loyalty images of the user manual to
`docs/final/screenshots/e/`.
