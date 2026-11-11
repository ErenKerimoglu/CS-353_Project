-- =====================================================================
-- MTTBMS -- relational schema (PostgreSQL 16)
-- Derived from the revised E/R diagram of the design report.
-- =====================================================================

-- ---------------------------------------------------------------- users
CREATE TABLE app_user (
    user_id           SERIAL       PRIMARY KEY,
    email             VARCHAR(120) NOT NULL UNIQUE,
    password_hash     VARCHAR(255) NOT NULL,
    registration_date TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    account_status    VARCHAR(10)  NOT NULL DEFAULT 'active'
                      CHECK (account_status IN ('active', 'pending', 'suspended')),
    CHECK (email LIKE '%_@_%._%')
);

CREATE TABLE user_phone (                       -- multivalued attribute {phone_number}
    user_id      INT         REFERENCES app_user(user_id) ON DELETE CASCADE,
    phone_number VARCHAR(20),
    PRIMARY KEY (user_id, phone_number)
);

CREATE TABLE customer (
    user_id       INT          PRIMARY KEY REFERENCES app_user(user_id) ON DELETE CASCADE,
    first_name    VARCHAR(60)  NOT NULL,
    last_name     VARCHAR(60)  NOT NULL,
    date_of_birth DATE         NOT NULL,
    gender        VARCHAR(10)  CHECK (gender IN ('female', 'male', 'other')),
    nationality   VARCHAR(60)
);

CREATE TABLE admin (
    user_id     INT         PRIMARY KEY REFERENCES app_user(user_id) ON DELETE CASCADE,
    first_name  VARCHAR(60) NOT NULL,
    last_name   VARCHAR(60) NOT NULL,
    admin_level SMALLINT    NOT NULL DEFAULT 1 CHECK (admin_level BETWEEN 1 AND 3)
);

CREATE TABLE company (
    user_id         INT          PRIMARY KEY REFERENCES app_user(user_id) ON DELETE CASCADE,
    company_name    VARCHAR(120) NOT NULL UNIQUE,
    tax_number      VARCHAR(20)  NOT NULL UNIQUE,
    street          VARCHAR(120),
    city            VARCHAR(60)  NOT NULL,
    country         VARCHAR(60)  NOT NULL,
    website         VARCHAR(120),
    approval_status VARCHAR(10)  NOT NULL DEFAULT 'pending'
                    CHECK (approval_status IN ('pending', 'approved', 'rejected')),
    approved_by     INT          REFERENCES admin(user_id),        -- approves
    approval_date   DATE,                                         -- approves.approval_date
    CHECK ((approval_status = 'pending') = (approved_by IS NULL))
);

-- ---------------------------------------------------------------- network
CREATE TABLE station (
    station_id   SERIAL      PRIMARY KEY,
    station_name VARCHAR(120) NOT NULL,
    station_code VARCHAR(10)  NOT NULL UNIQUE,
    station_type VARCHAR(15)  NOT NULL
                 CHECK (station_type IN ('bus_terminal', 'train_station', 'airport')),
    city         VARCHAR(60)  NOT NULL,
    country      VARCHAR(60)  NOT NULL
);

CREATE TABLE route (
    route_id               SERIAL       PRIMARY KEY,
    company_id             INT          NOT NULL REFERENCES company(user_id),   -- defines
    origin_station_id      INT          NOT NULL REFERENCES station(station_id), -- departs_from
    destination_station_id INT          NOT NULL REFERENCES station(station_id), -- arrives_at
    route_name             VARCHAR(120) NOT NULL,
    distance_km            NUMERIC(7,1) CHECK (distance_km > 0),
    CHECK (origin_station_id <> destination_station_id)
);

CREATE TABLE route_stop (                       -- stops_at (many-to-many)
    route_id            INT      REFERENCES route(route_id) ON DELETE CASCADE,
    station_id          INT      REFERENCES station(station_id),
    stop_order          SMALLINT NOT NULL CHECK (stop_order > 0),
    minutes_from_origin INT      NOT NULL CHECK (minutes_from_origin > 0),
    PRIMARY KEY (route_id, station_id),
    UNIQUE (route_id, stop_order)
);

-- ---------------------------------------------------------------- fleet
CREATE TABLE vehicle (
    vehicle_id       SERIAL      PRIMARY KEY,
    company_id       INT         NOT NULL REFERENCES company(user_id),        -- owns
    model            VARCHAR(80) NOT NULL,
    manufacture_year SMALLINT    CHECK (manufacture_year BETWEEN 1950 AND 2100)
);

