-- =====================================================================
-- Part E – loyalty sample data (loaded after seed.sql, see db/init.sh).
-- No hard-coded ids: everything is looked up by e-mail, program name or PNR.
--
-- Result (matches the wireframe loyalty_dashboard.png):
--   Jane  – Anadolu Club, Silver, lifetime 1170, balance 670
--           SkyMiles, Bronze, no points yet
--   Ali   – no membership (to demonstrate joining)
--
-- Jane's Anadolu Club history (Anadolu Club: 0.5 point per TRY, Silver from 1000 points):
--   X7K2QA  1300 TRY Bronze ×1.0  ->  +650                 lifetime  650   (booked day -35)
--   PAST01  600 TRY  Bronze ×1.0  ->  +300                 lifetime  950   (booked day -25)
--   K4M9PZ  redeem 500 points (= 50 TRY), then                         (booked day -10)
--           440 TRY  Bronze ×1.0  ->  +220                 lifetime 1170 -> Silver (trg_update_tier)
--   balance 650 + 300 - 500 + 220 = 670
-- The new bookings use two new PAST trips, so the seats of the future demo trips stay free.
-- =====================================================================

-- ------------------------------------------------------------ memberships
-- Anadolu Club first so that Jane's card is "membership #1" as in the wireframe.
INSERT INTO membership (customer_id, program_id, tier_name, enrollment_date)
SELECT u.user_id, lp.program_id, 'Bronze', CURRENT_DATE - 40
FROM   app_user u, loyalty_program lp
WHERE  u.email = 'jane@example.com' AND lp.program_name = 'Anadolu Club';

INSERT INTO membership (customer_id, program_id, tier_name, enrollment_date)
SELECT u.user_id, lp.program_id, 'Bronze', CURRENT_DATE - 12
FROM   app_user u, loyalty_program lp
WHERE  u.email = 'jane@example.com' AND lp.program_name = 'SkyMiles';

-- ------------------------------------------------------------ past trips
-- Inserted as 'scheduled' so trg_check_ticket accepts the tickets, set to 'completed' afterwards.
INSERT INTO trip (trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time)
SELECT 'AB-091', r.route_id, v.vehicle_id, p.policy_id,
       CURRENT_DATE - 30 + TIME '09:00', CURRENT_DATE - 30 + TIME '14:30'
FROM   route r, bus v, cancellation_policy p
WHERE  r.route_name = 'Ankara - Istanbul (bus)' AND v.plate_number = '06 ABC 123'
  AND  p.policy_name = 'Flexible bus';

INSERT INTO trip (trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time)
SELECT 'AB-292', r.route_id, v.vehicle_id, p.policy_id,
       CURRENT_DATE - 6 + TIME '16:00', CURRENT_DATE - 6 + TIME '21:30'
FROM   route r, bus v, cancellation_policy p
WHERE  r.route_name = 'Istanbul - Ankara (bus)' AND v.plate_number = '06 ABC 123'
  AND  p.policy_name = 'Flexible bus';

INSERT INTO fare (trip_id, fare_class, price, baggage_allowance)
SELECT trip_id, 'economy', 650, 20 FROM trip WHERE trip_code = 'AB-091';
INSERT INTO fare (trip_id, fare_class, price, baggage_allowance)
SELECT trip_id, 'economy', 440, 20 FROM trip WHERE trip_code = 'AB-292';

-- ------------------------------------------------------------ bookings
INSERT INTO booking (customer_id, pnr_code, booking_time, booking_status, trip_type)
SELECT user_id, 'X7K2QA', CURRENT_DATE - 35 + TIME '09:40', 'confirmed', 'one_way'
FROM   app_user WHERE email = 'jane@example.com';
INSERT INTO booking (customer_id, pnr_code, booking_time, booking_status, trip_type)
SELECT user_id, 'K4M9PZ', CURRENT_DATE - 10 + TIME '10:05', 'confirmed', 'one_way'
FROM   app_user WHERE email = 'jane@example.com';

