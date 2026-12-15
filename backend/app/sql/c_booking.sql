-- =====================================================================
-- Part C – named queries. One statement per "-- @id" block, parameters as :name.
-- Ids must be unique across all files (the app refuses to start otherwise).
-- Ids taken from the design report (docs/design/sql/queries.sql) keep their names.
-- =====================================================================

-- ------------------------------------------------------------ booking --

-- @segment_info
-- one trip of a booking request; bookable = the trip is listed in v_trip_search
-- (scheduled/delayed, departs in the future, company approved)
SELECT t.trip_id, t.trip_code, t.vehicle_id, r.company_id,
       os.city AS origin_city, ds.city AS destination_city,
       r.origin_station_id, r.destination_station_id,
       t.departure_time, t.arrival_time, t.trip_status,
       EXISTS (SELECT 1 FROM v_trip_search v WHERE v.trip_id = t.trip_id) AS bookable
FROM   trip t
JOIN   route   r  ON r.route_id    = t.route_id
JOIN   station os ON os.station_id = r.origin_station_id
JOIN   station ds ON ds.station_id = r.destination_station_id
WHERE  t.trip_id = :trip_id;

-- @fare_price
SELECT price FROM fare WHERE trip_id = :trip_id AND fare_class = :fare_class;

-- @lock_fare_for_booking
-- serialises bookings of the same fare (taken inside the booking transaction)
SELECT trip_id, fare_class, price
FROM   fare
WHERE  trip_id = :trip_id AND fare_class = :fare_class
FOR UPDATE;

-- @fare_seat_status
SELECT trip_id, fare_class, total_seats, sold_seats, available_seats
FROM   v_fare_availability
WHERE  trip_id = :trip_id AND fare_class = :fare_class;

-- @free_seats
-- seats of the trip's vehicle in the fare class that no active ticket holds, in natural order (1A, 1B, 2A, …, 10A)
SELECT s.seat_no
FROM   trip t
JOIN   seat s ON s.vehicle_id = t.vehicle_id AND s.seat_class = :fare_class
WHERE  t.trip_id = :trip_id
  AND  NOT EXISTS (SELECT 1 FROM ticket tk
                   WHERE tk.trip_id = t.trip_id
                     AND tk.seat_vehicle_id = s.vehicle_id AND tk.seat_no = s.seat_no
                     AND tk.ticket_status IN ('reserved', 'confirmed'))
ORDER  BY COALESCE(CAST(SUBSTRING(s.seat_no FROM '^[0-9]+') AS INT), 0), s.seat_no;

-- @check_discount
SELECT d.discount_id, d.discount_type, d.discount_value,
       CASE WHEN d.discount_type = 'percent' THEN ROUND(:subtotal * d.discount_value / 100, 2)
            ELSE LEAST(d.discount_value, :subtotal) END AS discount_amount
FROM   discount d
JOIN   route r ON r.company_id = d.company_id
JOIN   trip  t ON t.route_id   = r.route_id AND t.trip_id = :trip_id
WHERE  d.code = :code
  AND  CURRENT_DATE BETWEEN d.valid_from AND d.valid_until
  AND  :subtotal >= d.min_purchase
  AND  (d.usage_limit IS NULL OR
        d.usage_limit > (SELECT COUNT(*) FROM booking b
                         WHERE b.discount_id = d.discount_id AND b.booking_status <> 'cancelled'));

-- @insert_booking
INSERT INTO booking (customer_id, pnr_code, trip_type, discount_id, discount_amount)
VALUES (:customer_id, :pnr_code, :trip_type, :discount_id, :discount_amount)
RETURNING booking_id;

-- @insert_ticket
-- trg_check_ticket checks the seat, the fare capacity (FARE_FULL) and the 9-passenger limit;
-- ux_active_seat_per_trip rejects a seat that is already held (SEAT_TAKEN)
INSERT INTO ticket (booking_id, ticket_no, segment_no, trip_id, fare_class,
                    seat_vehicle_id, seat_no, passenger_first_name, passenger_last_name,
                    passenger_birth_date, passenger_type, price_paid)
VALUES (:booking_id, :ticket_no, :segment_no, :trip_id, :fare_class,
        :seat_vehicle_id, :seat_no, :first_name, :last_name,
        :birth_date, :passenger_type, :price_paid);

