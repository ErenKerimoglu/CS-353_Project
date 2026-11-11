-- =====================================================================
-- MTTBMS -- SQL statements used in Section 3 (UI design) of the report.
-- Each block starts with "-- @id"; ":name" marks a parameter supplied by
-- the back end (bound with psycopg, never concatenated into the SQL text).
-- "-- params:" lines are only used by the automatic test script.
-- =====================================================================

-- ============================ 3.1 LOGIN & REGISTRATION ================

-- @login
-- params: {"email": "jane@example.com"}
SELECT u.user_id, u.password_hash, u.account_status,
       CASE WHEN EXISTS (SELECT 1 FROM customer c WHERE c.user_id = u.user_id) THEN 'customer'
            WHEN EXISTS (SELECT 1 FROM company  c WHERE c.user_id = u.user_id) THEN 'company'
            WHEN EXISTS (SELECT 1 FROM admin    a WHERE a.user_id = u.user_id) THEN 'admin'
       END AS role
FROM   app_user u
WHERE  u.email = :email;

-- @login_display_name
-- params: {"user_id": 4}
SELECT COALESCE(cu.first_name || ' ' || cu.last_name,
                co.company_name,
                ad.first_name || ' ' || ad.last_name) AS display_name
FROM   app_user u
LEFT JOIN customer cu ON cu.user_id = u.user_id
LEFT JOIN company  co ON co.user_id = u.user_id
LEFT JOIN admin    ad ON ad.user_id = u.user_id
WHERE  u.user_id = :user_id;

-- @email_taken
-- params: {"email": "new.customer@example.com"}
SELECT EXISTS (SELECT 1 FROM app_user WHERE email = :email) AS email_taken;

-- @register_customer
-- params: {"email": "new.customer@example.com", "password_hash": "$2b$12$x", "first_name": "Ece", "last_name": "Yilmaz", "date_of_birth": "2000-05-05", "gender": "female", "nationality": "Turkey", "phone_number": "+905551112233"}
BEGIN;
INSERT INTO app_user (email, password_hash)
VALUES (:email, :password_hash)
RETURNING user_id;                                   -- -> :user_id
INSERT INTO customer (user_id, first_name, last_name, date_of_birth, gender, nationality)
VALUES (:user_id, :first_name, :last_name, :date_of_birth, :gender, :nationality);
INSERT INTO user_phone (user_id, phone_number)
VALUES (:user_id, :phone_number);
COMMIT;

-- @register_company
-- params: {"email": "info@egeexpress.com", "password_hash": "$2b$12$y", "company_name": "Ege Express", "tax_number": "3333333333", "street": "Alsancak 3", "city": "Izmir", "country": "Turkey", "website": "egeexpress.com"}
BEGIN;
INSERT INTO app_user (email, password_hash, account_status)
VALUES (:email, :password_hash, 'pending')
RETURNING user_id;                                   -- -> :user_id
INSERT INTO company (user_id, company_name, tax_number, street, city, country, website)
VALUES (:user_id, :company_name, :tax_number, :street, :city, :country, :website);
COMMIT;

-- @pending_companies
SELECT co.user_id, co.company_name, co.tax_number, co.city, co.country,
       u.email, u.registration_date
FROM   company co
JOIN   app_user u ON u.user_id = co.user_id
WHERE  co.approval_status = 'pending'
ORDER  BY u.registration_date;

-- @approve_company
-- params: {"company_id": 8, "admin_id": 1}
BEGIN;
UPDATE company
SET    approval_status = 'approved', approved_by = :admin_id, approval_date = CURRENT_DATE
WHERE  user_id = :company_id AND approval_status = 'pending';
UPDATE app_user SET account_status = 'active' WHERE user_id = :company_id;
COMMIT;

-- @create_admin
-- params: {"email": "second.admin@mttbms.com", "password_hash": "$2b$12$z", "first_name": "Mert", "last_name": "Oz", "admin_level": 1}
BEGIN;
INSERT INTO app_user (email, password_hash)
VALUES (:email, :password_hash)
RETURNING user_id;                                   -- -> :user_id
INSERT INTO admin (user_id, first_name, last_name, admin_level)
VALUES (:user_id, :first_name, :last_name, :admin_level);
COMMIT;