-- X7K2QA: Jane and John Doe on AB-091 (2 × 650 TRY)
INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                    passenger_first_name, passenger_last_name, passenger_birth_date, price_paid, ticket_status)
SELECT b.booking_id, v.ticket_no, t.trip_id, 'economy', t.vehicle_id, v.seat_no,
       v.first_name, 'Doe', v.birth_date, 650, 'confirmed'
FROM   booking b, trip t,
       (VALUES (1, '1A', 'Jane', DATE '1998-03-14'),
               (2, '1B', 'John', DATE '1996-08-30')) v(ticket_no, seat_no, first_name, birth_date)
WHERE  b.pnr_code = 'X7K2QA' AND t.trip_code = 'AB-091';

-- K4M9PZ: Jane alone on AB-292 (440 TRY)
INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                    passenger_first_name, passenger_last_name, passenger_birth_date, price_paid, ticket_status)
SELECT b.booking_id, 1, t.trip_id, 'economy', t.vehicle_id, '2A', 'Jane', 'Doe', DATE '1998-03-14', 440, 'confirmed'
FROM   booking b, trip t
WHERE  b.pnr_code = 'K4M9PZ' AND t.trip_code = 'AB-292';

UPDATE ticket SET ticket_status = 'used'
WHERE  booking_id IN (SELECT booking_id FROM booking WHERE pnr_code IN ('X7K2QA', 'K4M9PZ'));
UPDATE trip SET trip_status = 'completed' WHERE trip_code IN ('AB-091', 'AB-292');

-- ------------------------------------------------------------ payments
INSERT INTO payment (booking_id, amount, payment_type, payment_method, payment_time, transaction_ref)
SELECT booking_id, 1300, 'charge', 'credit_card', booking_time, 'TX-X7K2QA'
FROM   booking WHERE pnr_code = 'X7K2QA';

-- K4M9PZ: 500 points × 0.10 TRY = 50 TRY paid with points, the rest by card
INSERT INTO payment (booking_id, amount, payment_type, payment_method, payment_time, transaction_ref)
SELECT b.booking_id, 50, 'charge', 'points', b.booking_time, 'PT-' || m.membership_no || '-' || b.booking_id
FROM   booking b, membership m
JOIN   loyalty_program lp ON lp.program_id = m.program_id AND lp.program_name = 'Anadolu Club'
JOIN   app_user u         ON u.user_id     = m.customer_id AND u.email = 'jane@example.com'
WHERE  b.pnr_code = 'K4M9PZ';
INSERT INTO payment (booking_id, amount, payment_type, payment_method, payment_time, transaction_ref)
SELECT booking_id, 390, 'charge', 'credit_card', booking_time, 'TX-K4M9PZ'
FROM   booking WHERE pnr_code = 'K4M9PZ';

-- ------------------------------------------------------------ point transactions
-- One statement in time order: row-level triggers see the rows inserted before them, so
-- trg_check_redeem checks the balance and trg_update_tier sets the tier exactly as in the app.
INSERT INTO point_transaction (membership_no, transaction_no, booking_id, points, transaction_type, transaction_time)
SELECT m.membership_no, v.transaction_no, b.booking_id, v.points, v.transaction_type, b.booking_time + v.after
FROM   membership m
JOIN   loyalty_program lp ON lp.program_id = m.program_id AND lp.program_name = 'Anadolu Club'
JOIN   app_user u         ON u.user_id     = m.customer_id AND u.email = 'jane@example.com'
CROSS JOIN (VALUES (1, 'X7K2QA',  650, 'earn',   INTERVAL '1 minute'),
                   (2, 'PAST01',  300, 'earn',   INTERVAL '1 minute'),
                   (3, 'K4M9PZ', -500, 'redeem', INTERVAL '0 minutes'),
                   (4, 'K4M9PZ',  220, 'earn',   INTERVAL '1 minute'))
           v(transaction_no, pnr, points, transaction_type, after)
JOIN   booking b ON b.pnr_code = v.pnr
ORDER  BY v.transaction_no;