-- @insert_charge
INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref)
VALUES (:booking_id, :amount, 'charge', :method, :transaction_ref)
RETURNING payment_id;

-- @confirm_booking
UPDATE booking SET booking_status = 'confirmed' WHERE booking_id = :booking_id;

-- @confirm_tickets
UPDATE ticket SET ticket_status = 'confirmed' WHERE booking_id = :booking_id;

-- @booking_confirmed_notification
WITH n AS (
    INSERT INTO notification (user_id, title, message)
    VALUES (:customer_id, 'Booking confirmed', 'Your booking ' || :pnr_code || ' is confirmed.')
    RETURNING notification_id)
INSERT INTO booking_notification (notification_id, booking_id, event_type)
SELECT notification_id, :booking_id, 'confirmed' FROM n;

-- ------------------------------------------------------- reservations --

-- @my_reservations
SELECT bo.booking_id, bo.pnr_code, bo.trip_type, bo.booking_status, bo.total_price,
       bo.first_departure, bo.last_arrival, bo.active_tickets
FROM   v_booking_overview bo
WHERE  bo.customer_id = :customer_id AND bo.period = :period
ORDER  BY bo.first_departure;

-- @booking_detail
-- one booking of the logged-in customer (no row = not found or not theirs)
SELECT bo.booking_id, bo.pnr_code, bo.trip_type, bo.booking_status, bo.booking_time,
       bo.total_price, bo.first_departure, bo.last_arrival, bo.active_tickets, bo.period,
       bk.discount_amount, d.code AS discount_code
FROM   v_booking_overview bo
JOIN   booking bk ON bk.booking_id = bo.booking_id
LEFT JOIN discount d ON d.discount_id = bk.discount_id
WHERE  bo.booking_id = :booking_id AND bo.customer_id = :user_id;

-- @lock_customer_booking
-- taken first in the cancellation transaction, so two parallel cancellations refund once
SELECT booking_id FROM booking
WHERE  booking_id = :booking_id AND customer_id = :user_id
FOR UPDATE;

-- @reservation_tickets
-- design id; extra columns trip_id, arrival_time, passenger_type for the detail page
SELECT tk.ticket_no, tk.segment_no, tk.passenger_first_name || ' ' || tk.passenger_last_name AS passenger,
       tk.passenger_type, tk.trip_id, t.trip_code, os.city || ' - ' || ds.city AS route,
       t.departure_time, t.arrival_time,
       tk.fare_class, tk.seat_no, tk.price_paid, tk.ticket_status
FROM   ticket tk
JOIN   trip t     ON t.trip_id      = tk.trip_id
JOIN   route r    ON r.route_id     = t.route_id
JOIN   station os ON os.station_id  = r.origin_station_id
JOIN   station ds ON ds.station_id  = r.destination_station_id
WHERE  tk.booking_id = :booking_id
ORDER  BY tk.segment_no, tk.ticket_no;

-- @booking_payments
SELECT payment_id, payment_type, payment_method, amount, payment_time, payment_status, transaction_ref
FROM   payment
WHERE  booking_id = :booking_id
ORDER  BY payment_time, payment_id;

-- @booking_cancellations
SELECT c.cancellation_id, c.ticket_no, c.cancel_time, c.reason, c.refund_amount,
       c.trip_cancel_id IS NOT NULL AS caused_by_trip_cancellation
FROM   cancellation c
WHERE  c.booking_id = :booking_id
ORDER  BY c.cancel_time, c.ticket_no;

-- @refund_preview
SELECT tk.ticket_no, tk.price_paid,
       ROUND(EXTRACT(EPOCH FROM t.departure_time - CURRENT_TIMESTAMP) / 3600) AS hours_left,
       pr.rule_no, pr.refund_percentage, pr.cancellation_fee,
       GREATEST(COALESCE(ROUND(tk.price_paid * pr.refund_percentage / 100
                               - pr.cancellation_fee, 2), 0), 0) AS refund_amount
FROM   ticket tk
JOIN   trip t ON t.trip_id = tk.trip_id
LEFT JOIN LATERAL (SELECT * FROM policy_rule p
                   WHERE p.policy_id = t.policy_id
                     AND p.min_hours_before * INTERVAL '1 hour' <= t.departure_time - CURRENT_TIMESTAMP
                   ORDER BY p.min_hours_before DESC
                   LIMIT 1) pr ON TRUE
