# E/R Diagram — MTTBMS

```mermaid
erDiagram

    USER {
        int    user_id            PK
        string email
        string password_hash
        string phone
        date   registration_date
    }

    CUSTOMER {
        int    user_id            PK
        string first_name
        string last_name
        date   date_of_birth
        string nationality
        string gender
    }

    ADMIN {
        int    user_id            PK
        int    admin_level
        string department
    }

    USER ||--o| CUSTOMER : "ISA"
    USER ||--o| ADMIN    : "ISA"

    TRANSPORTATION_COMPANY {
        int    company_id         PK
        string name
        string company_type
        string contact_email
        string phone
        string country
        string license_number
    }

    ROUTE {
        int   route_id            PK
        string origin_city
        string destination_city
        float  total_distance_km
    }

    VEHICLE {
        int    vehicle_id         PK
        string model
        int    total_capacity
        int    manufacture_year
    }

    AIRCRAFT {
        int    vehicle_id         PK
        string tail_number
        string aircraft_type
    }

    TRAIN {
        int    vehicle_id         PK
        string train_number
        int    wagon_count
    }

    BUS {
        int    vehicle_id         PK
        string license_plate
        string bus_class
    }

    VEHICLE ||--o| AIRCRAFT : "ISA"
    VEHICLE ||--o| TRAIN    : "ISA"
    VEHICLE ||--o| BUS      : "ISA"

    SEAT {
        int     vehicle_id        FK
        string  seat_number
        string  fare_class
        boolean is_window
        boolean is_aisle
    }

    VEHICLE ||--|{ SEAT : "contains"

    TRIP {
        int      trip_id          PK
        int      company_id       FK
        int      route_id         FK
        int      vehicle_id       FK
        datetime departure_datetime
        datetime arrival_datetime
        decimal  base_price
        string   status
    }

    TRANSPORTATION_COMPANY ||--|{ TRIP : "operates"
    ROUTE                  ||--|{ TRIP : "followed_by"
    VEHICLE                ||--|{ TRIP : "assigned_to"

    STOP {
        int      trip_id          FK
        int      stop_order
        string   city
        string   station_name
        string   station_code
        datetime scheduled_arrival
        datetime scheduled_departure
    }

    TRIP ||--|{ STOP : "has"

    BOOKING {
        int      booking_id       PK
        int      customer_id      FK
        int      trip_id          FK
        datetime booking_datetime
        decimal  total_amount
        string   status
    }

    CUSTOMER ||--|{ BOOKING : "makes"
    TRIP     ||--|{ BOOKING : "booked_for"

    TICKET {
        int     booking_id        FK
        int     ticket_seq
        int     seat_vehicle_id   FK
        string  seat_number       FK
        string  passenger_name
        date    passenger_dob
        string  passenger_id_number
        decimal price_paid
        string  status
    }

    BOOKING ||--|{ TICKET : "includes"
    TICKET  }o--o| SEAT   : "assigned_to"

    PAYMENT {
        int      payment_id       PK
        int      booking_id       FK
        decimal  amount
        string   payment_method
        datetime transaction_datetime
        string   transaction_ref
        string   status
    }

    BOOKING ||--|| PAYMENT : "paid_by"

    DISCOUNT {
        int     discount_id       PK
        int     company_id        FK
        string  code
        string  name
        string  discount_type
        decimal value
        date    valid_from
        date    valid_until
        decimal min_purchase_amount
        int     usage_limit
    }

    TRANSPORTATION_COMPANY ||--o{ DISCOUNT : "offers"

    BOOKING_DISCOUNT {
        int     booking_id        FK
        int     discount_id       FK
        decimal applied_amount
    }

    BOOKING  ||--o{ BOOKING_DISCOUNT : "uses"
    DISCOUNT ||--o{ BOOKING_DISCOUNT : "applied_in"

    CANCELLATION_POLICY {
        int    policy_id          PK
        int    company_id         FK
        string name
        string description
    }

    TRANSPORTATION_COMPANY ||--o{ CANCELLATION_POLICY : "defines"

    POLICY_TIER {
        int     policy_id         FK
        int     tier_id
        int     hours_before_departure
        float   refund_percentage
        decimal cancellation_fee
    }

    CANCELLATION_POLICY ||--|{ POLICY_TIER : "has"

    REVIEW {
        int     review_id         PK
        int     customer_id       FK
        int     trip_id           FK
        int     rating
        string  title
        string  comment
        date    review_date
        boolean is_verified
    }

    CUSTOMER ||--o{ REVIEW : "writes"
    TRIP     ||--o{ REVIEW : "reviewed_in"

    COMPANY_RESPONSE {
        int    review_id          FK
        int    response_id
        string response_text
        date   response_date
    }

    REVIEW ||--o| COMPANY_RESPONSE : "has"

    LOYALTY_PROGRAM {
        int     program_id        PK
        int     company_id        FK
        string  name
        float   points_per_currency_unit
        string  description
        boolean is_active
    }

    TRANSPORTATION_COMPANY ||--|| LOYALTY_PROGRAM : "runs"

    LOYALTY_TIER {
        int    program_id         FK
        string tier_name
        int    min_points_required
        float  bonus_multiplier
        string extra_perks_description
    }

    LOYALTY_PROGRAM ||--|{ LOYALTY_TIER : "has"

    ENROLLMENT {
        int    customer_id        FK
        int    program_id         FK
        date   enrollment_date
        int    current_points_balance
        string current_tier
        int    lifetime_points_earned
    }

    CUSTOMER        ||--o{ ENROLLMENT : "enrolled_in"
    LOYALTY_PROGRAM ||--o{ ENROLLMENT : "enrolls"

    POINT_TRANSACTION {
        int      customer_id      FK
        int      program_id       FK
        int      pt_id
        int      points_delta
        string   transaction_type
        datetime transaction_date
        int      reference_booking_id
        string   description
    }

    ENROLLMENT ||--o{ POINT_TRANSACTION : "records"

    NOTIFICATION {
        int      notification_id  PK
        int      customer_id      FK
        int      booking_id       FK
        string   message
        string   notification_type
        datetime sent_at
        boolean  is_read
    }

    CUSTOMER ||--o{ NOTIFICATION : "receives"
    BOOKING  ||--o{ NOTIFICATION : "triggers"
```