CREATE TABLE vehicle_amenity (                  -- multivalued attribute {amenity}
    vehicle_id INT         REFERENCES vehicle(vehicle_id) ON DELETE CASCADE,
    amenity    VARCHAR(40),
    PRIMARY KEY (vehicle_id, amenity)
);

CREATE TABLE bus (
    vehicle_id   INT         PRIMARY KEY REFERENCES vehicle(vehicle_id) ON DELETE CASCADE,
    plate_number VARCHAR(15) NOT NULL UNIQUE,
    bus_class    VARCHAR(10) NOT NULL CHECK (bus_class IN ('standard', 'premium'))
);

CREATE TABLE train (
    vehicle_id  INT         PRIMARY KEY REFERENCES vehicle(vehicle_id) ON DELETE CASCADE,
    train_code  VARCHAR(15) NOT NULL UNIQUE,
    wagon_count SMALLINT    NOT NULL CHECK (wagon_count > 0)
);

CREATE TABLE aircraft (
    vehicle_id    INT         PRIMARY KEY REFERENCES vehicle(vehicle_id) ON DELETE CASCADE,
    tail_number   VARCHAR(15) NOT NULL UNIQUE,
    aircraft_type VARCHAR(40) NOT NULL
);

CREATE TABLE seat (                             -- weak entity, owner vehicle (has_seat)
    vehicle_id    INT         REFERENCES vehicle(vehicle_id) ON DELETE CASCADE,
    seat_no       VARCHAR(6),
    seat_class    VARCHAR(10) NOT NULL CHECK (seat_class IN ('economy', 'business', 'first')),
    seat_position VARCHAR(10) NOT NULL CHECK (seat_position IN ('window', 'aisle', 'middle')),
    PRIMARY KEY (vehicle_id, seat_no)
);

-- ---------------------------------------------------------------- policies
CREATE TABLE cancellation_policy (
    policy_id   SERIAL       PRIMARY KEY,
    company_id  INT          NOT NULL REFERENCES company(user_id),            -- sets_policy
    policy_name VARCHAR(120) NOT NULL,
    description TEXT
);

CREATE TABLE policy_rule (                      -- weak entity, owner cancellation_policy
    policy_id         INT          REFERENCES cancellation_policy(policy_id) ON DELETE CASCADE,
    rule_no           SMALLINT,
    min_hours_before  INT          NOT NULL CHECK (min_hours_before >= 0),
    refund_percentage NUMERIC(5,2) NOT NULL CHECK (refund_percentage BETWEEN 0 AND 100),
    cancellation_fee  NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (cancellation_fee >= 0),
    PRIMARY KEY (policy_id, rule_no),
    UNIQUE (policy_id, min_hours_before)
);

-- ---------------------------------------------------------------- trips
CREATE TABLE trip (
    trip_id        SERIAL      PRIMARY KEY,
    trip_code      VARCHAR(20) NOT NULL,
    route_id       INT         NOT NULL REFERENCES route(route_id),            -- follows
    vehicle_id     INT         NOT NULL REFERENCES vehicle(vehicle_id),        -- operated_with
    policy_id      INT         NOT NULL REFERENCES cancellation_policy(policy_id), -- governed_by
    departure_time TIMESTAMP   NOT NULL,
    arrival_time   TIMESTAMP   NOT NULL,
    trip_status    VARCHAR(10) NOT NULL DEFAULT 'scheduled'
                   CHECK (trip_status IN ('scheduled', 'delayed', 'cancelled', 'completed')),
    UNIQUE (trip_code, departure_time),
    CHECK (arrival_time > departure_time)
);

CREATE TABLE fare (                             -- weak entity, owner trip (trip_fare)
    trip_id           INT           REFERENCES trip(trip_id) ON DELETE CASCADE,
    fare_class        VARCHAR(10)   CHECK (fare_class IN ('economy', 'business', 'first')),
    price             NUMERIC(10,2) NOT NULL CHECK (price > 0),
    baggage_allowance SMALLINT      NOT NULL DEFAULT 0 CHECK (baggage_allowance >= 0),
    PRIMARY KEY (trip_id, fare_class)
);

