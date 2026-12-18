<!--
Part D – transportation company operations (Volkan Toprak Yıldızeli)
Write Markdown only; the build converts it to LaTeX (see docs/final/README.md).
-->

# Implementation

## Ownership of company data

Every endpoint under `/api/company/` requires the role *company*, and the company id is always the logged-in user's
id from the session. Every statement filters by it, for example

```sql
-- @company_trip
SELECT t.trip_id, t.trip_code, ...
FROM   trip t JOIN route r ON r.route_id = t.route_id ...
WHERE  t.trip_id = :trip_id AND r.company_id = :company_id;
```

so the id of another company's route, vehicle, policy, trip or discount gives the same *404 Not found* as a missing
one: a company cannot even learn that the record exists. When a trip is created, the API first checks with
`owns_route`, `owns_vehicle` and `owns_policy` that all three referenced records belong to the company.

## Stations and routes

| Endpoint | SQL |
|---|---|
| `GET /api/stations` (public), `POST /api/company/stations` | `list_stations`, `insert_station` |
| `GET /api/company/routes`, `GET /api/company/routes/<id>` | `company_routes`, `company_route`, `route_stops` |
| `POST /api/company/routes` | `insert_route` + one `insert_route_stop` per stop, one transaction |
| `PUT /api/company/routes/<id>/stops` | `delete_route_stops` + `insert_route_stop` |

Stations are shared by all companies (a bus terminal or airport is used by many). The intermediate stops are the
many-to-many relationship set *stops_at* (`route_stop`); their `stop_order` is the position in the list the company
enters, and the API checks that the minutes from the origin increase and that no stop repeats the origin, the
destination or another stop. The `UNIQUE (route_id, stop_order)` constraint is the final check. Stops can only be
replaced while the route has no trips (409 `ROUTE_IN_USE`), because a trip's schedule is computed from them.

## Vehicles and seats

`POST /api/company/vehicles` inserts the vehicle, **exactly one** row of `bus`, `train` or `aircraft` (the disjoint,
total specialization of *vehicle*), its seats (weak entity *seat*) and its amenities (multivalued attribute) in one
transaction, so a vehicle can never exist without its subclass row – for example a duplicate plate number rolls the
whole vehicle back. The seats are generated from blocks such as *economy, rows 3–12, letters ABCD*: the seat
number is row + letter, the first and last letter of a row are window seats, with six letters the second and fifth
are middle seats, and the others are aisle seats. The page shows the same layout as a live preview before saving.

## Cancellation policies

`POST /api/company/policies` inserts the policy and its rules (weak entity *policy_rule*). The rules are sorted by
`min_hours_before` (rule 1 = earliest cancellation); `UNIQUE (policy_id, min_hours_before)` and
`CHECK (refund_percentage BETWEEN 0 AND 100)` guard them. Policies cannot be edited: past cancellations refer to
`(policy_id, rule_no)`, so changing a rule would change the meaning of refunds already paid.

## Trips and fares

| Endpoint | SQL |
|---|---|
| `GET /api/company/trips?status=upcoming\|past\|cancelled`, `GET /api/company/trips/<id>` | `company_trips`, `company_trip`, `company_trip_fares` (view `v_fare_availability`) |
| `POST /api/company/trips` | `insert_trip` + one `insert_fare` per class, one transaction |
| `PATCH /api/company/trips/<id>/fares/<class>` | `update_fare_price` |
| `POST /api/company/trips/<id>/delay` | `delay_trip` + `notify_trip_delayed` |
| `POST /api/company/trips/<id>/complete` | `complete_trip` + `use_tickets` + `complete_bookings` |
| `POST /api/company/trips/<id>/cancel` | `company_cancels_trip` (design report) + `trip_cancellation_summary` |
| `GET /api/company/trips/<id>/passengers` | `trip_manifest` |

A fare can only be created for a class the vehicle has seats of, because the free capacity of a fare is the number of
seats of that class minus the active tickets (`v_fare_availability`). Changing a price affects only new bookings;
sold tickets keep their `price_paid`. Delaying a trip sets its status to *delayed* and sends one booking notification
(`event_type = 'trip_delayed'`) per booking with an active ticket. The notification ids are drawn first so that the
notification and its subclass row are inserted in one statement:

```sql
-- @notify_trip_delayed
WITH b AS (SELECT nextval('notification_notification_id_seq') AS nid, x.*
           FROM  (SELECT DISTINCT bk.booking_id, bk.customer_id, bk.pnr_code
                  FROM booking bk JOIN ticket tk ON tk.booking_id = bk.booking_id
                  WHERE tk.trip_id = :trip_id AND tk.ticket_status IN ('reserved', 'confirmed')) x),
n AS (INSERT INTO notification (notification_id, user_id, title, message)
      SELECT nid, customer_id, 'Trip delayed', ... FROM b RETURNING notification_id)
INSERT INTO booking_notification (notification_id, booking_id, event_type)
SELECT b.nid, b.booking_id, 'trip_delayed' FROM b JOIN n ON n.notification_id = b.nid;
```

*Mark completed* is allowed only after the arrival time; it marks the tickets as *used* (which is what allows
passengers to review the trip) and completes the bookings whose tickets are all used or cancelled.

## Discounts and dashboard

Discount codes are created with `insert_discount`; the `CHECK` constraints of `discount` reject percentages above
100 and a start date after the end date. A code that has never been used is deleted; a used code is **ended**
instead (`valid_until` set to yesterday), so the bookings that used it keep their reference. The dashboard
(`company_dashboard`) shows the upcoming trips, tickets sold and ticket revenue of the last 30 days, the occupancy of
upcoming trips (from `v_fare_availability`) and the average rating without hidden reviews.

