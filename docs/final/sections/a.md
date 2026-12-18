<!--
Part A – platform, authentication, account, notifications, administrator (İsmet İnan)
Write Markdown only; the build converts it to LaTeX (see docs/final/README.md).
-->

# Implementation

## Project skeleton and shared infrastructure

Part A built the skeleton that every other part plugs into, so that the five parts could be developed in parallel:

- **Database start-up.** `docker-compose.yml` starts PostgreSQL 16; on the first start `db/init.sh` sets the database
  time zone to `Europe/Istanbul` (trip times are Turkish local time, so `CURRENT_DATE` and `CURRENT_TIMESTAMP` must be
  too) and loads `schema.sql`, `advanced.sql`, `seed.sql` and every `seed_<part>.sql`. `backend/reset_db.py` does the
  same without Docker; the tests use it to build a separate database `mttbms_test`.
- **Named-query loader** (`app/queries.py`) and **database helpers** `q`, `q1`, `tx` (`app/db.py`), described in
  the *Database access* section. The connection pool checks a connection before handing it to a request, so a
  database reset while the server runs does not make the next request fail.
- **Error translation** (`app/errors.py`). Every error reaches the browser as
  `{"error": {"code", "message", "hint"}}`. Errors raised by the database are translated centrally from the
  constraint name or the trigger message, so no part has to catch them itself:

| Database error | HTTP | Code shown to the page |
|---|---|---|
| unique index `ux_active_seat_per_trip` | 409 | `SEAT_TAKEN` |
| unique `app_user.email` | 409 | `EMAIL_TAKEN` |
| unique index `ux_active_waitlist_entry` | 409 | `ALREADY_WAITLISTED` |
| exclusion constraint `ex_vehicle_no_overlap` | 409 | `VEHICLE_BUSY` |
| trigger exception with `HINT = 'join_waitlist'` | 409 | `FARE_FULL` (the page offers the waiting list) |
| trigger exception "Insufficient points …" | 409 | `INSUFFICIENT_POINTS` |
| any other trigger exception | 409 | `RULE_VIOLATION` with the trigger's message |
| check / foreign-key violation | 400 | `INVALID_DATA` / `INVALID_REFERENCE` |

```python
if isinstance(e, pg.RaiseException):            # RAISE EXCEPTION inside a trigger
    if diag.message_hint == "join_waitlist":
        return 409, "FARE_FULL", diag.message_primary, "join_waitlist"
```

- **Front-end shell.** API client (`src/api/client.js`), formatting helpers, `AuthContext` with `useAuth()` and
  `<RequireRole>`, the layout with the navigation bar (built from the menu entries every part exports), the
  notification bell, and the shared components `Page`, `FormField`, `Button`, `DataTable`, `ErrorBanner`, `Notice`,
  `ConfirmDialog` and `Spinner`.
- **Test fixtures** (`tests/conftest.py`): a freshly built test database and logged-in clients for every demo account
  (`as_customer`, `as_company`, `as_admin`, …), used by the tests of all parts.

## Authentication and roles

`POST /api/auth/login` runs the design-report query `login`, which returns the bcrypt hash, the account status and
the role (from the subclass table of the `user` specialization):

```sql
-- @login
SELECT u.user_id, u.email, u.password_hash, u.account_status,
       (SELECT co.approval_status FROM company co WHERE co.user_id = u.user_id) AS company_status,
       CASE WHEN EXISTS (SELECT 1 FROM customer c WHERE c.user_id = u.user_id) THEN 'customer'
            WHEN EXISTS (SELECT 1 FROM company  c WHERE c.user_id = u.user_id) THEN 'company'
            WHEN EXISTS (SELECT 1 FROM admin    a WHERE a.user_id = u.user_id) THEN 'admin' END AS role
FROM   app_user u
WHERE  u.email = :email;
```

The password is checked with `bcrypt.checkpw`; a wrong e-mail and a wrong password give the same message.
Pending, rejected and suspended accounts are refused with their own message. After a successful login the user id,
role and display name are stored in a signed, HTTP-only session cookie. Every protected endpoint is decorated with
`@login_required` or `@role("customer" | "company" | "admin")`; the decorator also re-reads `account_status`, so a
user suspended by an administrator is signed out at the next request. User ids are always taken from the session,
never from the request.

## Registration

| Endpoint | SQL (one transaction) |
|---|---|
| `POST /api/auth/register/customer` | `insert_app_user` → `insert_customer` → `insert_user_phone` |
| `POST /api/auth/register/company` | `insert_app_user` (status `pending`) → `insert_company` (→ `insert_user_phone`) |
| `GET /api/auth/email-taken?email=` | `email_taken` (live check while the form is filled in) |

