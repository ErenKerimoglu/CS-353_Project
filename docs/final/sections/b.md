<!--
Part B of the final report. For Part E: the top-level headings below belong to different chapters of the
report (contribution table, tables, implementation, advanced components, user's manual).
Image paths are relative to this file.
-->

# Contribution of Part B

| Area | Work |
|---|---|
| Features | One-way, round-trip and two-leg search, trip details, seat map, reviews, price alerts |
| SQL | `backend/app/sql/b_search.sql` (named queries), `db/seed_b.sql` (sample data) |
| API | `search.py`, `trips.py`, `reviews.py`, `alerts.py` in `backend/app/routes/`, including the price alert job |
| Pages | `/search`, `/trips/:id`, `/alerts`, `/reviews`, `/reviews/new`; the `SeatMap` component, built for reuse on the booking page |
| Tests | 106 automated tests in four files `backend/tests/test_b_*.py` |
| Report | This section and the customer manual for search, trip details, price alerts and reviews |

# Final list of tables: changes by Part B

Part B added no tables and changed none after the design report.

# Implementation details: search, trip details, reviews and price alerts

## Search with optional filters

Every search field except the cities and the date is optional. We did not build the SQL text in Python, because
joining strings is error-prone and opens the door to SQL injection. Instead, one fixed statement handles every
combination: a filter that was not filled in arrives as `NULL`, and its condition is then always true.

```sql
WHERE  v.origin_city      = :origin_city
  AND  v.destination_city = :destination_city
  AND  v.departure_time::date = :travel_date
  AND  (CAST(:transport_type AS VARCHAR) IS NULL OR v.transport_type = :transport_type)
  AND  (CAST(:max_price AS NUMERIC)      IS NULL OR v.min_price <= :max_price)
  AND  (CAST(:max_hours AS INT)          IS NULL OR v.duration <= make_interval(hours => :max_hours))
  AND  (CAST(:company_id AS INT)         IS NULL OR v.company_id = :company_id)
  AND  v.available_seats >= :passengers
ORDER  BY CASE WHEN :sort = 'price'    THEN v.min_price END,
          CASE WHEN :sort = 'duration' THEN v.duration  END,
          v.departure_time;
```

The `CAST` tells PostgreSQL the type of a parameter whose value is `NULL`. Sorting works in the same way: only the
`CASE` of the chosen order returns values, and the departure time decides between equal rows. Before the query runs,
Flask checks every parameter (for example, 1 to 9 passengers and a known sort order) and answers invalid input with
status 400.

## Round trips and two-leg journeys

Both searches join the view `v_trip_search` with itself. A round trip pairs an outbound trip with a trip in the
opposite direction that leaves after the first one has arrived:

```sql
FROM   v_trip_search o
JOIN   v_trip_search r
       ON  r.origin_city      = o.destination_city
       AND r.destination_city = o.origin_city
       AND r.departure_time   > o.arrival_time
```

A two-leg journey joins the destination city of the first leg with the origin city of the second. The connection must
last between a minimum and a maximum time (45 minutes to 6 hours by default). The legs may use different stations in
the same city, for example a bus terminal and an airport. In that case, at least 2 hours are required:

```sql
  AND  l2.departure_time >= l1.arrival_time
         + make_interval(mins => CASE WHEN l2.origin_station_id = l1.destination_station_id
                                      THEN :min_connection_min ELSE 120 END)
  AND  l2.departure_time <= l1.arrival_time + make_interval(mins => :max_connection_min)
```

With our sample data, the bus AB-105 arrives at Istanbul Esenler at 13:30. The flight at 14:30 from Istanbul Airport
is not offered because only 60 minutes remain; the flight at 16:00 is offered and marked with "Station change".

Durations and connection times are calculated in PostgreSQL by subtracting timestamps, which gives an `INTERVAL`. The
API sends them as whole minutes, and the pages display them as, for example, "5 h 30 min".

## Choosing the fare class

The Book button needs a fare class, but `available_seats` in `v_trip_search` adds up all classes. Each search
therefore also returns the cheapest class that has enough seats for the whole group:

```sql
       (SELECT fa.fare_class FROM v_fare_availability fa
        WHERE  fa.trip_id = v.trip_id AND fa.available_seats >= :passengers
        ORDER  BY fa.price LIMIT 1) AS book_class
```

If no single class has enough seats, the value is `NULL` and the page shows a short message instead of the button.

## Trip details and seat map

The trip page uses separate requests for the header, fares, seats and reviews, so a problem in one section does not
hide the others. The schedule combines the origin, the intermediate stops and the destination with `UNION ALL`; the
time of a stop is the departure time plus `minutes_from_origin`. The seat map lists all seats of the vehicle and marks
a seat as taken if an active ticket exists for it:

```sql
       EXISTS (SELECT 1 FROM ticket tk
               WHERE tk.trip_id = t.trip_id
                 AND tk.seat_vehicle_id = s.vehicle_id AND tk.seat_no = s.seat_no
                 AND tk.ticket_status IN ('reserved', 'confirmed')) AS is_taken
```

## Reviews

A customer may review a trip only after travelling on it: they need a confirmed or used ticket, and the departure must
be in the past. The API checks this before inserting the review. The database enforces the remaining rules itself, so
they hold for every program that writes to it: `UNIQUE (customer_id, trip_id)` allows one review per customer and trip,
and `CHECK (rating BETWEEN 1 AND 5)` limits the rating. Reviews hidden by an administrator are left out of both the
list and the average rating.

## Price alerts

A background job runs every minute and compares all active alerts with the trips on sale. The same statement also runs
when an alert is created, so the customer learns immediately if a suitable trip already exists. One SQL statement does
all the work:

1. It locks the active alerts with `FOR UPDATE SKIP LOCKED`.
2. A `LATERAL` join finds the cheapest matching trip for each alert.
3. It inserts the notification and the row in `alert_notification` with the matched price.
4. It deactivates the alert, so the customer is notified only once.

```sql
WITH open_alert AS MATERIALIZED (
    SELECT *
    FROM   price_alert
    WHERE  is_active AND end_date >= CURRENT_DATE
    FOR    UPDATE SKIP LOCKED
),
```

Because the alerts are locked and closed in the same statement, two runs at the same time cannot notify a customer
twice.

## Changes to the queries of the design report

| Query | Change | Reason |
|---|---|---|
| One-way search | Filter for the number of passengers; `book_class` | Groups need enough seats; the Book button needs a class |
| Round-trip search | Trip codes, companies, arrival times and fare classes | Shown in the result list and used for booking |
| Two-leg search | Company, stations, times and fare class of each leg | Shown in the result list and used for booking |
| Trip header | `trip_id`, `company_id`, `transport_type` | Needed by the page |

## Testing

Part B has 106 automated tests that run against a real PostgreSQL 16 database. They cover every endpoint, including
invalid input, missing permissions, trips without enough seats, connection times, duplicate reviews and price alerts
that must notify only once. We checked the pages by hand in a browser, at desktop and phone width.

## Problems and limitations

- **Price and seats in the result list.** "Price from" is the lowest fare of a trip even if that class is sold out, and
  "Seats left" adds up all classes. The trip page shows the exact numbers per class.
- **Past tickets in the sample data.** The trigger `trg_check_ticket` correctly refuses tickets for completed trips. To
  load past journeys with reviews, the sample data opens these trips, inserts the tickets and completes the trips
  again.
- **Two legs at most.** The search combines two trips, not three or more.
- **Cities are exact names.** Users choose cities from a list; there is no search by nearby station or distance.

# Advanced database components in action

## Views `v_trip_search` and `v_fare_availability`

The search page reads `v_trip_search`, which has one row per trip that can be booked. This view is built on
`v_fare_availability`, which counts the seats and the active tickets of each fare class. The search from Ankara to
Istanbul on 25 December 2026 shows two trips:

![Search result from Ankara to Istanbul](../screenshots/b/01_search_one_way.png)

These are the rows of `v_trip_search` behind the result:

```
 trip_code |   departure_time    | duration | transport_type | min_price | available_seats
-----------+---------------------+----------+----------------+-----------+-----------------
 AB-101    | 2026-12-25 08:00:00 | 05:30:00 | bus            |    650.00 |               4
 SK-301    | 2026-12-25 07:00:00 | 01:15:00 | aircraft       |   1400.00 |               5
```

The five seats of SK-301 come from two rows of `v_fare_availability`:

```
 trip_code | fare_class |  price  | total_seats | sold_seats | available_seats
-----------+------------+---------+-------------+------------+-----------------
 AB-101    | economy    |  650.00 |           4 |          0 |               4
 SK-301    | economy    | 1400.00 |           3 |          0 |               3
 SK-301    | business   | 3200.00 |           2 |          0 |               2
```

Neither view stores a number of free seats. It is always calculated from the tickets, so it cannot become out of date.

## A cancelled seat becomes free again (`trg_after_cancellation`)

For this example we inserted three tickets for the economy class of SK-301 directly in the database. The class is now
sold out, the seat map shows the three seats as taken, and the trip page offers the waiting list instead of a booking:

![Seat map with the economy class sold out](../screenshots/b/07_seat_map_sold_out.png)

![Fares with the economy class sold out](../screenshots/b/08_fares_waiting_list.png)

We then cancelled the ticket for seat 10B with a single `INSERT INTO cancellation`. The trigger
`trg_after_cancellation` set the status of the ticket to `cancelled`:

```
 ticket_no | seat_no | ticket_status
-----------+---------+---------------
         1 | 10A     | confirmed
         2 | 10B     | cancelled
         3 | 10C     | confirmed
```

No other statement was needed. The view counts only active tickets, so the economy class changed from 0 to 1 free seat,
and the seat map shows 10B as free again:

| SK-301, economy | `total_seats` | `sold_seats` | `available_seats` |
|---|---|---|---|
| Before the sale | 3 | 0 | 3 |
| Sold out | 3 | 3 | 0 |
| After the cancellation | 3 | 2 | 1 |

![Seat map after the cancellation of seat 10B](../screenshots/b/09_seat_map_after_cancellation.png)

## Constraint: one review per customer and trip

`UNIQUE (customer_id, trip_id)` on `review` stops a second review of the same trip, even if two requests arrive at the
same moment. The API turns the database error into the message "You have already reviewed this trip."

# User's manual: customer guide

Searching and viewing trips is possible without an account. Booking, price alerts and reviews require a customer
account.

## Search for a trip

1. Open **Search** in the menu and stay on the tab **One way**.
2. Choose **From**, **To**, the **Date** and the number of **Passengers**.
3. Click **Search**.

![One-way search](../screenshots/b/01_search_one_way.png)

Each row shows the company, stations, times, duration, the lowest price per person and the number of free seats.
**Details** opens the trip page, and **Book** starts the booking. If you are not logged in, Book first takes you to the
login page.

**Filter and sort.** You can limit the results by transportation type, highest price, longest duration and company, and
sort them by price, duration or departure time. Click **Search** again after changing a field.

![Search with filters, sorted by duration](../screenshots/b/02_search_filters.png)

The address of the page contains your search, so you can save it as a bookmark or send it to someone.

## Search for a round trip

Open the tab **Round trip** and also choose the **Return** date. Each row combines an outbound and a return trip with
the total price per person. Both trips are booked in one reservation.

![Round-trip search](../screenshots/b/03_search_round_trip.png)

## Search for a journey with a connection

Use the tab **Two-leg journey** if there is no direct trip. Under **Connection time** you choose how long the stop
between the two trips may be.

![Two-leg journey with a change of station](../screenshots/b/04_search_two_leg.png)

**Station change** means that the second trip leaves from another station in the same city. You travel between the
stations yourself; at least 2 hours are always kept free for this.

## If no trips are found

Try another date or remove some filters. The page also links to the two-leg search and to a new price alert, which is
already filled in with your search.

![No trips found](../screenshots/b/05_search_no_results.png)

## Read the trip page

![Trip page](../screenshots/b/06_trip_details.png)

- **Company:** average rating, website, vehicle and equipment.
- **Schedule:** all stops with their times. "+1" after a time means the next day.
- **Fares:** price, baggage allowance and free seats of each class. Choose the number of passengers and click
  **Book this class**. If the class does not have enough free seats, the button is called **Join waiting list**.
- **Cancellation policy:** how much you get back, depending on how early you cancel.
- **Seat map:** white seats are free, grey seats are taken. Business seats have a coloured border.
- **Reviews:** the latest reviews of the company from other customers.

A trip that has departed or was cancelled can still be opened, but not booked.

## Price alerts

A price alert notifies you when a trip is on sale at or below your price.

1. Open **Price alerts** in the menu.
2. Choose the cities, the period in which you want to travel and your highest price. The transportation type is
   optional.
3. Click **Create alert**.

![New price alert](../screenshots/b/10_alert_new.png)

The alert now appears under **My alerts** with the status Active. New trips are checked every minute.

![Price alert created](../screenshots/b/11_alert_created.png)

If a suitable trip is already on sale, you are told immediately and find the details in your notifications:

![A matching trip is already on sale](../screenshots/b/12_alert_matched.png)

Each alert notifies you once and then becomes inactive. Create a new one if you want to keep watching the route. To stop
an alert earlier, click **Deactivate** and confirm:

![Deactivate a price alert](../screenshots/b/13_alert_deactivate.png)

## Write a review

You can review each trip once, after you have travelled on it.

1. Open the reservation of a past trip and click **Rate this trip**.
2. Choose 1 to 5 stars and, if you like, write a comment of up to 1000 characters.
3. Click **Send review**.

![Write a review](../screenshots/b/14_review_new.png)

**My reviews** lists all your reviews and their status. A new review is visible to others immediately and has the status
**Pending moderation** until an administrator has checked it. **Approved** means that it was accepted; **Hidden** means
that others can no longer see it.

![My reviews](../screenshots/b/16_my_reviews.png)

## Messages and what they mean

| Message | Meaning |
|---|---|
| Choose a different city | From and To are the same city. |
| No class has 5 free seats | The trip has seats left, but not enough in one class for your group (5 is an example). Search for fewer passengers or choose another trip. |
| This trip has already departed and can no longer be booked. | Search for a later date. |
| This trip is delayed. Check the times below. | The company reported a delay; the trip can still be booked. |
| This trip was cancelled by the company. | Choose another trip. |
| You can only review a trip that you have travelled on. | You have no valid ticket for this trip, or it has not departed yet (see below). |
| You have already reviewed this trip. | Only one review per trip is possible. |

![A review before the trip is refused](../screenshots/b/15_review_not_allowed.png)