-- ---------------------------------------------------------------- bookings
CREATE TABLE discount (
    discount_id    SERIAL        PRIMARY KEY,
    company_id     INT           NOT NULL REFERENCES company(user_id),          -- offers
    code           VARCHAR(30)   NOT NULL UNIQUE,
    discount_type  VARCHAR(10)   NOT NULL CHECK (discount_type IN ('percent', 'fixed')),
    discount_value NUMERIC(10,2) NOT NULL CHECK (discount_value > 0),
    valid_from     DATE          NOT NULL,
    valid_until    DATE          NOT NULL,
    min_purchase   NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (min_purchase >= 0),
    usage_limit    INT           CHECK (usage_limit > 0),
    CHECK (valid_from <= valid_until),
    CHECK (discount_type <> 'percent' OR discount_value <= 100)
);

CREATE TABLE booking (
    booking_id      SERIAL        PRIMARY KEY,
    customer_id     INT           NOT NULL REFERENCES customer(user_id),        -- makes
    discount_id     INT           REFERENCES discount(discount_id),             -- uses_discount
    discount_amount NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    pnr_code        CHAR(6)       NOT NULL UNIQUE,
    booking_time    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    booking_status  VARCHAR(10)   NOT NULL DEFAULT 'pending'
                    CHECK (booking_status IN ('pending', 'confirmed', 'cancelled', 'completed')),
    trip_type       VARCHAR(10)   NOT NULL DEFAULT 'one_way'
                    CHECK (trip_type IN ('one_way', 'round_trip', 'two_leg')),
    CHECK (discount_id IS NOT NULL OR discount_amount = 0)
);

CREATE TABLE ticket (                           -- weak entity, owner booking (contains)
    booking_id           INT           REFERENCES booking(booking_id) ON DELETE CASCADE,
    ticket_no            SMALLINT      CHECK (ticket_no BETWEEN 1 AND 18),
    segment_no           SMALLINT      NOT NULL DEFAULT 1 CHECK (segment_no IN (1, 2)),
    trip_id              INT           NOT NULL,                              -- priced_at
    fare_class           VARCHAR(10)   NOT NULL,                              -- priced_at
    seat_vehicle_id      INT,                                                 -- seated_in
    seat_no              VARCHAR(6),                                          -- seated_in
    passenger_first_name VARCHAR(60)   NOT NULL,
    passenger_last_name  VARCHAR(60)   NOT NULL,
    passenger_birth_date DATE          NOT NULL,
    passenger_type       VARCHAR(10)   NOT NULL DEFAULT 'adult'
                         CHECK (passenger_type IN ('adult', 'child', 'student', 'senior')),
    price_paid           NUMERIC(10,2) NOT NULL CHECK (price_paid >= 0),
    ticket_status        VARCHAR(10)   NOT NULL DEFAULT 'reserved'
                         CHECK (ticket_status IN ('reserved', 'confirmed', 'used', 'cancelled')),
    PRIMARY KEY (booking_id, ticket_no),
    FOREIGN KEY (trip_id, fare_class)       REFERENCES fare(trip_id, fare_class),
    FOREIGN KEY (seat_vehicle_id, seat_no)  REFERENCES seat(vehicle_id, seat_no),
    CHECK ((seat_vehicle_id IS NULL) = (seat_no IS NULL))
);

-- a seat can be held by at most one active ticket of the same trip
CREATE UNIQUE INDEX ux_active_seat_per_trip
    ON ticket (trip_id, seat_vehicle_id, seat_no)
    WHERE ticket_status IN ('reserved', 'confirmed') AND seat_no IS NOT NULL;

CREATE TABLE payment (
    payment_id      SERIAL        PRIMARY KEY,
    booking_id      INT           NOT NULL REFERENCES booking(booking_id),      -- pays
    amount          NUMERIC(10,2) NOT NULL CHECK (amount > 0),
    payment_type    VARCHAR(10)   NOT NULL CHECK (payment_type IN ('charge', 'refund')),
    payment_method  VARCHAR(15)   NOT NULL
                    CHECK (payment_method IN ('credit_card', 'debit_card', 'wallet', 'points')),
    payment_time    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payment_status  VARCHAR(10)   NOT NULL DEFAULT 'completed'
                    CHECK (payment_status IN ('pending', 'completed', 'failed')),
    transaction_ref VARCHAR(40)   NOT NULL UNIQUE
);

