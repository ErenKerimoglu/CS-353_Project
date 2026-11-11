-- =====================================================================
-- MTTBMS -- views, triggers and constraints (PostgreSQL 16)
-- =====================================================================

-- ------------------------------------------------------------- VIEWS --

-- V1: free capacity of every fare class of every trip
CREATE VIEW v_fare_availability AS
SELECT f.trip_id,
       f.fare_class,
       f.price,
       f.baggage_allowance,
       COUNT(DISTINCT s.seat_no)                               AS total_seats,
       (SELECT COUNT(*) FROM ticket tk
         WHERE tk.trip_id = f.trip_id AND tk.fare_class = f.fare_class
           AND tk.ticket_status IN ('reserved', 'confirmed'))   AS sold_seats,
       COUNT(DISTINCT s.seat_no)
       - (SELECT COUNT(*) FROM ticket tk
           WHERE tk.trip_id = f.trip_id AND tk.fare_class = f.fare_class
             AND tk.ticket_status IN ('reserved', 'confirmed')) AS available_seats
FROM   fare f
JOIN   trip t ON t.trip_id = f.trip_id
LEFT JOIN seat s ON s.vehicle_id = t.vehicle_id AND s.seat_class = f.fare_class
GROUP  BY f.trip_id, f.fare_class, f.price, f.baggage_allowance;

-- V2: searchable trip list (one row per bookable trip)
CREATE VIEW v_trip_search AS
SELECT t.trip_id, t.trip_code, t.departure_time, t.arrival_time,
       t.arrival_time - t.departure_time                       AS duration,
       t.trip_status,
       CASE WHEN b.vehicle_id IS NOT NULL THEN 'bus'
            WHEN tr.vehicle_id IS NOT NULL THEN 'train'
            ELSE 'aircraft' END                                AS transport_type,
       c.user_id      AS company_id,   c.company_name,
       os.station_id  AS origin_station_id,      os.station_name AS origin_station,
       os.city        AS origin_city,
       ds.station_id  AS destination_station_id, ds.station_name AS destination_station,
       ds.city        AS destination_city,
       MIN(fa.price)                                           AS min_price,
       SUM(fa.available_seats)                                 AS available_seats
FROM   trip t
JOIN   route   r  ON r.route_id   = t.route_id
JOIN   company c  ON c.user_id    = r.company_id
JOIN   station os ON os.station_id = r.origin_station_id
JOIN   station ds ON ds.station_id = r.destination_station_id
JOIN   v_fare_availability fa ON fa.trip_id = t.trip_id
LEFT JOIN bus   b  ON b.vehicle_id  = t.vehicle_id
LEFT JOIN train tr ON tr.vehicle_id = t.vehicle_id
WHERE  t.trip_status IN ('scheduled', 'delayed')
  AND  t.departure_time > CURRENT_TIMESTAMP
  AND  c.approval_status = 'approved'
GROUP  BY t.trip_id, b.vehicle_id, tr.vehicle_id, c.user_id, os.station_id, ds.station_id;

-- V3: booking overview with the derived total price
CREATE VIEW v_booking_overview AS
SELECT bk.booking_id, bk.customer_id, bk.pnr_code, bk.booking_time, bk.booking_status,
       bk.trip_type,
       SUM(tk.price_paid)                                         AS total_price,
       MIN(t.departure_time)                                      AS first_departure,
       MAX(t.arrival_time)                                        AS last_arrival,
       COUNT(*) FILTER (WHERE tk.ticket_status IN ('reserved', 'confirmed')) AS active_tickets,
       CASE WHEN bk.booking_status = 'cancelled' OR MAX(t.arrival_time) < CURRENT_TIMESTAMP
            THEN 'past' ELSE 'active' END                         AS period
FROM   booking bk
JOIN   ticket tk ON tk.booking_id = bk.booking_id
JOIN   trip   t  ON t.trip_id     = tk.trip_id
GROUP  BY bk.booking_id;

-- V4: loyalty membership status with the derived points balance
CREATE VIEW v_membership_status AS
SELECT m.membership_no, m.customer_id, m.program_id, lp.program_name,
       c.company_name, m.tier_name, lt.bonus_multiplier, m.enrollment_date,
       COALESCE(SUM(pt.points), 0)                                AS points_balance,
       COALESCE(SUM(pt.points) FILTER (WHERE pt.points > 0), 0)  AS lifetime_points,
       lp.point_value
FROM   membership m
JOIN   loyalty_program lp ON lp.program_id = m.program_id
JOIN   company c          ON c.user_id     = lp.company_id
JOIN   loyalty_tier lt    ON lt.program_id = m.program_id AND lt.tier_name = m.tier_name
LEFT JOIN point_transaction pt ON pt.membership_no = m.membership_no
GROUP  BY m.membership_no, lp.program_id, c.user_id, lt.program_id, lt.tier_name;

-- V5: admin report -- popular routes (sold tickets and revenue per route)
CREATE VIEW v_popular_routes AS
SELECT r.route_id, r.route_name, os.city AS origin_city, ds.city AS destination_city,
       c.company_name,
       COUNT(*)                                  AS tickets_sold,
       COUNT(DISTINCT tk.booking_id)             AS bookings,
       SUM(tk.price_paid)                        AS revenue