-- @suspend_account
-- params: {"target_user_id": 6}
UPDATE app_user SET account_status = 'suspended' WHERE user_id = :target_user_id;

-- @reactivate_account
-- params: {"target_user_id": 6}
UPDATE app_user SET account_status = 'active' WHERE user_id = :target_user_id;

-- ============================ 3.2 LOYALTY PROGRAM =====================

-- @company_create_program
-- params: {"company_id": 2, "program_name": "Anadolu Plus", "points_per_try": 1.0, "point_value": 0.05}
BEGIN;
INSERT INTO loyalty_program (company_id, program_name, points_per_try, point_value)
VALUES (:company_id, :program_name, :points_per_try, :point_value)
RETURNING program_id;                                -- -> :program_id
INSERT INTO loyalty_tier (program_id, tier_name, min_points, bonus_multiplier)
VALUES (:program_id, 'Bronze', 0, 1.00),
       (:program_id, 'Silver', 1500, 1.25),
       (:program_id, 'Gold',   4000, 1.50);
INSERT INTO tier_perk (program_id, tier_name, perk)
VALUES (:program_id, 'Gold', 'Free seat selection');
COMMIT;

-- @list_programs
-- params: {"customer_id": 4}
SELECT lp.program_id, lp.program_name, co.company_name, lp.points_per_try,
       STRING_AGG(lt.tier_name, ' > ' ORDER BY lt.min_points) AS tiers
FROM   loyalty_program lp
JOIN   company co      ON co.user_id     = lp.company_id
JOIN   loyalty_tier lt ON lt.program_id  = lp.program_id
WHERE  lp.is_active AND co.approval_status = 'approved'
  AND  NOT EXISTS (SELECT 1 FROM membership m
                   WHERE m.program_id = lp.program_id AND m.customer_id = :customer_id)
GROUP  BY lp.program_id, co.company_name
ORDER  BY co.company_name;

-- @enroll
-- params: {"customer_id": 4, "program_id": 2}
INSERT INTO membership (customer_id, program_id, tier_name)
SELECT :customer_id, :program_id, lt.tier_name
FROM   loyalty_tier lt
WHERE  lt.program_id = :program_id
ORDER  BY lt.min_points
LIMIT  1
RETURNING membership_no;

-- @loyalty_dashboard
-- params: {"customer_id": 4}
SELECT ms.membership_no, ms.program_name, ms.company_name, ms.tier_name,
       ms.points_balance, ms.lifetime_points,
       ROUND(ms.points_balance * ms.point_value, 2)            AS balance_value_try,
       nxt.tier_name                                           AS next_tier,
       nxt.min_points - ms.lifetime_points                     AS points_to_next_tier
FROM   v_membership_status ms
LEFT JOIN LATERAL (SELECT lt.tier_name, lt.min_points
                   FROM loyalty_tier lt
                   WHERE lt.program_id = ms.program_id
                     AND lt.min_points > ms.lifetime_points
                   ORDER BY lt.min_points
                   LIMIT 1) nxt ON TRUE
WHERE  ms.customer_id = :customer_id;

-- @tier_perks
-- params: {"program_id": 1, "tier_name": "Gold"}
SELECT perk FROM tier_perk
WHERE  program_id = :program_id AND tier_name = :tier_name
ORDER  BY perk;

-- @point_history
-- params: {"membership_no": 1}
SELECT pt.transaction_time, pt.transaction_type, pt.points, bk.pnr_code
FROM   point_transaction pt
LEFT JOIN booking bk ON bk.booking_id = pt.booking_id
WHERE  pt.membership_no = :membership_no
ORDER  BY pt.transaction_time DESC, pt.transaction_no DESC
LIMIT  20;

-- @earn_points
-- params: {"booking_id": 2}
INSERT INTO point_transaction (membership_no, transaction_no, booking_id, points, transaction_type)
SELECT m.membership_no,
       (SELECT COALESCE(MAX(transaction_no), 0) + 1
        FROM point_transaction WHERE membership_no = m.membership_no),
       bk.booking_id,
       FLOOR(SUM(tk.price_paid) * lp.points_per_try * lt.bonus_multiplier),
       'earn'