-- ---------------------------------------------------------------- cancellations
CREATE TABLE trip_cancellation (
    trip_cancel_id SERIAL    PRIMARY KEY,
    trip_id        INT       NOT NULL UNIQUE REFERENCES trip(trip_id),          -- cancels_trip (1..1 / 0..1)
    issued_by      INT       NOT NULL REFERENCES app_user(user_id),             -- issued_by
    cancel_time    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reason         TEXT      NOT NULL
);

CREATE TABLE cancellation (
    cancellation_id   SERIAL        PRIMARY KEY,
    booking_id        INT           NOT NULL,                                   -- cancels (1..1 / 0..1)
    ticket_no         SMALLINT      NOT NULL,
    requested_by      INT           NOT NULL REFERENCES app_user(user_id),      -- requested_by
    policy_id         INT,                                                      -- refund_rule
    rule_no           SMALLINT,
    trip_cancel_id    INT           REFERENCES trip_cancellation(trip_cancel_id), -- caused_by
    refund_payment_id INT           UNIQUE REFERENCES payment(payment_id),      -- refunded_with
    cancel_time       TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reason            TEXT,
    refund_amount     NUMERIC(10,2) NOT NULL CHECK (refund_amount >= 0),
    UNIQUE (booking_id, ticket_no),
    FOREIGN KEY (booking_id, ticket_no) REFERENCES ticket(booking_id, ticket_no),
    FOREIGN KEY (policy_id, rule_no)    REFERENCES policy_rule(policy_id, rule_no),
    -- a cancellation is caused either by a policy rule (customer) or by a trip cancellation
    CHECK (trip_cancel_id IS NULL OR policy_id IS NULL),
    CHECK ((refund_amount > 0) = (refund_payment_id IS NOT NULL))
);

-- ---------------------------------------------------------------- reviews
CREATE TABLE review (
    review_id         SERIAL      PRIMARY KEY,
    customer_id       INT         NOT NULL REFERENCES customer(user_id),        -- writes
    trip_id           INT         NOT NULL REFERENCES trip(trip_id),            -- rates
    rating            SMALLINT    NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment           TEXT,
    review_date       TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    moderated_by      INT         REFERENCES admin(user_id),                    -- moderates
    moderation_action VARCHAR(10) CHECK (moderation_action IN ('approved', 'hidden')),
    moderated_at      TIMESTAMP,
    UNIQUE (customer_id, trip_id),
    CHECK ((moderated_by IS NULL) = (moderation_action IS NULL))
);

-- ---------------------------------------------------------------- additional: price alerts, waitlist
CREATE TABLE price_alert (
    alert_id         SERIAL        PRIMARY KEY,
    customer_id      INT           NOT NULL REFERENCES customer(user_id),       -- sets_alert
    origin_city      VARCHAR(60)   NOT NULL,
    destination_city VARCHAR(60)   NOT NULL,
    start_date       DATE          NOT NULL,
    end_date         DATE          NOT NULL,
    transport_type   VARCHAR(10)   CHECK (transport_type IN ('bus', 'train', 'aircraft')),
    max_price        NUMERIC(10,2) NOT NULL CHECK (max_price > 0),
    is_active        BOOLEAN       NOT NULL DEFAULT TRUE,
    CHECK (start_date <= end_date),
    CHECK (origin_city <> destination_city)
);

CREATE TABLE waitlist_entry (
    entry_id        SERIAL      PRIMARY KEY,
    customer_id     INT         NOT NULL REFERENCES customer(user_id),          -- joins
    trip_id         INT         NOT NULL,                                       -- waits_for
    fare_class      VARCHAR(10) NOT NULL,
    joined_at       TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    requested_seats SMALLINT    NOT NULL DEFAULT 1 CHECK (requested_seats BETWEEN 1 AND 9),
    entry_status    VARCHAR(10) NOT NULL DEFAULT 'waiting'
                    CHECK (entry_status IN ('waiting', 'offered', 'booked', 'expired', 'left')),
    FOREIGN KEY (trip_id, fare_class) REFERENCES fare(trip_id, fare_class)
);

-- at most one active entry per customer and fare
CREATE UNIQUE INDEX ux_active_waitlist_entry
    ON waitlist_entry (customer_id, trip_id, fare_class)
    WHERE entry_status IN ('waiting', 'offered');

