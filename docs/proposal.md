# CS-353 Project Proposal — Multi-modal Travel Ticket Booking and Management System

---

## 1.1 Problem Description

Modern travelers frequently need to combine multiple transportation modes — a bus from their city, a train to a hub, and a flight to their destination — but must currently navigate separate platforms, maintain disparate booking records, and reconcile different cancellation policies. This fragmentation wastes time and increases the risk of missed connections or lost refunds.

The **Multi-modal Travel Ticket Booking and Management System (MTTBMS)** is a unified web-based platform that allows customers to search, compare, book, and manage tickets across bus, train, and airplane services from a single interface. Transportation companies can publish and manage their own offerings, while platform administrators oversee the entire ecosystem and generate analytical reports.

**Why a database is essential:** The system must simultaneously handle millions of trip records across transport types, enforce transactional consistency during concurrent seat bookings (preventing double-booking), cross-reference routes/schedules/prices/discounts across providers, maintain auditable records of every reservation and cancellation, and serve complex ad-hoc analytical queries for administrators. A relational DBMS with ACID guarantees is the natural fit.

### Target Users and Roles

| Role | Description |
|---|---|
| **Customer** | Searches trips, books tickets, selects seats, cancels reservations, writes reviews, joins loyalty programs |
| **Transportation Company** | Airline, railway operator, or bus company; manages fleet, routes, schedules, pricing, discounts, and cancellation policies |
| **Platform Administrator** | Manages all accounts, removes content, monitors bookings, generates platform-wide reports |

---

## 1.2 System Requirements

### Functional Requirements

1. Customers can register, authenticate, and manage their profile (name, date of birth, nationality, contact info).
2. Customers can search and filter trips by transportation type, origin city, destination city, travel date, price range, duration, and company.
3. Customers can view detailed trip information: departure/arrival times, intermediate stops, vehicle info, seat map, available fare classes, and applicable discounts.
4. Customers can book tickets for a selected trip, choosing seats (where applicable), selecting passenger details, and applying discount codes.
5. Customers can view their booking history and download/view ticket details, including booking status.
6. Customers can cancel a reservation; the system automatically calculates the refund amount based on the company's cancellation policy and time remaining before departure.
7. Customers can write reviews and ratings (1–5 stars) for trips they have completed, and browse other customers' reviews before booking.
8. Transportation companies can register on the platform, manage their profiles, add/remove fleet vehicles, define routes, and publish trip schedules with pricing and seat configurations.
9. Transportation companies can define discount promotions (percentage or fixed amount, with validity dates and minimum purchase conditions) and cancellation/refund policies.
10. Transportation companies can update trip statuses (scheduled → delayed → cancelled) and view all bookings made for their trips.
11. Platform administrators can manage (activate/deactivate/delete) customer accounts and company accounts.
12. Platform administrators can remove trip listings, flag inappropriate reviews, and monitor reservations platform-wide.
13. Platform administrators can generate analytical reports: most popular routes, top-rated companies, booking trends by transport type, and revenue summaries by period.
14. *(Additional)* Customers can enroll in a transportation company's loyalty program, earn points on every booking, check their tier level, and redeem points as a discount on future bookings with the same company.
15. The system sends notifications to customers for booking confirmations, trip status changes (delays/cancellations), and promotional offers from enrolled loyalty programs.

### Non-functional Requirements

1. **Performance:** Trip search queries across millions of records must return results within 2 seconds under normal load; seat booking transactions must complete within 1 second.
2. **Security:** All passwords stored as salted hashes (bcrypt). Customer personal data access-controlled. SQL injection prevention via parameterized queries mandatory.
3. **Usability:** Responsive interface (desktop and mobile). Trip search reachable in under 3 clicks from homepage. Descriptive error messages.
4. **Data Integrity:** Referential integrity enforced at the DB level (foreign keys, ON DELETE rules). Trigger prevents double-booking a seat. Cancellation refund calculations must be atomic.
5. **Availability:** Target 99.5% uptime. Scheduled maintenance windows ≤ 1 hour/week.

---

## 1.3 System Limitations

1. No real-time GPS tracking; trip status changes are entered manually by the company.
2. No real financial transactions — payment is simulated (confirmed/pending/failed states only).
3. No multi-leg intermodal journey planning as a single itinerary; each segment must be booked separately.
4. Only scheduled trips on predefined routes — no on-demand or taxi-type services.
5. Group bookings limited to 9 passengers per booking.
6. Seat upgrades after booking are not supported; customers must cancel and rebook.
7. Loyalty points are program-specific; no cross-company point pooling.
8. All prices stored and displayed in a single currency (TRY).

---

## 1.4 E/R Diagram — Entity and Relationship Design

### Essential Entities

#### 1. USER (strong entity)
**Attributes:** `user_id` (PK), `email`, `password_hash`, `phone`, `registration_date`