These are the design report's `register_customer` and `register_company` blocks split into single statements and
run inside one `tx()`. E-mails are stored in lower case. The server validates every field again (e-mail format,
password of at least 8 characters with a letter and a digit, date of birth in the past, phone `+` and 10–15 digits,
10-digit tax number); the database's `UNIQUE` constraints on e-mail, company name and tax number are the final check.
A customer is logged in right after registering; a company is not, because its account stays `pending` until an
administrator approves it.

## Account page

`GET/PATCH /api/account` read and change the profile (`my_profile`, `update_customer_profile`,
`update_company_profile`, `update_admin_profile`). Only fields that do not identify the account can be changed: the
e-mail, a customer's date of birth, a company's name and tax number are read-only. Phone numbers (the multivalued
attribute `{phone_number}`, table `user_phone`) are added and removed with `POST /api/account/phones` and
`DELETE /api/account/phones/<number>`; a customer must keep at least one, which is checked inside the delete
transaction. `POST /api/account/password` requires the current password.

## Notifications

Notifications are created by the triggers (`trg_after_cancellation`, `trg_after_trip_cancellation`) and by other parts
(booking confirmation, price alerts, company approval). Part A lists them: `my_notifications` joins the four subclass
tables of the `notification` specialization to return the kind (booking, cancellation, price alert, waiting list) and
the related booking or waiting-list entry, so the page can link to it. The bell in the navigation bar polls
`GET /api/notifications/unread-count` every 30 seconds and after every page change. `mark_read` only updates a row
whose `user_id` is the logged-in user.

## Administrator