-- ---------------------------------------------------------------- notifications (ISA)
CREATE TABLE notification (
    notification_id SERIAL       PRIMARY KEY,
    user_id         INT          NOT NULL REFERENCES app_user(user_id),         -- receives
    title           VARCHAR(120) NOT NULL,
    message         TEXT         NOT NULL,
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_read         BOOLEAN      NOT NULL DEFAULT FALSE
);

CREATE TABLE booking_notification (
    notification_id INT PRIMARY KEY REFERENCES notification(notification_id) ON DELETE CASCADE,
    booking_id      INT NOT NULL REFERENCES booking(booking_id),                -- on_booking
    event_type      VARCHAR(15) NOT NULL
                    CHECK (event_type IN ('confirmed', 'trip_delayed', 'trip_cancelled'))
);

CREATE TABLE cancellation_notification (
    notification_id INT PRIMARY KEY REFERENCES notification(notification_id) ON DELETE CASCADE,
    cancellation_id INT NOT NULL REFERENCES cancellation(cancellation_id)       -- on_cancellation
);

CREATE TABLE alert_notification (
    notification_id INT PRIMARY KEY REFERENCES notification(notification_id) ON DELETE CASCADE,
    alert_id        INT NOT NULL REFERENCES price_alert(alert_id),              -- on_alert
    matched_price   NUMERIC(10,2) NOT NULL CHECK (matched_price > 0)
);

CREATE TABLE waitlist_notification (
    notification_id   INT PRIMARY KEY REFERENCES notification(notification_id) ON DELETE CASCADE,
    entry_id          INT NOT NULL REFERENCES waitlist_entry(entry_id),         -- on_entry
    response_deadline TIMESTAMP NOT NULL
);

-- ---------------------------------------------------------------- additional: loyalty program
CREATE TABLE loyalty_program (
    program_id     SERIAL        PRIMARY KEY,
    company_id     INT           NOT NULL REFERENCES company(user_id),          -- runs
    program_name   VARCHAR(120)  NOT NULL,
    points_per_try NUMERIC(6,2)  NOT NULL CHECK (points_per_try > 0),
    point_value    NUMERIC(6,4)  NOT NULL CHECK (point_value > 0),   -- TRY value of one point
    is_active      BOOLEAN       NOT NULL DEFAULT TRUE,
    UNIQUE (company_id, program_name)
);

CREATE TABLE loyalty_tier (                     -- weak entity, owner loyalty_program
    program_id       INT          REFERENCES loyalty_program(program_id) ON DELETE CASCADE,
    tier_name        VARCHAR(20),
    min_points       INT          NOT NULL CHECK (min_points >= 0),
    bonus_multiplier NUMERIC(4,2) NOT NULL DEFAULT 1 CHECK (bonus_multiplier >= 1),
    PRIMARY KEY (program_id, tier_name),
    UNIQUE (program_id, min_points)
);

CREATE TABLE tier_perk (                        -- multivalued attribute {perk}
    program_id INT,
    tier_name  VARCHAR(20),
    perk       VARCHAR(80),
    PRIMARY KEY (program_id, tier_name, perk),
    FOREIGN KEY (program_id, tier_name) REFERENCES loyalty_tier(program_id, tier_name) ON DELETE CASCADE
);

CREATE TABLE membership (
    membership_no   SERIAL      PRIMARY KEY,
    customer_id     INT         NOT NULL REFERENCES customer(user_id),          -- member_of
    program_id      INT         NOT NULL REFERENCES loyalty_program(program_id), -- in_program
    tier_name       VARCHAR(20) NOT NULL,                                       -- at_tier
    enrollment_date DATE        NOT NULL DEFAULT CURRENT_DATE,
    UNIQUE (customer_id, program_id),
    FOREIGN KEY (program_id, tier_name) REFERENCES loyalty_tier(program_id, tier_name)
);

CREATE TABLE point_transaction (                -- weak entity, owner membership (records)
    membership_no    INT         REFERENCES membership(membership_no) ON DELETE CASCADE,
    transaction_no   INT,
    booking_id       INT         REFERENCES booking(booking_id),                -- earned_from
    points           INT         NOT NULL CHECK (points <> 0),
    transaction_type VARCHAR(10) NOT NULL CHECK (transaction_type IN ('earn', 'redeem', 'expire')),
    transaction_time TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (membership_no, transaction_no),
    CHECK ((transaction_type = 'earn') = (points > 0))
);
