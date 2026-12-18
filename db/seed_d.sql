-- =====================================================================
-- Part D sample data: a train company, its network, a pending company.
-- No ids are hard-coded (everything is looked up), so the file works after the other seeds.
-- All demo passwords are Demo1234! (the hash is copied from the admin account of seed.sql).
-- =====================================================================

-- a third, approved company: Rail Express (train) ---------------------------------------------------
INSERT INTO app_user (email, password_hash, account_status)
SELECT 'ops@railexpress.com', password_hash, 'active' FROM app_user WHERE email = 'admin@mttbms.com';
INSERT INTO company (user_id, company_name, tax_number, street, city, country, website,
                     approval_status, approved_by, approval_date)
SELECT u.user_id, 'Rail Express', '4444444444', 'Talatpasa Blv. 1', 'Ankara', 'Turkey', 'railexpress.com',
       'approved', a.user_id, CURRENT_DATE - 20
FROM   app_user u, app_user a
WHERE  u.email = 'ops@railexpress.com' AND a.email = 'admin@mttbms.com';
INSERT INTO user_phone (user_id, phone_number)
SELECT user_id, '+903124440000' FROM app_user WHERE email = 'ops@railexpress.com';

-- a company waiting for approval (for the administrator's approval page) ---------------------------------
INSERT INTO app_user (email, password_hash, account_status)
SELECT 'info@egeexpress.com', password_hash, 'pending' FROM app_user WHERE email = 'admin@mttbms.com';
INSERT INTO company (user_id, company_name, tax_number, street, city, country, website)
SELECT user_id, 'Ege Express', '3333333333', 'Alsancak 3', 'Izmir', 'Turkey', 'egeexpress.com'
FROM   app_user WHERE email = 'info@egeexpress.com';

-- train stations -----------------------------------------------------------------------------------
INSERT INTO station (station_name, station_code, station_type, city, country) VALUES
 ('Ankara YHT Gari',       'ANK-T', 'train_station', 'Ankara',    'Turkey'),
 ('Eskisehir Gari',        'ESK-T', 'train_station', 'Eskisehir', 'Turkey'),
 ('Istanbul Sogutlucesme', 'IST-T', 'train_station', 'Istanbul',  'Turkey');

-- route Ankara -> Istanbul with a stop in Eskisehir, and the way back ----------------------------------
INSERT INTO route (company_id, origin_station_id, destination_station_id, route_name, distance_km)
SELECT c.user_id, o.station_id, d.station_id, x.name, 533
FROM   company c,
       (VALUES ('ANK-T', 'IST-T', 'Ankara - Istanbul (YHT)'), ('IST-T', 'ANK-T', 'Istanbul - Ankara (YHT)')) x(o, d, name)
JOIN   station o ON o.station_code = x.o
JOIN   station d ON d.station_code = x.d
WHERE  c.company_name = 'Rail Express';
INSERT INTO route_stop (route_id, station_id, stop_order, minutes_from_origin)
SELECT r.route_id, s.station_id, 1, 90
FROM   route r, station s
WHERE  r.route_name IN ('Ankara - Istanbul (YHT)', 'Istanbul - Ankara (YHT)') AND s.station_code = 'ESK-T';

-- a high-speed train: business rows 1-2 (ABC), economy rows 3-12 (ABCD) = 46 seats ------------------------
INSERT INTO vehicle (company_id, model, manufacture_year)
SELECT user_id, 'Siemens Velaro TR', 2019 FROM company WHERE company_name = 'Rail Express';
INSERT INTO train (vehicle_id, train_code, wagon_count)
SELECT v.vehicle_id, 'YHT-01', 8 FROM vehicle v JOIN company c ON c.user_id = v.company_id
WHERE  c.company_name = 'Rail Express';
INSERT INTO seat (vehicle_id, seat_no, seat_class, seat_position)
SELECT t.vehicle_id, r || l, CASE WHEN r <= 2 THEN 'business' ELSE 'economy' END,
       CASE WHEN l = 'A' OR (r <= 2 AND l = 'C') OR (r > 2 AND l = 'D') THEN 'window' ELSE 'aisle' END
FROM   train t, generate_series(1, 12) r, unnest(ARRAY['A', 'B', 'C', 'D']) l
WHERE  t.train_code = 'YHT-01' AND NOT (r <= 2 AND l = 'D');
INSERT INTO vehicle_amenity (vehicle_id, amenity)
SELECT t.vehicle_id, a FROM train t, unnest(ARRAY['Wi-Fi', 'Dining car', 'Power outlets']) a
WHERE  t.train_code = 'YHT-01';

-- cancellation policy ---------------------------------------------------------------------------------
INSERT INTO cancellation_policy (company_id, policy_name, description)
SELECT user_id, 'Rail flexible', 'Full refund until 24 h before departure, 50% until 2 h (fee 20 TRY)'
FROM   company WHERE company_name = 'Rail Express';
INSERT INTO policy_rule (policy_id, rule_no, min_hours_before, refund_percentage, cancellation_fee)
SELECT p.policy_id, x.no, x.h, x.pct, x.fee
FROM   cancellation_policy p, (VALUES (1, 24, 100, 0), (2, 2, 50, 20)) x(no, h, pct, fee)
WHERE  p.policy_name = 'Rail flexible';

-- trips: Ankara -> Istanbul on days +11, +12, +13 at 09:00 and back on day +11 at 17:00 --------------------
-- (no trips on +10 / +14, the days the other parts' tests use)
INSERT INTO trip (trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time)
SELECT x.code, r.route_id, t.vehicle_id, p.policy_id,
       CURRENT_DATE + x.d + x.dep, CURRENT_DATE + x.d + x.dep + INTERVAL '4 hours 15 minutes'
FROM   (VALUES ('RX-111', 11, TIME '09:00', 'Ankara - Istanbul (YHT)'),
               ('RX-121', 12, TIME '09:00', 'Ankara - Istanbul (YHT)'),
               ('RX-131', 13, TIME '09:00', 'Ankara - Istanbul (YHT)'),
               ('RX-112', 11, TIME '17:00', 'Istanbul - Ankara (YHT)')) x(code, d, dep, route)
JOIN   route r ON r.route_name = x.route
CROSS JOIN train t
CROSS JOIN cancellation_policy p
WHERE  t.train_code = 'YHT-01' AND p.policy_name = 'Rail flexible';
-- a trip that ran yesterday but was not marked completed yet (for "Mark completed")
INSERT INTO trip (trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time)
SELECT 'RX-091', r.route_id, t.vehicle_id, p.policy_id,
       CURRENT_DATE - 1 + TIME '09:00', CURRENT_DATE - 1 + TIME '13:15'
FROM   route r, train t, cancellation_policy p
WHERE  r.route_name = 'Ankara - Istanbul (YHT)' AND t.train_code = 'YHT-01' AND p.policy_name = 'Rail flexible';

INSERT INTO fare (trip_id, fare_class, price, baggage_allowance)
SELECT t.trip_id, f.cls, f.price, f.bag
FROM   trip t, (VALUES ('economy', 450, 20), ('business', 900, 30)) f(cls, price, bag)
WHERE  t.trip_code LIKE 'RX-%';

-- a discount code -------------------------------------------------------------------------------------
INSERT INTO discount (company_id, code, discount_type, discount_value, valid_from, valid_until, min_purchase, usage_limit)
SELECT user_id, 'RAIL20', 'percent', 20, CURRENT_DATE - 2, CURRENT_DATE + 45, 500, 100
FROM   company WHERE company_name = 'Rail Express';

-- Zeynep has booked two seats on RX-111 (for the passenger list and the trip-cancellation demo) ------------
INSERT INTO booking (customer_id, pnr_code, booking_time, booking_status, trip_type)
SELECT user_id, 'RAIL01', CURRENT_TIMESTAMP - INTERVAL '2 days', 'pending', 'one_way'
FROM   app_user WHERE email = 'zeynep@example.com';
INSERT INTO ticket (booking_id, ticket_no, segment_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                    passenger_first_name, passenger_last_name, passenger_birth_date, passenger_type, price_paid)
SELECT b.booking_id, x.no, 1, t.trip_id, 'economy', t.vehicle_id, x.seat, x.fn, 'Acar', CAST(x.birth AS DATE), x.ptype, 450
FROM   booking b, trip t,
       (VALUES (1, '5A', 'Zeynep', '1995-11-20', 'adult'), (2, '5B', 'Can', '1993-01-10', 'adult')) x(no, seat, fn, birth, ptype)
WHERE  b.pnr_code = 'RAIL01' AND t.trip_code = 'RX-111';
INSERT INTO payment (booking_id, amount, payment_type, payment_method, payment_time, transaction_ref)
SELECT booking_id, 900, 'charge', 'credit_card', booking_time, 'TX-RAIL01' FROM booking WHERE pnr_code = 'RAIL01';
UPDATE booking SET booking_status = 'confirmed' WHERE pnr_code = 'RAIL01';
UPDATE ticket  SET ticket_status  = 'confirmed'
WHERE  booking_id = (SELECT booking_id FROM booking WHERE pnr_code = 'RAIL01');