# Advanced database components

## Exclusion constraint `ex_vehicle_no_overlap`

```sql
ALTER TABLE trip ADD CONSTRAINT ex_vehicle_no_overlap
  EXCLUDE USING gist (vehicle_id WITH =, tsrange(departure_time, arrival_time) WITH &&)
  WHERE (trip_status <> 'cancelled');
```

**Operation:** a company creates (or delays) a trip with a vehicle that already runs another trip at an overlapping
time. **Effect:** the `INSERT` (or `UPDATE`) is rejected; the API answers 409 `VEHICLE_BUSY` and the page explains
it. Cancelled trips do not block the vehicle.

![Overlapping trip rejected](../screenshots/d/14_new_trip_vehicle_busy.png)

## Trigger `trg_after_trip_cancellation`

**Operation:** a company cancels a trip (`INSERT INTO trip_cancellation`, query `company_cancels_trip`).
**Effect:** the trigger sets the trip to *cancelled*, creates a full refund payment and a `cancellation` row (linked
to the trip cancellation, *caused_by*) for every active ticket, notifies every customer and closes the waiting list
of the trip.

| | before | after |
|---|---|---|
| `trip.trip_status` (RX-111) | scheduled | cancelled |
| tickets of RAIL01 | 2 × confirmed | 2 × cancelled |
| refund payments | – | 2 × 450 TRY (`RF-T…`) |
| notifications of the customer | – | *Trip cancelled* + *Ticket cancelled* |

![Cancelling a trip](../screenshots/d/18_cancel_dialog.png)
![Result](../screenshots/d/19_trip_cancelled.png)
![What the customer sees](../screenshots/d/23_customer_trip_cancelled_notification.png)

## View `v_fare_availability`

The trip list, the trip page and the dashboard read sold and free seats per fare class from this view, so the
numbers always match the tickets (no stored counter). It also decides which fare classes a new trip may have.

## Specialization of *vehicle* and weak entity *seat*

One transaction inserts the vehicle, its subclass row and its seats; the subclass primary key is also a foreign key
to `vehicle`, and the seat key is `(vehicle_id, seat_no)`.

# Limitations

- A route's stops cannot be changed once it has trips, and policies cannot be edited (a new one has to be created).
- Vehicles and routes cannot be deleted from the user interface; a vehicle is simply not used for new trips.
- Delaying a trip moves the whole trip; the times of the intermediate stops shift with the departure.
- Trips are not completed automatically at arrival; the company marks them completed.

# Company guide

The company menu has **Dashboard**, **Trips**, **Routes**, **Vehicles**, **Policies**, **Discounts** and **Loyalty**.
To publish a trip you need a route, a vehicle and a cancellation policy.

## Dashboard

Shows the upcoming trips, tickets sold and revenue of the last 30 days, the occupancy of upcoming trips, the
average rating and the next trips with their sold seats. Click a trip to open it.

![Company dashboard](../screenshots/d/01_dashboard.png)

## Routes

1. Open **Routes**. Click a route in the list to see its stops.
2. In **New route** enter a name and the distance, choose the departure and arrival stations, and add the
   intermediate stops in travel order with the minutes after departure.
3. If a station is missing, choose **The station is not in the list – add a new station**, enter its name, code,
   type and city, and choose **Add station**.
4. Choose **Create route**. *A stop must differ from the origin, the destination and the other stops* and
   *Stops must be in travel order* explain wrong stops.

![Routes](../screenshots/d/06_routes.png)
![New station](../screenshots/d/07_new_station.png)

## Vehicles

1. Open **Vehicles** and choose the type (bus, train, aircraft); the form shows the fields of that type
   (plate number and class, train code and wagons, or tail number and aircraft type).
2. Add amenities (press Enter or **Add amenity**).
3. Describe the seats as blocks: class, first and last row, and the seat letters of a row (e.g. `ABCD`). The
   preview on the right shows the seat map customers will see.
4. Choose **Add vehicle**.

![New vehicle with seat preview](../screenshots/d/10_new_vehicle_preview.png)

## Cancellation policies

Enter a name and one or more rules: *at least N hours before departure → refund % and fee*. The rule with the largest
number of hours that still fits is applied when a customer cancels; cancelling later than every rule gives no
refund. Policies cannot be edited later.

![New policy](../screenshots/d/12_new_policy.png)

## Trips

1. **Trips → New trip**: enter the trip code, choose the route, vehicle and policy, the departure and arrival, and a
   price and baggage allowance for each seat class of the vehicle.
2. **Create trip** publishes it; it appears in the customers' search at once. *This vehicle already runs another trip
   at that time* means the vehicle is busy – choose another vehicle or time.
3. The trip page shows the fares with sold seats, and the passenger list. You can:
   - change a price (**Save** next to it) – sold tickets keep their price;
   - **Delay** the trip – every booked customer is notified;
   - **Cancel trip** with a reason – every passenger is refunded in full and notified, and the waiting list closes;
   - **Mark completed** after the arrival – tickets become *used* and passengers can review the trip.

![Trip page with passengers](../screenshots/d/05_trip_detail_manifest.png)
![Delaying a trip](../screenshots/d/16_delay_dialog.png)

## Discount codes

Create a code with its type (percentage or fixed amount), value, validity dates, minimum purchase and usage limit.
**Delete** removes an unused code; a code that was already used can only be **ended**.

![Discount codes](../screenshots/d/20_discounts.png)