FROM   ticket tk
JOIN   trip    t  ON t.trip_id     = tk.trip_id
JOIN   route   r  ON r.route_id    = t.route_id
JOIN   company c  ON c.user_id     = r.company_id
JOIN   station os ON os.station_id = r.origin_station_id
JOIN   station ds ON ds.station_id = r.destination_station_id
WHERE  tk.ticket_status <> 'cancelled'
GROUP  BY r.route_id, os.city, ds.city, c.company_name;

-- ---------------------------------------------------------- TRIGGERS --

-- T1: a ticket must use a seat of the trip's vehicle in its own fare class,
--     the fare class must not be sold out, and a booking holds at most 9
--     passengers per segment.
CREATE FUNCTION fn_check_ticket() RETURNS trigger AS $$
DECLARE
    v_vehicle   INT;
    v_status    VARCHAR(10);
    v_available INT;
    v_class     VARCHAR(10);
    v_count     INT;
BEGIN
    SELECT vehicle_id, trip_status INTO v_vehicle, v_status
    FROM trip WHERE trip_id = NEW.trip_id;

    IF v_status NOT IN ('scheduled', 'delayed') THEN
        RAISE EXCEPTION 'Trip % is not open for booking', NEW.trip_id;
    END IF;

    IF NEW.seat_no IS NOT NULL THEN
        IF NEW.seat_vehicle_id <> v_vehicle THEN
            RAISE EXCEPTION 'Seat % does not belong to the vehicle of trip %', NEW.seat_no, NEW.trip_id;
        END IF;
        SELECT seat_class INTO v_class FROM seat
        WHERE vehicle_id = NEW.seat_vehicle_id AND seat_no = NEW.seat_no;
        IF v_class <> NEW.fare_class THEN
            RAISE EXCEPTION 'Seat % is a % seat, not %', NEW.seat_no, v_class, NEW.fare_class;
        END IF;
    END IF;

    IF TG_OP = 'INSERT' THEN
        SELECT available_seats INTO v_available FROM v_fare_availability
        WHERE trip_id = NEW.trip_id AND fare_class = NEW.fare_class;
        IF v_available <= 0 THEN
            RAISE EXCEPTION 'Fare class % of trip % is fully booked', NEW.fare_class, NEW.trip_id
                USING ERRCODE = 'P0001', HINT = 'join_waitlist';
        END IF;

        SELECT COUNT(*) INTO v_count FROM ticket
        WHERE booking_id = NEW.booking_id AND segment_no = NEW.segment_no;
        IF v_count >= 9 THEN
            RAISE EXCEPTION 'A booking can contain at most 9 passengers';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_ticket
BEFORE INSERT OR UPDATE OF trip_id, fare_class, seat_vehicle_id, seat_no ON ticket
FOR EACH ROW EXECUTE FUNCTION fn_check_ticket();

-- T2: after a ticket is cancelled: mark the ticket, close the booking if no
--     active ticket is left, notify the customer, and offer the released seat
--     to the first customer waiting for the same fare (queue = joined_at order).
CREATE FUNCTION fn_after_cancellation() RETURNS trigger AS $$
DECLARE
    v_trip     INT;
    v_class    VARCHAR(10);
    v_customer INT;
    v_entry    RECORD;
    v_notif    INT;
BEGIN
    UPDATE ticket SET ticket_status = 'cancelled'
    WHERE booking_id = NEW.booking_id AND ticket_no = NEW.ticket_no
    RETURNING trip_id, fare_class INTO v_trip, v_class;

    UPDATE booking SET booking_status = 'cancelled'
    WHERE booking_id = NEW.booking_id
      AND NOT EXISTS (SELECT 1 FROM ticket
                      WHERE booking_id = NEW.booking_id
                        AND ticket_status IN ('reserved', 'confirmed'));

    SELECT customer_id INTO v_customer FROM booking WHERE booking_id = NEW.booking_id;
    INSERT INTO notification (user_id, title, message)
    VALUES (v_customer, 'Ticket cancelled',
            'Ticket ' || NEW.ticket_no || ' was cancelled. Refund: ' || NEW.refund_amount || ' TRY')
    RETURNING notification_id INTO v_notif;
    INSERT INTO cancellation_notification VALUES (v_notif, NEW.cancellation_id);

    -- waiting list processing (not for trips that are being cancelled)
    IF NEW.trip_cancel_id IS NULL THEN
        SELECT * INTO v_entry FROM waitlist_entry
        WHERE trip_id = v_trip AND fare_class = v_class AND entry_status = 'waiting'
        ORDER BY joined_at
        LIMIT 1
        FOR UPDATE SKIP LOCKED;

        IF FOUND THEN
            UPDATE waitlist_entry SET entry_status = 'offered' WHERE entry_id = v_entry.entry_id;
            INSERT INTO notification (user_id, title, message)
            VALUES (v_entry.customer_id, 'A seat is available',
                    'A seat in ' || v_class || ' class on trip ' || v_trip || ' is now available for you.')
            RETURNING notification_id INTO v_notif;
            INSERT INTO waitlist_notification
            VALUES (v_notif, v_entry.entry_id, CURRENT_TIMESTAMP + INTERVAL '2 hours');
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_after_cancellation
AFTER INSERT ON cancellation
FOR EACH ROW EXECUTE FUNCTION fn_after_cancellation();

