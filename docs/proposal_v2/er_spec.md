# MTTBMS — Conceptual Design Spec (Proposal v2, Group 4)

Notation: Silberschatz 7th ed., Ch. 6 (the notation used in class).
`_x` = primary key (solid underline) · `~x` = discriminator of weak entity (dashed underline) ·
indented = composite sub-attribute · `{x}` = multivalued · `x()` = derived.
**No foreign-key attributes inside entities** (slide 6.42) — every link is a relationship set.

---

## 1. Entity sets

### Users (ISA, disjoint, total)
| Entity | Attributes |
|---|---|
| USER | _user_id, email, password_hash, {phone_number}, registration_date, account_status |
| CUSTOMER ⊂ USER | name(first_name, last_name), date_of_birth, age(), gender, nationality |
| COMPANY ⊂ USER | company_name, tax_number, address(street, city, country), website, approval_status |
| ADMIN ⊂ USER | name(first_name, last_name), admin_level |

A transportation company is a **user account** (it logs in to manage its offerings), hence COMPANY is a subclass of USER.

### Network & fleet
| Entity | Type | Attributes |
|---|---|---|
| STATION | strong | _station_id, station_name, station_code, station_type (bus terminal / train station / airport), location(city, country) |
| ROUTE | strong | _route_id, route_name, distance_km |
| VEHICLE | strong | _vehicle_id, model, manufacture_year, {amenity}, capacity() |
| BUS ⊂ VEHICLE | ISA (disjoint, total) | plate_number, bus_class |
| TRAIN ⊂ VEHICLE | ISA | train_code, wagon_count |
| AIRCRAFT ⊂ VEHICLE | ISA | tail_number, aircraft_type |
| SEAT | **weak** (owner VEHICLE) | ~seat_no, seat_class, seat_position |

### Trips & sales
| Entity | Type | Attributes |
|---|---|---|
| TRIP | strong | _trip_id, trip_code, departure_time, arrival_time, duration(), trip_status |
| FARE | **weak** (owner TRIP) | ~fare_class, price, baggage_allowance |
| BOOKING | strong | _booking_id, pnr_code, booking_time, booking_status, total_price() |
| TICKET | **weak** (owner BOOKING) | ~ticket_no, passenger_name(first_name, last_name), passenger_birth_date, passenger_type, price_paid, ticket_status |
| PAYMENT | strong | _payment_id, amount, payment_method, payment_time, payment_status, transaction_ref |
| CANCELLATION | strong | _cancellation_id, cancel_time, reason, refund_amount |
| CANCELLATION_POLICY | strong | _policy_id, policy_name, description |
| POLICY_RULE | **weak** (owner CANCELLATION_POLICY) | ~rule_no, min_hours_before, refund_percentage, cancellation_fee |
| DISCOUNT | strong | _discount_id, code, discount_type, discount_value, validity(valid_from, valid_until), min_purchase, usage_limit |
| REVIEW | strong | _review_id, rating, comment, review_date, company_reply |
| NOTIFICATION | strong | _notification_id, title, message, notification_type, created_at, is_read |

REVIEW is linked to CUSTOMER and TRIP by two **binary** relationships (writes, rates) — the binary form of a ternary relationship from ch6, slide 6.71.

### ★ Additional functionality A (declared) — Company Loyalty Program
| Entity | Type | Attributes |
|---|---|---|
| LOYALTY_PROGRAM | strong | _program_id, program_name, points_per_try, point_value, is_active |
| LOYALTY_TIER | **weak** (owner LOYALTY_PROGRAM) | ~tier_name, min_points, bonus_multiplier, {perk} |
| MEMBERSHIP | strong | _membership_no, enrollment_date, points_balance() |
| POINT_TRANSACTION | **weak** (owner MEMBERSHIP) | ~transaction_no, points, transaction_type (earn/redeem/expire), transaction_time |

A customer's enrollment in a program is modelled as the entity set MEMBERSHIP (ch6, slide 6.69 "Entities vs.
Relationship sets" — the *registration* pattern), because the enrollment itself has a current tier and a history of
point transactions. This replaces the earlier aggregation.

### ☆ Additional functionality B — Seat Waitlist
*waitlists* — M:N relationship CUSTOMER–FARE with attributes joined_at, requested_seats, waitlist_status. When a ticket of that fare class is cancelled, the first waiting customer is notified.

### ☆ Additional functionality C — Price Alert
| PRICE_ALERT | strong | _alert_id, origin_city, destination_city, travel_window(start_date, end_date), transport_type, max_price, is_active |
A NOTIFICATION is produced when a new/discounted trip matches an active alert.

---

## 2. Relationship sets
"→ X" = arrow to X (X is the *one* side). "total(X)" = double line on X.

