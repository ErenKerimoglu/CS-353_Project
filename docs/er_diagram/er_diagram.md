# E/R Diagram — MTTBMS

This file describes the E/R diagram in Mermaid `erDiagram` notation.
The canonical drawing (PDF/image) uses Chen notation (boxes, diamonds, double-borders for weak entities)
matching the `Inan_Ismet_hw2` reference style. Use this as a machine-readable reference.

```mermaid
erDiagram

    %% ── USER hierarchy ──────────────────────────────────────────
    USER {
        int     user_id         PK
        string  email
        string  password_hash
        string  phone
        date    registration_date
    }
    CUSTOMER {
        int     user_id         PK
        string  first_name
        string  last_name
        date    date_of_birth
        string  nationality
        string  gender
    }
    ADMIN {
        int     user_id         PK
        int     admin_level
        string  department
    }
    USER ||--o| CUSTOMER : "ISA"
    USER ||--o| ADMIN    : "ISA"

    %% ── TRANSPORTATION_COMPANY ──────────────────────────────────
    TRANSPORTATION_COMPANY {
        int     company_id      PK
        string  name
        string  company_type
        string  contact_email
        string  phone
        string  country
        string  license_number
    }

    %% ── ROUTE ───────────────────────────────────────────────────
    ROUTE {
        int     route_id        PK
        string  origin_city
        string  destination_city
        float   total_distance_km
    }

    %% ── VEHICLE hierarchy ────────────────────────────────────────
    VEHICLE {
        int     vehicle_id      PK
        string  model
        int     total_capacity
        int     manufacture_year
    }
    AIRCRAFT {
        int     vehicle_id      PK
        string  tail_number
        string  aircraft_type
    }
    TRAIN {
        int     vehicle_id      PK
        string  train_number
        int     wagon_count
    }
    BUS {
        int     vehicle_id      PK
        string  license_plate
        string  bus_class
    }
    VEHICLE ||--o| AIRCRAFT : "ISA"
    VEHICLE ||--o| TRAIN    : "ISA"
    VEHICLE ||--o| BUS      : "ISA"

    %% ── SEAT (weak of VEHICLE) ───────────────────────────────────
    SEAT {
        int     vehicle_id      FK
        string  seat_number
        string  fare_class
        boolean is_window
        boolean is_aisle
    }
    VEHICLE ||--|{ SEAT : "CONTAINS (identifying)"

    %% ── TRIP ─────────────────────────────────────────────────────
    TRIP {
        int      trip_id         PK
        datetime departure_datetime
        datetime arrival_datetime
        decimal  base_price
        string   status
    }
    TRANSPORTATION_COMPANY ||--|{ TRIP    : "OPERATES"
    TRIP }|--|| ROUTE                    : "FOLLOWS"
    TRIP }|--|| VEHICLE                  : "ASSIGNED_TO"

    %% ── STOP (weak of TRIP) ──────────────────────────────────────
    STOP {
        int      trip_id         FK
        int      stop_order
        string   city
        string   station_name
        string   station_code
        datetime scheduled_arrival
        datetime scheduled_departure
    }
    TRIP ||--|{ STOP : "HAS_STOP (identifying)"

    %% ── BOOKING ──────────────────────────────────────────────────
    BOOKING {
        int      booking_id      PK
        datetime booking_datetime
        decimal  total_amount
        string   status
    }
    CUSTOMER ||--|{ BOOKING : "MAKES"
    BOOKING  }|--|| TRIP    : "COVERS"

    %% ── TICKET (weak of BOOKING) ─────────────────────────────────
    TICKET {
        int     booking_id       FK
        int     ticket_seq
        string  passenger_name
        date    passenger_dob
        string  passenger_id_number
        decimal price_paid
        string  status
    }
    BOOKING ||--|{ TICKET : "INCLUDES (identifying)"
    TICKET  }o--o| SEAT   : "ASSIGNED_SEAT (optional)"

    %% ── PAYMENT ──────────────────────────────────────────────────
    PAYMENT {
        int      payment_id      PK
        decimal  amount
        string   payment_method
        datetime transaction_datetime
        string   transaction_ref
        string   status
    }
    BOOKING ||--|| PAYMENT : "PROCESSES"

    %% ── DISCOUNT ─────────────────────────────────────────────────
    DISCOUNT {
        int     discount_id      PK
        string  code
        string  name
        string  discount_type
        decimal value
        date    valid_from
        date    valid_until
        decimal min_purchase_amount
        int     usage_limit
    }
    TRANSPORTATION_COMPANY ||--o{ DISCOUNT : "OFFERS"

    %% APPLIED_TO — M:N with attribute; represented via junction
    BOOKING_DISCOUNT {
        int     booking_id       FK
        int     discount_id      FK
        decimal applied_amount
    }
    BOOKING  ||--o{ BOOKING_DISCOUNT : "APPLIED_TO"
    DISCOUNT ||--o{ BOOKING_DISCOUNT : "APPLIED_TO"

    %% ── CANCELLATION_POLICY ──────────────────────────────────────
    CANCELLATION_POLICY {
        int    policy_id         PK
        string name
        string description
    }
    TRANSPORTATION_COMPANY ||--o{ CANCELLATION_POLICY : "DEFINED_BY"

    POLICY_TIER {
        int   policy_id          FK
        int   tier_id
        int   hours_before_departure
        float refund_percentage
        decimal cancellation_fee
    }
    CANCELLATION_POLICY ||--|{ POLICY_TIER : "DEFINES_TIER (identifying)"

    %% ── REVIEW ───────────────────────────────────────────────────
    REVIEW {
        int     review_id        PK
        int     customer_id      FK
        int     trip_id          FK
        int     rating
        string  title
        string  comment
        date    review_date
        boolean is_verified
    }
    CUSTOMER ||--o{ REVIEW : "WRITES"
    TRIP     ||--o{ REVIEW : "WRITTEN_FOR"

    COMPANY_RESPONSE {
        int    review_id         FK
        int    response_id
        string response_text
        date   response_date
    }
    REVIEW ||--o| COMPANY_RESPONSE : "RESPONDS_TO (identifying)"

    %% ── LOYALTY_PROGRAM ──────────────────────────────────────────
    LOYALTY_PROGRAM {
        int     program_id       PK
        string  name
        float   points_per_currency_unit
        string  description
        boolean is_active
    }
    TRANSPORTATION_COMPANY ||--|| LOYALTY_PROGRAM : "MANAGES"

    LOYALTY_TIER {
        int    program_id        FK
        string tier_name
        int    min_points_required
        float  bonus_multiplier
        string extra_perks_description
    }
    LOYALTY_PROGRAM ||--|{ LOYALTY_TIER : "DEFINES_TIER (identifying)"

    %% ENROLLS — M:N with attributes (aggregation parent)
    ENROLLMENT {
        int    customer_id       FK
        int    program_id        FK
        date   enrollment_date
        int    current_points_balance
        string current_tier
        int    lifetime_points_earned
    }
    CUSTOMER        ||--o{ ENROLLMENT : "ENROLLS"
    LOYALTY_PROGRAM ||--o{ ENROLLMENT : "ENROLLS"

    POINT_TRANSACTION {
        int      enrollment_customer_id  FK
        int      enrollment_program_id   FK
        int      pt_id
        int      points_delta
        string   transaction_type
        datetime transaction_date
        int      reference_booking_id
        string   description
    }
    ENROLLMENT ||--o{ POINT_TRANSACTION : "RECORDS (identifying)"

    %% ── NOTIFICATION ─────────────────────────────────────────────
    NOTIFICATION {
        int      notification_id  PK
        int      customer_id      FK
        int      booking_id       FK
        string   message
        string   notification_type
        datetime sent_at
        boolean  is_read
    }
    CUSTOMER ||--o{ NOTIFICATION : "SENT_TO"
    BOOKING  ||--o{ NOTIFICATION : "REGARDING (optional)"
```

## Drawing Notes (Chen Notation — hw2 style)

- **Boxes** = entities; **double-bordered boxes** = weak entities (SEAT, STOP, TICKET, POLICY_TIER, LOYALTY_TIER, COMPANY_RESPONSE, POINT_TRANSACTION)
- **Diamonds** = relationships; **double diamonds** = identifying relationships (CONTAINS, HAS_STOP, INCLUDES, DEFINES_TIER, RESPONDS_TO)
- **Triangle (ISA)** with arrow pointing to parent for USER subtypes and VEHICLE subtypes
- **Double lines** on entity-to-relationship connectors for total participation
- **Dashed ellipses** off relationship diamonds for relationship attributes (applied_amount on APPLIED_TO; enrollment attributes on ENROLLS)
- **Dashed rectangle** around ENROLLS diamond + CUSTOMER + LOYALTY_PROGRAM for aggregation; POINT_TRANSACTION hangs off that box