FROM   booking bk
JOIN   ticket tk          ON tk.booking_id  = bk.booking_id AND tk.ticket_status <> 'cancelled'
JOIN   trip t             ON t.trip_id      = tk.trip_id
JOIN   route r            ON r.route_id     = t.route_id
JOIN   loyalty_program lp ON lp.company_id  = r.company_id AND lp.is_active
JOIN   membership m       ON m.program_id   = lp.program_id AND m.customer_id = bk.customer_id
JOIN   loyalty_tier lt    ON lt.program_id  = m.program_id  AND lt.tier_name  = m.tier_name
WHERE  bk.booking_id = :booking_id AND bk.booking_status = 'confirmed'
GROUP  BY m.membership_no, bk.booking_id, lp.points_per_try, lt.bonus_multiplier;

-- @redeem_points
-- params: {"membership_no": 1, "booking_id": 2, "points": 500}
BEGIN;
INSERT INTO point_transaction (membership_no, transaction_no, booking_id, points, transaction_type)
SELECT :membership_no, COALESCE(MAX(transaction_no), 0) + 1, :booking_id, -:points, 'redeem'
FROM   point_transaction
WHERE  membership_no = :membership_no;      -- trg_check_redeem rejects it if the balance is too low
INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref)
SELECT :booking_id, :points * lp.point_value, 'charge', 'points',
       'PT-' || :membership_no || '-' || :booking_id
FROM   membership m JOIN loyalty_program lp ON lp.program_id = m.program_id
WHERE  m.membership_no = :membership_no;
COMMIT;

-- @program_report
-- params: {"company_id": 2}
SELECT lp.program_name, ms.tier_name,
       COUNT(*)                 AS members,
       SUM(ms.points_balance)   AS outstanding_points,
       SUM(ms.lifetime_points)  AS points_earned
FROM   loyalty_program lp
JOIN   v_membership_status ms ON ms.program_id = lp.program_id
WHERE  lp.company_id = :company_id
GROUP  BY lp.program_name, ms.tier_name
ORDER  BY lp.program_name, MIN(ms.lifetime_points);

-- ============================ 3.3 TRIP SEARCH AND BOOKING =============

-- @search_trips
-- params: {"origin_city": "Ankara", "destination_city": "Istanbul", "travel_date": "+10", "transport_type": null, "max_price": null, "max_hours": null, "company_id": null, "sort": "price"}
SELECT trip_id, trip_code, transport_type, company_name,
       origin_station, destination_station, departure_time, arrival_time,
       duration, min_price, available_seats
FROM   v_trip_search
WHERE  origin_city      = :origin_city
  AND  destination_city = :destination_city
  AND  departure_time::date = :travel_date
  AND  (CAST(:transport_type AS VARCHAR) IS NULL OR transport_type = :transport_type)
  AND  (CAST(:max_price AS NUMERIC)      IS NULL OR min_price <= :max_price)
  AND  (CAST(:max_hours AS INT)          IS NULL OR duration <= make_interval(hours => :max_hours))
  AND  (CAST(:company_id AS INT)         IS NULL OR company_id = :company_id)
ORDER  BY CASE WHEN :sort = 'price'    THEN min_price END,
          CASE WHEN :sort = 'duration' THEN duration  END,
          departure_time;

-- @trip_header
-- params: {"trip_id": 3}
SELECT t.trip_code, t.departure_time, t.arrival_time, t.arrival_time - t.departure_time AS duration,
       t.trip_status, os.station_name AS origin, ds.station_name AS destination,
       co.company_name, co.website, v.model AS vehicle_model,
       STRING_AGG(DISTINCT va.amenity, ', ') AS amenities,
       cp.policy_name,
       (SELECT ROUND(AVG(rv.rating), 1)
        FROM review rv JOIN trip t2 ON t2.trip_id = rv.trip_id
        JOIN route r2 ON r2.route_id = t2.route_id
        WHERE r2.company_id = co.user_id AND rv.moderation_action IS DISTINCT FROM 'hidden') AS company_rating