| Relationship | Entities | Cardinality | Participation | Attributes |
|---|---|---|---|---|
| ISA (user) | USER ⇐ CUSTOMER, COMPANY, ADMIN | — | disjoint, **total** | |
| ISA (vehicle) | VEHICLE ⇐ BUS, TRAIN, AIRCRAFT | — | disjoint, **total** | |
| approves | COMPANY — ADMIN | many-to-one → ADMIN | partial | approval_date |
| receives | NOTIFICATION — USER | many-to-one → USER | total(NOTIFICATION) | |
| about | NOTIFICATION — BOOKING | many-to-one → BOOKING | partial | |
| defines | ROUTE — COMPANY | many-to-one → COMPANY | total(ROUTE) | |
| departs_from | ROUTE — STATION | many-to-one → STATION | total(ROUTE) | |
| arrives_at | ROUTE — STATION | many-to-one → STATION | total(ROUTE) | |
| stops_at | ROUTE — STATION | many-to-many | partial | stop_order, minutes_from_origin |
| owns | VEHICLE — COMPANY | many-to-one → COMPANY | total(VEHICLE) | |
| has_seat ◇◇ | SEAT — VEHICLE | many-to-one → VEHICLE | total(SEAT) | |
| follows | TRIP — ROUTE | many-to-one → ROUTE | total(TRIP) | |
| operated_with | TRIP — VEHICLE | many-to-one → VEHICLE | total(TRIP) | |
| governed_by | TRIP — CANCELLATION_POLICY | many-to-one → POLICY | total(TRIP) | |
| trip_fare ◇◇ | FARE — TRIP | many-to-one → TRIP | total(FARE) | |
| makes | BOOKING — CUSTOMER | many-to-one → CUSTOMER | total(BOOKING) | |
| contains ◇◇ | TICKET — BOOKING | many-to-one → BOOKING | total(TICKET) | |
| priced_at | TICKET — FARE | many-to-one → FARE | total(TICKET) | |
| seated_in | TICKET — SEAT | many-to-one → SEAT | partial | |
| pays | PAYMENT — BOOKING | many-to-one → BOOKING | total(PAYMENT) | |
| cancels | CANCELLATION — TICKET | **one-to-one**, shown with limits 1..1 / 0..1 | total(CANCELLATION) | |
| requested_by | CANCELLATION — USER | many-to-one → USER | total(CANCELLATION) | |
| refund_rule | CANCELLATION — POLICY_RULE | many-to-one → POLICY_RULE | partial | |
| sets_policy | CANCELLATION_POLICY — COMPANY | many-to-one → COMPANY | total(POLICY) | |
| policy_rule ◇◇ | POLICY_RULE — CANCELLATION_POLICY | many-to-one → POLICY | total(RULE) | |
| offers | DISCOUNT — COMPANY | many-to-one → COMPANY | total(DISCOUNT) | |
| uses_discount | BOOKING — DISCOUNT | many-to-one → DISCOUNT | partial | discount_amount |
| writes | REVIEW — CUSTOMER | many-to-one → CUSTOMER | total(REVIEW) | |
| rates | REVIEW — TRIP | many-to-one → TRIP | total(REVIEW) | |
| moderates | REVIEW — ADMIN | many-to-one → ADMIN | partial | action, moderated_at |
| ★ runs | LOYALTY_PROGRAM — COMPANY | many-to-one → COMPANY | total(PROGRAM) | |
| ★ has_tier ◇◇ | LOYALTY_TIER — LOYALTY_PROGRAM | many-to-one → PROGRAM | total(TIER) | |
| ★ member_of | MEMBERSHIP — CUSTOMER | many-to-one → CUSTOMER | total(MEMBERSHIP) | |
| ★ in_program | MEMBERSHIP — LOYALTY_PROGRAM | many-to-one → PROGRAM | total(MEMBERSHIP) | |
| ★ at_tier | MEMBERSHIP — LOYALTY_TIER | many-to-one → TIER | total(MEMBERSHIP) | |
| ★ records ◇◇ | POINT_TRANSACTION — MEMBERSHIP | many-to-one → MEMBERSHIP | total(POINT_TX) | |
| ★ earned_from | POINT_TRANSACTION — BOOKING | many-to-one → BOOKING | partial | |
| ☆ waitlists | CUSTOMER — FARE | many-to-many | partial | joined_at, requested_seats, waitlist_status |
| ☆ sets_alert | PRICE_ALERT — CUSTOMER | many-to-one → CUSTOMER | total(ALERT) | |

## 3. Class-concept coverage checklist
- Strong entities ✔ · **Weak entities (6)**: SEAT, FARE, TICKET, POLICY_RULE, LOYALTY_TIER, POINT_TRANSACTION ✔
- **ISA ×2** (disjoint, total) ✔ · All relationship sets are **binary** (no ternary, no aggregation) ✔
- Entity-instead-of-relationship pattern (slide 6.69): MEMBERSHIP, BOOKING ✔
- Relationship attributes ✔ · Composite / multivalued / derived attributes ✔ · Cardinality limits (l..h) on cancels ✔
- Two relationships between the same pair (ROUTE–STATION: departs_from, arrives_at, stops_at) ✔

## 4. Constraints noted for the design stage (not drawable in E/R)
- A seat can be held by at most one *active* ticket per trip (trigger / unique index).
- The vehicle of a trip and the route of a trip must belong to the same company.
- A customer may review a trip only after holding a used ticket on it; at most one review per (customer, trip).
- A booking's tickets are all bought by the same customer; a ticket's seat must belong to the trip's vehicle.
- at_tier must point to a tier of the same loyalty program as in_program; a customer has at most one membership per program.
- waitlists: one entry per (customer, fare) pair; its status is updated in place.

## 5. Requirement ↔ E/R traceability (summary)
Search/filter trips → TRIP, ROUTE, STATION, FARE, VEHICLE ISA, COMPANY · Booking & seat selection → BOOKING, TICKET, FARE, SEAT ·
Cancel/refund → CANCELLATION, CANCELLATION_POLICY, POLICY_RULE · Discounts → DISCOUNT, offers, uses_discount ·
Company management → defines, owns, follows, operated_with, sets_policy, offers · Admin → approves, moderates, account_status, reports (queries) ·
Reviews → REVIEW, writes, rates · Notifications → NOTIFICATION · Loyalty ★ → LOYALTY_PROGRAM, LOYALTY_TIER, MEMBERSHIP, POINT_TRANSACTION · Waitlist ☆ · Price alert ☆