WHERE  tk.booking_id = :booking_id
  AND  tk.ticket_status IN ('reserved', 'confirmed')
  AND  t.departure_time > CURRENT_TIMESTAMP;

-- @cancel_booking
-- trg_check_refund guards the amounts; trg_after_cancellation cancels the tickets (seats become free),
-- closes the booking, notifies the customer and offers the seat to the first waiting customer
WITH calc AS (
    SELECT tk.booking_id, tk.ticket_no, t.policy_id, pr.rule_no,
           GREATEST(COALESCE(ROUND(tk.price_paid * pr.refund_percentage / 100
                                   - pr.cancellation_fee, 2), 0), 0) AS refund
    FROM   ticket tk
    JOIN   booking bk ON bk.booking_id = tk.booking_id AND bk.customer_id = :customer_id
    JOIN   trip t ON t.trip_id = tk.trip_id
    LEFT JOIN LATERAL (SELECT * FROM policy_rule p
                       WHERE p.policy_id = t.policy_id
                         AND p.min_hours_before * INTERVAL '1 hour' <= t.departure_time - CURRENT_TIMESTAMP
                       ORDER BY p.min_hours_before DESC
                       LIMIT 1) pr ON TRUE
    WHERE  tk.booking_id = :booking_id
      AND  tk.ticket_status IN ('reserved', 'confirmed')
      AND  t.departure_time > CURRENT_TIMESTAMP),
refund AS (
    INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref)
    SELECT booking_id, refund, 'refund', 'credit_card',
           'RF-' || booking_id || '-' || ticket_no || '-' || EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)::BIGINT
    FROM   calc WHERE refund > 0
    RETURNING payment_id, transaction_ref)
INSERT INTO cancellation (booking_id, ticket_no, requested_by, policy_id, rule_no,
                          refund_payment_id, reason, refund_amount)
SELECT c.booking_id, c.ticket_no, :customer_id, c.policy_id, c.rule_no,
       r.payment_id, :reason, c.refund
FROM   calc c
LEFT JOIN refund r ON r.transaction_ref LIKE 'RF-' || c.booking_id || '-' || c.ticket_no || '-%';

-- -------------------------------------------------------- waiting list --

-- @join_waitlist
INSERT INTO waitlist_entry (customer_id, trip_id, fare_class, requested_seats)
VALUES (:customer_id, :trip_id, :fare_class, :requested_seats)
RETURNING entry_id;

-- @waitlist_position
SELECT COUNT(*) AS queue_position
FROM   waitlist_entry w, waitlist_entry me
WHERE  me.entry_id = :entry_id
  AND  w.trip_id = me.trip_id AND w.fare_class = me.fare_class
  AND  w.entry_status = 'waiting'
  AND  w.joined_at <= me.joined_at;

-- @my_waitlist
-- position only for 'waiting' entries, deadline only for 'offered' ones
SELECT w.entry_id, w.trip_id, t.trip_code, os.city AS origin_city, ds.city AS destination_city,
       t.departure_time, w.fare_class, w.requested_seats, w.entry_status, w.joined_at,
       CASE WHEN w.entry_status = 'waiting' THEN
            (SELECT COUNT(*) FROM waitlist_entry x
             WHERE x.trip_id = w.trip_id AND x.fare_class = w.fare_class
               AND x.entry_status = 'waiting' AND x.joined_at <= w.joined_at) END AS queue_position,
       CASE WHEN w.entry_status = 'offered' THEN
            (SELECT MAX(wn.response_deadline) FROM waitlist_notification wn
             WHERE wn.entry_id = w.entry_id) END AS response_deadline,
       -- seconds until the offer deadline, computed by the database so the UI does not depend on time zones
       CASE WHEN w.entry_status = 'offered' THEN
            (SELECT GREATEST(CAST(EXTRACT(EPOCH FROM MAX(wn.response_deadline) - LOCALTIMESTAMP) AS INT), 0)
             FROM waitlist_notification wn WHERE wn.entry_id = w.entry_id) END AS offer_seconds_left