FROM   trip t
JOIN   route r   ON r.route_id     = t.route_id
JOIN   company co ON co.user_id    = r.company_id
JOIN   station os ON os.station_id = r.origin_station_id
JOIN   station ds ON ds.station_id = r.destination_station_id
JOIN   vehicle v  ON v.vehicle_id  = t.vehicle_id
JOIN   cancellation_policy cp ON cp.policy_id = t.policy_id
LEFT JOIN vehicle_amenity va ON va.vehicle_id = v.vehicle_id
WHERE  t.trip_id = :trip_id
GROUP  BY t.trip_id, os.station_name, ds.station_name, co.user_id, v.model, cp.policy_name;

-- @trip_schedule
-- params: {"trip_id": 1}
SELECT 0 AS stop_order, os.station_name, t.departure_time AS time
FROM   trip t JOIN route r ON r.route_id = t.route_id
JOIN   station os ON os.station_id = r.origin_station_id
WHERE  t.trip_id = :trip_id
UNION ALL
SELECT rs.stop_order, s.station_name,
       t.departure_time + make_interval(mins => rs.minutes_from_origin)
FROM   trip t JOIN route_stop rs ON rs.route_id = t.route_id
JOIN   station s ON s.station_id = rs.station_id
WHERE  t.trip_id = :trip_id
UNION ALL
SELECT 99, ds.station_name, t.arrival_time
FROM   trip t JOIN route r ON r.route_id = t.route_id
JOIN   station ds ON ds.station_id = r.destination_station_id
WHERE  t.trip_id = :trip_id
ORDER  BY stop_order;

-- @trip_fares
-- params: {"trip_id": 3}
SELECT fare_class, price, baggage_allowance, total_seats, available_seats
FROM   v_fare_availability
WHERE  trip_id = :trip_id
ORDER  BY price;

-- @seat_map
-- params: {"trip_id": 3}
SELECT s.seat_no, s.seat_class, s.seat_position,
       EXISTS (SELECT 1 FROM ticket tk
               WHERE tk.trip_id = t.trip_id
                 AND tk.seat_vehicle_id = s.vehicle_id AND tk.seat_no = s.seat_no
                 AND tk.ticket_status IN ('reserved', 'confirmed')) AS is_taken
FROM   trip t
JOIN   seat s ON s.vehicle_id = t.vehicle_id
WHERE  t.trip_id = :trip_id
ORDER  BY s.seat_class, s.seat_no;

-- @search_round_trip
-- params: {"origin_city": "Ankara", "destination_city": "Istanbul", "out_date": "+10", "return_date": "+14", "passengers": 1}
SELECT o.trip_id AS outbound_trip, o.company_name AS outbound_company, o.departure_time AS outbound_departure,
       r.trip_id AS return_trip,   r.company_name AS return_company,   r.departure_time AS return_departure,
       o.min_price + r.min_price   AS total_price
FROM   v_trip_search o
JOIN   v_trip_search r
       ON  r.origin_city      = o.destination_city
       AND r.destination_city = o.origin_city
       AND r.departure_time   > o.arrival_time
WHERE  o.origin_city      = :origin_city
  AND  o.destination_city = :destination_city
  AND  o.departure_time::date = :out_date
  AND  r.departure_time::date = :return_date
  AND  o.available_seats >= :passengers
  AND  r.available_seats >= :passengers
ORDER  BY total_price, o.departure_time;

-- @search_two_leg
-- params: {"origin_city": "Ankara", "destination_city": "Izmir", "travel_date": "+10", "passengers": 1, "min_connection_min": 45, "max_connection_min": 360}
SELECT l1.trip_id AS first_trip,  l1.trip_code AS first_code,  l1.destination_station AS first_arrives_at,
       l2.trip_id AS second_trip, l2.trip_code AS second_code, l2.origin_station AS second_departs_from,
       l1.destination_city                          AS connection_city,
       l2.departure_time - l1.arrival_time          AS connection_time,
       l1.min_price + l2.min_price                  AS total_price,
       l2.arrival_time - l1.departure_time          AS total_duration
FROM   v_trip_search l1
JOIN   v_trip_search l2 ON l2.origin_city = l1.destination_city
WHERE  l1.origin_city      = :origin_city
  AND  l2.destination_city = :destination_city
  AND  l1.departure_time::date = :travel_date
  -- a change of station inside the same city needs at least 2 hours
  AND  l2.departure_time >= l1.arrival_time
         + make_interval(mins => CASE WHEN l2.origin_station_id = l1.destination_station_id
                                      THEN :min_connection_min ELSE 120 END)
  AND  l2.departure_time <= l1.arrival_time + make_interval(mins => :max_connection_min)
  AND  l1.available_seats >= :passengers
  AND  l2.available_seats >= :passengers