ISA generalization → two disjoint subtypes:
- **CUSTOMER:** `first_name`, `last_name`, `date_of_birth`, `nationality`, `gender`
- **ADMIN:** `admin_level`, `department`

#### 2. TRANSPORTATION_COMPANY (strong entity)
**Attributes:** `company_id` (PK), `name`, `company_type` (bus/train/airline), `contact_email`, `phone`, `country`, `license_number`

#### 3. ROUTE (strong entity)
**Attributes:** `route_id` (PK), `origin_city`, `destination_city`, `total_distance_km`

#### 4. VEHICLE (strong entity)
**Attributes:** `vehicle_id` (PK), `model`, `total_capacity`, `manufacture_year`

ISA specialization → three disjoint subtypes:
- **AIRCRAFT:** `tail_number`, `aircraft_type`
- **TRAIN:** `train_number`, `wagon_count`
- **BUS:** `license_plate`, `bus_class` (standard/luxury)

#### 5. SEAT (weak entity of VEHICLE)
**Partial key:** `seat_number`
**Other attributes:** `fare_class` (economy/business/first), `is_window`, `is_aisle`
**Identifying relationship:** CONTAINS (VEHICLE — SEAT), total on SEAT, 1:N

#### 6. TRIP (strong entity)
**Attributes:** `trip_id` (PK), `departure_datetime`, `arrival_datetime`, `base_price`, `status`

Relationships:
- OPERATES (TRANSPORTATION_COMPANY → TRIP): 1:N, total on TRIP
- FOLLOWS (TRIP → ROUTE): N:1, total on TRIP
- ASSIGNED_TO (TRIP → VEHICLE): N:1

#### 7. STOP (weak entity of TRIP)
**Partial key:** `stop_order`
**Other attributes:** `city`, `station_name`, `station_code`, `scheduled_arrival`, `scheduled_departure`
**Identifying relationship:** HAS_STOP (TRIP — STOP), 1:N, total on STOP

#### 8. BOOKING (strong entity)
**Attributes:** `booking_id` (PK), `booking_datetime`, `total_amount`, `status` (pending/confirmed/cancelled)

Relationships:
- MAKES (CUSTOMER → BOOKING): 1:N, total on BOOKING
- COVERS (BOOKING → TRIP): N:1, total on BOOKING

#### 9. TICKET (weak entity of BOOKING)
**Partial key:** `ticket_seq`
**Other attributes:** `passenger_name`, `passenger_dob`, `passenger_id_number`, `price_paid`, `status`
**Identifying relationship:** INCLUDES (BOOKING — TICKET), 1:N
**Relationship:** ASSIGNED_SEAT (TICKET — SEAT): N:1, partial

#### 10. PAYMENT (strong entity)
**Attributes:** `payment_id` (PK), `amount`, `payment_method`, `transaction_datetime`, `transaction_ref`, `status`
**Relationship:** PROCESSES (BOOKING — PAYMENT): 1:1, total on PAYMENT

#### 11. DISCOUNT (strong entity)
**Attributes:** `discount_id` (PK), `code`, `name`, `discount_type`, `value`, `valid_from`, `valid_until`, `min_purchase_amount`, `usage_limit`

Relationships:
- OFFERS (TRANSPORTATION_COMPANY → DISCOUNT): 1:N
- APPLIED_TO (DISCOUNT — BOOKING): M:N, relationship attribute: `applied_amount`

#### 12. CANCELLATION_POLICY (strong entity)
**Attributes:** `policy_id` (PK), `name`, `description`
**Relationship:** DEFINED_BY (TRANSPORTATION_COMPANY → CANCELLATION_POLICY): 1:N

#### 12b. POLICY_TIER (weak entity of CANCELLATION_POLICY)
**Partial key:** `tier_id`
**Attributes:** `hours_before_departure`, `refund_percentage`, `cancellation_fee`
**Identifying relationship:** DEFINES_TIER (CANCELLATION_POLICY — POLICY_TIER), 1:N, total on TIER

#### 13. REVIEW (strong entity)
**Attributes:** `review_id` (PK), `rating` (1–5), `title`, `comment`, `review_date`, `is_verified`
**Relationship:** WRITES — ternary: CUSTOMER + TRIP + REVIEW (unique constraint on customer_id + trip_id)

#### 13b. COMPANY_RESPONSE (weak entity of REVIEW)
**Partial key:** `response_id`
**Attributes:** `response_text`, `response_date`
**Identifying relationship:** RESPONDS_TO (REVIEW — COMPANY_RESPONSE): 1:1

---

### Additional Functionality Entities — Company Loyalty Program

#### 14. LOYALTY_PROGRAM (strong entity)
**Attributes:** `program_id` (PK), `name`, `points_per_currency_unit`, `description`, `is_active`
**Relationship:** MANAGES (TRANSPORTATION_COMPANY — LOYALTY_PROGRAM): 1:1, total on PROGRAM