FROM   waitlist_entry w
JOIN   trip t     ON t.trip_id      = w.trip_id
JOIN   route r    ON r.route_id     = t.route_id
JOIN   station os ON os.station_id  = r.origin_station_id
JOIN   station ds ON ds.station_id  = r.destination_station_id
WHERE  w.customer_id = :user_id
ORDER  BY CASE w.entry_status WHEN 'offered' THEN 0 WHEN 'waiting' THEN 1 ELSE 2 END, w.joined_at DESC;

-- @waitlist_offers
SELECT w.entry_id, w.trip_id, w.fare_class, w.entry_status, wn.response_deadline, n.message
FROM   waitlist_entry w
JOIN   waitlist_notification wn ON wn.entry_id = w.entry_id
JOIN   notification n           ON n.notification_id = wn.notification_id
WHERE  w.customer_id = :customer_id AND w.entry_status = 'offered'
  AND  wn.response_deadline > CURRENT_TIMESTAMP;

-- @waitlist_entry_for_booking
-- an open offer of the logged-in customer; offer_valid = deadline not passed
SELECT w.entry_id, w.trip_id, w.fare_class, w.requested_seats,
       MAX(wn.response_deadline) AS response_deadline,
       MAX(wn.response_deadline) > CURRENT_TIMESTAMP AS offer_valid
FROM   waitlist_entry w
JOIN   waitlist_notification wn ON wn.entry_id = w.entry_id
WHERE  w.entry_id = :entry_id AND w.customer_id = :user_id AND w.entry_status = 'offered'
GROUP  BY w.entry_id;

-- @accept_offer
UPDATE waitlist_entry SET entry_status = 'booked'
WHERE  entry_id = :entry_id AND entry_status = 'offered';

-- @leave_waitlist
UPDATE waitlist_entry SET entry_status = 'left'
WHERE  entry_id = :entry_id AND customer_id = :user_id AND entry_status IN ('waiting', 'offered')
RETURNING entry_id;

-- @expire_offers
UPDATE waitlist_entry w SET entry_status = 'expired'
FROM   waitlist_notification wn
WHERE  wn.entry_id = w.entry_id AND w.entry_status = 'offered'
  AND  wn.response_deadline < CURRENT_TIMESTAMP;

-- @offer_next_after_expiry
-- for every fare that has free seats not yet covered by open offers, offer them to the earliest waiting
-- customers (same effect as the waiting-list part of trg_after_cancellation; deadline +2 h)
WITH fares AS (
    SELECT fa.trip_id, fa.fare_class,
           fa.available_seats - (SELECT COUNT(*) FROM waitlist_entry o
                                 WHERE o.trip_id = fa.trip_id AND o.fare_class = fa.fare_class
                                   AND o.entry_status = 'offered') AS open_seats
    FROM   v_fare_availability fa
    JOIN   trip t ON t.trip_id = fa.trip_id
    WHERE  t.trip_status IN ('scheduled', 'delayed') AND t.departure_time > CURRENT_TIMESTAMP),
queue AS (
    SELECT w.entry_id, w.customer_id, w.trip_id, w.fare_class, f.open_seats,
           ROW_NUMBER() OVER (PARTITION BY w.trip_id, w.fare_class ORDER BY w.joined_at, w.entry_id) AS pos
    FROM   waitlist_entry w
    JOIN   fares f ON f.trip_id = w.trip_id AND f.fare_class = w.fare_class
    WHERE  w.entry_status = 'waiting' AND f.open_seats > 0),
offered AS (
    UPDATE waitlist_entry w SET entry_status = 'offered'
    FROM   queue qq
    WHERE  w.entry_id = qq.entry_id AND qq.pos <= qq.open_seats
    RETURNING w.entry_id, w.customer_id, w.trip_id, w.fare_class),
n AS (
    INSERT INTO notification (user_id, title, message)
    SELECT customer_id, 'A seat is available',
           'A seat in ' || fare_class || ' class on trip ' || trip_id || ' is now available for you.'
    FROM   offered
    RETURNING notification_id, user_id, message)
INSERT INTO waitlist_notification (notification_id, entry_id, response_deadline)
SELECT n.notification_id, o.entry_id, CURRENT_TIMESTAMP + INTERVAL '2 hours'
FROM   n
JOIN   offered o ON o.customer_id = n.user_id
                AND n.message = 'A seat in ' || o.fare_class || ' class on trip ' || o.trip_id
                                || ' is now available for you.';