-- T3: when a company cancels a trip, every active ticket is cancelled with a
--     full refund, the waiting list is closed and customers are notified.
CREATE FUNCTION fn_after_trip_cancellation() RETURNS trigger AS $$
DECLARE
    v_tk      RECORD;
    v_payment INT;
    v_notif   INT;
BEGIN
    UPDATE trip SET trip_status = 'cancelled' WHERE trip_id = NEW.trip_id;

    FOR v_tk IN
        SELECT tk.booking_id, tk.ticket_no, tk.price_paid, bk.customer_id
        FROM ticket tk JOIN booking bk ON bk.booking_id = tk.booking_id
        WHERE tk.trip_id = NEW.trip_id AND tk.ticket_status IN ('reserved', 'confirmed')
    LOOP
        v_payment := NULL;
        IF v_tk.price_paid > 0 THEN
            INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref)
            VALUES (v_tk.booking_id, v_tk.price_paid, 'refund', 'credit_card',
                    'RF-T' || NEW.trip_cancel_id || '-' || v_tk.booking_id || '-' || v_tk.ticket_no)
            RETURNING payment_id INTO v_payment;
        END IF;

        INSERT INTO cancellation (booking_id, ticket_no, requested_by, trip_cancel_id,
                                  refund_payment_id, reason, refund_amount)
        VALUES (v_tk.booking_id, v_tk.ticket_no, NEW.issued_by, NEW.trip_cancel_id,
                v_payment, 'Trip cancelled by the company', v_tk.price_paid);

        INSERT INTO notification (user_id, title, message)
        VALUES (v_tk.customer_id, 'Trip cancelled', NEW.reason)
        RETURNING notification_id INTO v_notif;
        INSERT INTO booking_notification VALUES (v_notif, v_tk.booking_id, 'trip_cancelled');
    END LOOP;

    UPDATE waitlist_entry SET entry_status = 'expired'
    WHERE trip_id = NEW.trip_id AND entry_status IN ('waiting', 'offered');
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_after_trip_cancellation
AFTER INSERT ON trip_cancellation
FOR EACH ROW EXECUTE FUNCTION fn_after_trip_cancellation();

-- T4: loyalty -- reject redemptions above the balance, then move the
--     membership to the highest tier reached by its lifetime points.
CREATE FUNCTION fn_check_redeem() RETURNS trigger AS $$
DECLARE v_balance INT;
BEGIN
    IF NEW.points < 0 THEN
        SELECT COALESCE(SUM(points), 0) INTO v_balance
        FROM point_transaction WHERE membership_no = NEW.membership_no;
        IF v_balance + NEW.points < 0 THEN
            RAISE EXCEPTION 'Insufficient points: balance %, requested %', v_balance, -NEW.points;
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_redeem
BEFORE INSERT ON point_transaction
FOR EACH ROW EXECUTE FUNCTION fn_check_redeem();

CREATE FUNCTION fn_update_tier() RETURNS trigger AS $$
BEGIN
    UPDATE membership m
    SET    tier_name = (SELECT lt.tier_name
                        FROM loyalty_tier lt
                        WHERE lt.program_id = m.program_id
                          AND lt.min_points <= (SELECT COALESCE(SUM(points), 0)
                                                FROM point_transaction
                                                WHERE membership_no = m.membership_no
                                                  AND points > 0)
                        ORDER BY lt.min_points DESC
                        LIMIT 1)
    WHERE  m.membership_no = NEW.membership_no;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_update_tier
AFTER INSERT ON point_transaction
FOR EACH ROW EXECUTE FUNCTION fn_update_tier();

-- ------------------------------------------------- EXTRA CONSTRAINTS --
-- (the partial unique indexes ux_active_seat_per_trip and
--  ux_active_waitlist_entry are defined in schema.sql)

-- C1: a vehicle cannot run two trips whose times overlap
CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE trip ADD CONSTRAINT ex_vehicle_no_overlap
    EXCLUDE USING gist (vehicle_id WITH =, tsrange(departure_time, arrival_time) WITH &&)
    WHERE (trip_status <> 'cancelled');

-- C2: a refund can never be larger than the price paid for the ticket
CREATE FUNCTION fn_check_refund() RETURNS trigger AS $$
DECLARE v_paid NUMERIC(10,2);
BEGIN
    SELECT price_paid INTO v_paid FROM ticket
    WHERE booking_id = NEW.booking_id AND ticket_no = NEW.ticket_no;
    IF NEW.refund_amount > v_paid THEN
        RAISE EXCEPTION 'Refund % exceeds the price paid %', NEW.refund_amount, v_paid;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_refund
BEFORE INSERT ON cancellation
FOR EACH ROW EXECUTE FUNCTION fn_check_refund();