#### 15. LOYALTY_TIER (weak entity of LOYALTY_PROGRAM)
**Partial key:** `tier_name` (Bronze/Silver/Gold)
**Attributes:** `min_points_required`, `bonus_multiplier`, `extra_perks_description`
**Identifying relationship:** DEFINES_TIER (LOYALTY_PROGRAM — LOYALTY_TIER): 1:N

#### 16. ENROLLS (M:N relationship between CUSTOMER and LOYALTY_PROGRAM)
**Relationship attributes:** `enrollment_date`, `current_points_balance`, `current_tier`, `lifetime_points_earned`

#### 17. POINT_TRANSACTION (weak entity of ENROLLS aggregation)
**Partial key:** `pt_id`
**Attributes:** `points_delta`, `transaction_type` (earn/redeem/expire/adjustment), `transaction_date`, `reference_booking_id`, `description`

#### NOTIFICATION (strong entity)
**Attributes:** `notification_id` (PK), `message`, `notification_type`, `sent_at`, `is_read`

Relationships:
- SENT_TO (NOTIFICATION → CUSTOMER): N:1, total on NOTIFICATION
- REGARDING (NOTIFICATION → BOOKING): N:1, partial

---

### Entity Summary

| Entity | Type | Key |
|---|---|---|
| USER | Strong | user_id |
| CUSTOMER | ISA subtype of USER | user_id |
| ADMIN | ISA subtype of USER | user_id |
| TRANSPORTATION_COMPANY | Strong | company_id |
| ROUTE | Strong | route_id |
| VEHICLE | Strong | vehicle_id |
| AIRCRAFT | ISA subtype of VEHICLE | vehicle_id |
| TRAIN | ISA subtype of VEHICLE | vehicle_id |
| BUS | ISA subtype of VEHICLE | vehicle_id |
| SEAT | Weak (of VEHICLE) | vehicle_id + seat_number |
| TRIP | Strong | trip_id |
| STOP | Weak (of TRIP) | trip_id + stop_order |
| BOOKING | Strong | booking_id |
| TICKET | Weak (of BOOKING) | booking_id + ticket_seq |
| PAYMENT | Strong | payment_id |
| DISCOUNT | Strong | discount_id |
| CANCELLATION_POLICY | Strong | policy_id |
| POLICY_TIER | Weak (of CANCELLATION_POLICY) | policy_id + tier_id |
| REVIEW | Strong | review_id |
| COMPANY_RESPONSE | Weak (of REVIEW) | review_id + response_id |
| LOYALTY_PROGRAM | Strong | program_id |
| LOYALTY_TIER | Weak (of LOYALTY_PROGRAM) | program_id + tier_name |
| NOTIFICATION | Strong | notification_id |

### Key Relationships Summary

| Relationship | Entities | Cardinality | Participation |
|---|---|---|---|
| ISA (User) | USER → CUSTOMER, ADMIN | — | Disjoint, partial |
| ISA (Vehicle) | VEHICLE → AIRCRAFT, TRAIN, BUS | — | Disjoint, total |
| OPERATES | COMPANY — TRIP | 1:N | Total on TRIP |
| FOLLOWS | TRIP — ROUTE | N:1 | Total on TRIP |
| ASSIGNED_TO | TRIP — VEHICLE | N:1 | Total on TRIP |
| CONTAINS (identifying) | VEHICLE — SEAT | 1:N | Total on SEAT |
| HAS_STOP (identifying) | TRIP — STOP | 1:N | Total on STOP |
| MAKES | CUSTOMER — BOOKING | 1:N | Total on BOOKING |
| COVERS | BOOKING — TRIP | N:1 | Total on BOOKING |
| INCLUDES (identifying) | BOOKING — TICKET | 1:N | Total on TICKET |
| ASSIGNED_SEAT | TICKET — SEAT | N:1 | Partial |
| PROCESSES | BOOKING — PAYMENT | 1:1 | Total on PAYMENT |
| OFFERS | COMPANY — DISCOUNT | 1:N | Partial |
| APPLIED_TO | DISCOUNT — BOOKING | M:N | Partial |
| DEFINED_BY | COMPANY — CANCELLATION_POLICY | 1:N | Partial |
| DEFINES_TIER (identifying) | CANCELLATION_POLICY — POLICY_TIER | 1:N | Total on TIER |
| WRITES | CUSTOMER — REVIEW — TRIP | M:N:1 ternary | Partial |
| RESPONDS_TO (identifying) | REVIEW — COMPANY_RESPONSE | 1:1 | Partial |
| MANAGES | COMPANY — LOYALTY_PROGRAM | 1:1 | Total on PROGRAM |
| DEFINES_TIER (LP) | LOYALTY_PROGRAM — LOYALTY_TIER | 1:N | Total on TIER |
| ENROLLS | CUSTOMER — LOYALTY_PROGRAM | M:N + attributes | Partial |
| SENT_TO | NOTIFICATION — CUSTOMER | N:1 | Total on NOTIFICATION |
| REGARDING | NOTIFICATION — BOOKING | N:1 | Partial |