ORDER  BY total_price, total_duration;

-- @check_discount
-- params: {"code": "STUDENT10", "subtotal": 2600, "trip_id": 1}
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

-- @create_booking
-- params: {"customer_id": 4, "pnr_code": "X7K2QA", "trip_type": "round_trip", "discount_id": 1, "discount_amount": 260, "out_trip": 1, "ret_trip": 2, "p1_first": "Jane", "p1_last": "Doe", "p1_birth": "1998-03-14", "p2_first": "Ali", "p2_last": "Doe", "p2_birth": "2015-06-01", "out_vehicle": 1, "ret_vehicle": 1, "amount": 2340, "transaction_ref": "TX-X7K2QA"}
BEGIN;
INSERT INTO booking (customer_id, pnr_code, trip_type, discount_id, discount_amount)
VALUES (:customer_id, :pnr_code, :trip_type, :discount_id, :discount_amount)
RETURNING booking_id;                                -- -> :booking_id
-- one ticket per passenger and segment (segment 1 = outbound, 2 = return);
-- trg_check_ticket verifies the seat and the free capacity of each fare;
-- price_paid is the fare minus the ticket's share of the discount
INSERT INTO ticket (booking_id, ticket_no, segment_no, trip_id, fare_class,
                    seat_vehicle_id, seat_no, passenger_first_name, passenger_last_name,
                    passenger_birth_date, passenger_type, price_paid)
SELECT :booking_id, x.ticket_no, x.segment_no, x.trip_id, 'economy', x.vehicle, x.seat_no,
       x.first_name, x.last_name, CAST(x.birth AS DATE), x.ptype,
       -- the booking discount is shared among the tickets in proportion to their fares
       ROUND(f.price - :discount_amount * f.price / SUM(f.price) OVER (), 2)
FROM  (VALUES (1, 1, :out_trip, :out_vehicle, '2A', :p1_first, :p1_last, :p1_birth, 'adult'),
              (2, 1, :out_trip, :out_vehicle, '2B', :p2_first, :p2_last, :p2_birth, 'child'),
              (3, 2, :ret_trip, :ret_vehicle, '2A', :p1_first, :p1_last, :p1_birth, 'adult'),
              (4, 2, :ret_trip, :ret_vehicle, '2B', :p2_first, :p2_last, :p2_birth, 'child'))
       AS x(ticket_no, segment_no, trip_id, vehicle, seat_no, first_name, last_name, birth, ptype)
JOIN   fare f ON f.trip_id = x.trip_id AND f.fare_class = 'economy';
INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref)
VALUES (:booking_id, :amount, 'charge', 'credit_card', :transaction_ref);
UPDATE booking SET booking_status = 'confirmed' WHERE booking_id = :booking_id;
UPDATE ticket  SET ticket_status  = 'confirmed' WHERE booking_id = :booking_id;
WITH n AS (
    INSERT INTO notification (user_id, title, message)
    VALUES (:customer_id, 'Booking confirmed', 'Your booking ' || :pnr_code || ' is confirmed.')
    RETURNING notification_id)
INSERT INTO booking_notification (notification_id, booking_id, event_type)
SELECT notification_id, :booking_id, 'confirmed' FROM n;
COMMIT;

-- @fill_trip
-- (test only: two more passengers make bus trip 1 full)
-- params: {}
INSERT INTO booking (customer_id, pnr_code, booking_status) VALUES (6, 'FULL01', 'confirmed');
INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no, passenger_first_name, passenger_last_name, passenger_birth_date, price_paid, ticket_status)
VALUES (3, 1, 1, 'economy', 1, '1A', 'Zeynep', 'Acar', '1995-11-20', 650, 'confirmed'),
       (3, 2, 1, 'economy', 1, '1B', 'Can',    'Acar', '1993-01-10', 650, 'confirmed');

-- @full_booking_rejected
-- params: {"expect_error": "fully booked"}
INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, passenger_first_name, passenger_last_name, passenger_birth_date, price_paid)
VALUES (3, 3, 1, 'economy', 'Extra', 'Person', '1990-01-01', 650);