| Endpoint | SQL |
|---|---|
| `GET /api/admin/stats` | `admin_stats` (counts and this month's revenue = charges − refunds) |
| `GET /api/admin/companies?status=` | `admin_companies` (`pending_companies` of the design report for the pending tab) |
| `POST /api/admin/companies/<id>/approve` | `approve_company_row` + `activate_user` + approval notification, one transaction |
| `POST /api/admin/companies/<id>/reject` | `reject_company_row` |
| `GET /api/admin/users?q=&role=&status=` | `all_users` (optional filters: `CAST(:q AS TEXT) IS NULL OR …`) |
| `POST /api/admin/users/<id>/suspend`, `/reactivate` | `suspend_account`, `activate_user` |
| `POST /api/admin/admins` | `insert_app_user` + `insert_admin` (only level-3 administrators) |
| `GET /api/admin/reviews?status=`, `POST /api/admin/reviews/<id>/moderate` | `admin_reviews`, `moderate_review` |
| `GET /api/admin/reports/popular-routes` | `report_popular_routes` on the view `v_popular_routes` |

An administrator cannot suspend their own account, and only level-3 administrators can create administrators or
change the status of other administrators. Suspending keeps all data (no rows are deleted); the user simply cannot
sign in until reactivated.

# Advanced database components

## CHECK constraint on company approval

`company` has `CHECK ((approval_status = 'pending') = (approved_by IS NULL))`: a decided company always records the
administrator who decided (relationship set *approves*), and a pending one never does. Approving or rejecting
therefore always writes `approval_status`, `approved_by` and `approval_date` in the same statement:

```sql
-- @approve_company_row
UPDATE company
SET    approval_status = 'approved', approved_by = :admin_id, approval_date = CURRENT_DATE
WHERE  user_id = :company_id AND approval_status = 'pending'
RETURNING user_id, company_name;
```

| | `approval_status` | `approved_by` | `approval_date` | `app_user.account_status` |
|---|---|---|---|---|
| after registration | pending | NULL | NULL | pending |
| after approval | approved | 1 (Ayse Kaya) | today | active |

![A pending company is approved](../screenshots/a/14_admin_approve_dialog.png)

## Review moderation and the company rating

`review` has `CHECK ((moderated_by IS NULL) = (moderation_action IS NULL))`. Hiding a review sets
`moderation_action = 'hidden'`; the company rating on the trip page (query `trip_header`) excludes hidden reviews
(`moderation_action IS DISTINCT FROM 'hidden'`), so moderation changes the rating customers see at once.

![Hidden reviews](../screenshots/a/21_admin_reviews_hidden.png)

## View `v_popular_routes`

The administrator dashboard shows the ten routes with the most tickets sold. The view counts tickets, not bookings,
so a round-trip booking is counted once for each of its two routes, and cancelled tickets are excluded.

![Administrator dashboard](../screenshots/a/12_admin_dashboard.png)

## Notification specialization

The disjoint, total specialization of `notification` into booking, cancellation, alert and waiting-list
notifications is read back with one query that left-joins the four subclass tables; the subclass that has a row
decides the kind shown on the page.

# Limitations

- Notifications are only shown inside the application; no e-mail or SMS is sent, and the bell is refreshed by polling
  (every 30 s), not pushed.
- There is no "forgot password" flow and no e-mail verification; administrators can suspend a misused account.
- A suspended company's existing trips stay searchable; the administrator is expected to coordinate trip
  cancellations with the company.
- Sessions are signed cookies valid for 12 hours; there is no "sign out on all devices".

# Customer guide

## Creating an account

1. Open the application and choose **Register as a customer** below the sign-in form.
2. Fill in your name, date of birth, phone number (with the country code, e.g. `+905321112233`), e-mail and a password
   with at least 8 characters, including a letter and a digit.
3. Choose **Create account**. You are signed in and taken to the trip search.

![Customer registration](../screenshots/a/05_register_customer_filled.png)

Messages you may see: *An account with this e-mail already exists* (shown as soon as you leave the e-mail field –
sign in instead), *At least 8 characters* / *Use at least one letter and one digit* (choose a stronger password),
*The passwords do not match*.

![E-mail already used](../screenshots/a/03_register_email_taken.png)

## Signing in and out

Enter your e-mail and password on the sign-in page. *E-mail or password is wrong* means one of them is wrong (for
security the page does not say which). *Your account has been suspended* means an administrator has suspended the
account. **Log out** is at the right of the navigation bar.

![Wrong password](../screenshots/a/02_login_wrong_password.png)

## Your account

Click your name in the navigation bar. You can change your name, gender and nationality, add or remove phone numbers
(at least one must remain) and change your password (you need the current one).

![Account page](../screenshots/a/08_account_phone_password.png)

## Notifications

The bell in the navigation bar shows how many unread notifications you have. Click it to see them: booking
confirmations, cancellations and refunds, waiting-list offers (answer before the deadline shown) and price alerts.
Click a notification to mark it as read, or use the link in it to open the reservation, the waiting list or your
price alerts. **Mark all as read** clears the counter; **Unread only** hides read ones.

![Notifications](../screenshots/a/24_customer_notifications.png)

# Company guide

## Registering your company

1. Choose **Register a company** below the sign-in form.
2. Enter the company name, the 10-digit tax number, the address, a website and phone number (optional), the business
   e-mail and a password.
3. Choose **Submit for approval**. Your account is created but stays *pending*: signing in shows *Your company account
   is waiting for administrator approval* until an administrator approves it. If the registration is rejected,
   signing in shows *The registration of this company was rejected*.

![Company registration](../screenshots/a/09_register_company.png)
![Waiting for approval](../screenshots/a/11_login_pending_company.png)

After the approval you receive a notification and can sign in. The company name and tax number cannot be changed on
the account page; the address, website and phone numbers can.

![Approval notification](../screenshots/a/23_company_notifications.png)

# Administrator guide

Administrator accounts are created by a level-3 administrator (the demo account `admin@mttbms.com`); there is no
public registration for administrators. The menu has **Dashboard**, **Companies**, **Users** and **Reviews**.

## Dashboard

Shows the companies waiting for approval and the reviews waiting for moderation (click a card to open the list), the
number of customers, approved companies, suspended accounts and upcoming trips, this month's bookings and revenue
(charges minus refunds), and the ten most popular routes.

## Approving companies

**Companies → Waiting for approval** lists new registrations. **Approve** activates the account and notifies the
company; **Reject** refuses it permanently. Both ask for confirmation. The *Approved* and *Rejected* tabs show who
decided and when.

![Pending companies](../screenshots/a/13_admin_companies_pending.png)

## Managing users

**Users** lists all accounts with their role and status. Search by name or e-mail and filter by role and status.
**Suspend** signs the user out immediately and blocks signing in (no data is deleted); **Reactivate** lets them sign
in again. You cannot suspend yourself, and only level-3 administrators can suspend other administrators.

![Suspending a user](../screenshots/a/17_admin_suspend_dialog.png)

At the bottom of the page a level-3 administrator can **create an administrator** with an initial password and a
level (1 – moderator, 2 – operations, 3 – full access). Only level 3 can create administrators.

![User accounts](../screenshots/a/19_admin_users.png)

## Moderating reviews

**Reviews → To moderate** lists new reviews with their rating, comment, trip and company. **Approve** keeps a review
visible; **Hide** removes it from the trip pages and from the company's rating. Decisions can be changed later from the
*Approved* and *Hidden* tabs (**Show again** / **Hide**).

![Review queue](../screenshots/a/20_admin_reviews_queue.png)