-- @double_seat_rejected
-- params: {"expect_error": "ux_active_seat_per_trip"}
UPDATE ticket SET seat_no = '1A' WHERE booking_id = 3 AND ticket_no = 2;

-- @join_waitlist
-- params: {"customer_id": 5, "trip_id": 1, "fare_class": "economy", "requested_seats": 1}
INSERT INTO waitlist_entry (customer_id, trip_id, fare_class, requested_seats)
VALUES (:customer_id, :trip_id, :fare_class, :requested_seats)
RETURNING entry_id;

-- @waitlist_position
-- params: {"entry_id": 1}
SELECT COUNT(*) AS queue_position
FROM   waitlist_entry w, waitlist_entry me
WHERE  me.entry_id = :entry_id
  AND  w.trip_id = me.trip_id AND w.fare_class = me.fare_class
  AND  w.entry_status = 'waiting'
  AND  w.joined_at <= me.joined_at;

-- @my_reservations
-- params: {"customer_id": 4, "period": "active"}
SELECT bo.booking_id, bo.pnr_code, bo.trip_type, bo.booking_status, bo.total_price,
       bo.first_departure, bo.active_tickets
FROM   v_booking_overview bo
WHERE  bo.customer_id = :customer_id AND bo.period = :period
ORDER  BY bo.first_departure;

-- @reservation_tickets
-- params: {"booking_id": 2}
SELECT tk.ticket_no, tk.segment_no, tk.passenger_first_name || ' ' || tk.passenger_last_name AS passenger,
       t.trip_code, os.city || ' - ' || ds.city AS route, t.departure_time,
       tk.fare_class, tk.seat_no, tk.price_paid, tk.ticket_status
FROM   ticket tk
JOIN   trip t     ON t.trip_id      = tk.trip_id
JOIN   route r    ON r.route_id     = t.route_id
JOIN   station os ON os.station_id  = r.origin_station_id
JOIN   station ds ON ds.station_id  = r.destination_station_id
WHERE  tk.booking_id = :booking_id
ORDER  BY tk.segment_no, tk.ticket_no;

-- @refund_preview
-- params: {"booking_id": 2}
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
-- params: {"booking_id": 2, "customer_id": 4, "reason": "Change of plans"}
BEGIN;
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
COMMIT;
-- trg_after_cancellation: marks the tickets as cancelled (the seats become free),
-- closes the booking, notifies the customer and offers the seat to the waiting list

-- @waitlist_offers
-- params: {"customer_id": 5}
SELECT w.entry_id, w.trip_id, w.fare_class, w.entry_status, wn.response_deadline, n.message
FROM   waitlist_entry w
JOIN   waitlist_notification wn ON wn.entry_id = w.entry_id
JOIN   notification n           ON n.notification_id = wn.notification_id
WHERE  w.customer_id = :customer_id AND w.entry_status = 'offered'
  AND  wn.response_deadline > CURRENT_TIMESTAMP;

-- @accept_offer
-- (the customer books the released seat through the normal booking statements, then:)
-- params: {"entry_id": 1}
UPDATE waitlist_entry SET entry_status = 'booked'
WHERE  entry_id = :entry_id AND entry_status = 'offered';

-- @expire_offers
-- (run periodically: unanswered offers expire and the next customer is offered the seat)
UPDATE waitlist_entry w SET entry_status = 'expired'
FROM   waitlist_notification wn
WHERE  wn.entry_id = w.entry_id AND w.entry_status = 'offered'
  AND  wn.response_deadline < CURRENT_TIMESTAMP;

-- @company_cancels_trip
-- params: {"trip_id": 4, "company_user_id": 3, "reason": "Aircraft maintenance"}
INSERT INTO trip_cancellation (trip_id, issued_by, reason)
SELECT t.trip_id, :company_user_id, :reason
FROM   trip t JOIN route r ON r.route_id = t.route_id
WHERE  t.trip_id = :trip_id AND r.company_id = :company_user_id;

-- @report_popular_routes
SELECT route_name, company_name, tickets_sold, bookings, revenue
FROM   v_popular_routes
ORDER  BY tickets_sold DESC, revenue DESC
LIMIT  10;
