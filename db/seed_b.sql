-- Part B: extra sample data for trip search and reviews (loaded after seed.sql).
-- Ids are never hard-coded; rows are looked up by e-mail, code or name.
-- Days +10 and +14 are left alone: the tests rely on the trips of seed.sql on those days.

-- ------------------------------------------------------------ network and fleet
INSERT INTO station (station_name, station_code, station_type, city, country)
VALUES ('Izmir Otogar', 'IZM-B', 'bus_terminal', 'Izmir', 'Turkey');

INSERT INTO route (company_id, origin_station_id, destination_station_id, route_name, distance_km)
SELECT u.user_id, o.station_id, d.station_id, 'Istanbul - Izmir (bus)', 480
FROM   app_user u, station o, station d
WHERE  u.email = 'ops@anadolubus.com' AND o.station_code = 'IST-B' AND d.station_code = 'IZM-B';

WITH v AS (
    INSERT INTO vehicle (company_id, model, manufacture_year)
    SELECT user_id, 'Temsa Maraton', 2023 FROM app_user WHERE email = 'ops@anadolubus.com'
    RETURNING vehicle_id
)
INSERT INTO bus (vehicle_id, plate_number, bus_class)
SELECT vehicle_id, '06 AB 202', 'standard' FROM v;

INSERT INTO vehicle_amenity (vehicle_id, amenity)
SELECT b.vehicle_id, a.amenity
FROM   bus b, (VALUES ('wifi'), ('air conditioning')) AS a(amenity)
WHERE  b.plate_number = '06 AB 202';

-- 40 seats: 1A ... 10D
INSERT INTO seat (vehicle_id, seat_no, seat_class, seat_position)
SELECT b.vehicle_id, n.row_no || l.letter, 'economy', l.seat_position
FROM   bus b,
       generate_series(1, 10) AS n(row_no),
       (VALUES ('A', 'window'), ('B', 'aisle'), ('C', 'aisle'), ('D', 'window')) AS l(letter, seat_position)
WHERE  b.plate_number = '06 AB 202';

-- ------------------------------------------------------------ trips
-- Two-leg Ankara -> Izmir on day +11: AB-105 arrives at Istanbul Esenler at 13:30.
--   SK-403 leaves Istanbul Airport after  60 min: rejected (a station change needs 2 hours)
--   SK-405 leaves Istanbul Airport after 150 min: valid
WITH new_trip (trip_code, route_name, vehicle_code, policy_name, day_no, dep, arr) AS (VALUES
    ('AB-104', 'Ankara - Istanbul (bus)', '06 AB 202', 'Flexible bus', -15, TIME '08:00', TIME '13:30'),
    ('AB-105', 'Ankara - Istanbul (bus)', '06 AB 202', 'Flexible bus',  11, TIME '08:00', TIME '13:30'),
    ('AB-107', 'Istanbul - Izmir (bus)',  '06 AB 202', 'Flexible bus',  12, TIME '09:00', TIME '17:00'),
    ('AB-109', 'Ankara - Istanbul (bus)', '06 AB 202', 'Flexible bus',  13, TIME '08:00', TIME '13:30'),
    ('AB-206', 'Istanbul - Ankara (bus)', '06 AB 202', 'Flexible bus',  15, TIME '16:00', TIME '21:30'),
    ('SK-403', 'Istanbul - Izmir (air)',  'TC-SKA',    'Standard air',  11, TIME '14:30', TIME '15:40'),
    ('SK-405', 'Istanbul - Izmir (air)',  'TC-SKA',    'Standard air',  11, TIME '16:00', TIME '17:10'),
    ('SK-303', 'Ankara - Istanbul (air)', 'TC-SKA',    'Standard air',  12, TIME '09:00', TIME '10:15')
)
INSERT INTO trip (trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time)
SELECT n.trip_code, r.route_id, v.vehicle_id, p.policy_id,
       CURRENT_DATE + n.day_no + n.dep, CURRENT_DATE + n.day_no + n.arr
FROM   new_trip n
JOIN   route r    ON r.route_name = n.route_name
JOIN   vehicle v  ON v.company_id = r.company_id
LEFT JOIN bus b      ON b.vehicle_id = v.vehicle_id
LEFT JOIN aircraft a ON a.vehicle_id = v.vehicle_id
JOIN   cancellation_policy p ON p.company_id = r.company_id AND p.policy_name = n.policy_name
WHERE  n.vehicle_code = COALESCE(b.plate_number, a.tail_number);

INSERT INTO fare (trip_id, fare_class, price, baggage_allowance)
SELECT t.trip_id, f.fare_class, f.price, f.baggage_allowance
FROM   (VALUES
    ('AB-104', 'economy',   580, 20),
    ('AB-105', 'economy',   620, 20),
    ('AB-107', 'economy',   700, 20),
    ('AB-109', 'economy',   590, 20),
    ('AB-206', 'economy',   640, 20),
    ('SK-403', 'economy',   950, 15), ('SK-403', 'business', 2400, 30),
    ('SK-405', 'economy',  1150, 15), ('SK-405', 'business', 2700, 30),
    ('SK-303', 'economy',  1250, 15), ('SK-303', 'business', 2900, 30)
) AS f(trip_code, fare_class, price, baggage_allowance)
JOIN   trip t ON t.trip_code = f.trip_code;

-- ------------------------------------------------------------ past trips of Ali and Zeynep
-- trg_check_ticket only accepts tickets for open trips, so AB-103 is reopened for a moment.
UPDATE trip SET trip_status = 'scheduled' WHERE trip_code = 'AB-103';

INSERT INTO booking (customer_id, pnr_code, booking_time, booking_status, trip_type)
SELECT u.user_id, p.pnr_code, CURRENT_DATE - p.days_ago, 'confirmed', 'one_way'
FROM   (VALUES ('ali@example.com',    'PASTB1', 26), ('zeynep@example.com', 'PASTB2', 24),
               ('ali@example.com',    'PASTB3', 18), ('zeynep@example.com', 'PASTB4', 17)
       ) AS p(email, pnr_code, days_ago)
JOIN   app_user u ON u.email = p.email;

INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                    passenger_first_name, passenger_last_name, passenger_birth_date, price_paid, ticket_status)
SELECT bk.booking_id, 1, t.trip_id, f.fare_class, t.vehicle_id, x.seat_no,
       c.first_name, c.last_name, c.date_of_birth, f.price, 'confirmed'
FROM   (VALUES ('PASTB1', 'AB-103', '1B'), ('PASTB2', 'AB-103', '2A'),
               ('PASTB3', 'AB-104', '3A'), ('PASTB4', 'AB-104', '3D')) AS x(pnr_code, trip_code, seat_no)
JOIN   booking  bk ON bk.pnr_code = x.pnr_code
JOIN   customer c  ON c.user_id   = bk.customer_id
JOIN   trip     t  ON t.trip_code = x.trip_code
JOIN   fare     f  ON f.trip_id   = t.trip_id AND f.fare_class = 'economy';

INSERT INTO payment (booking_id, amount, payment_type, payment_method, payment_time, transaction_ref)
SELECT bk.booking_id, tk.price_paid, 'charge', 'credit_card', bk.booking_time, 'TX-' || bk.pnr_code
FROM   booking bk JOIN ticket tk ON tk.booking_id = bk.booking_id
WHERE  bk.pnr_code IN ('PASTB1', 'PASTB2', 'PASTB3', 'PASTB4');

UPDATE ticket SET ticket_status = 'used'
WHERE  booking_id IN (SELECT booking_id FROM booking
                      WHERE pnr_code IN ('PASTB1', 'PASTB2', 'PASTB3', 'PASTB4'));
UPDATE trip SET trip_status = 'completed' WHERE trip_code IN ('AB-103', 'AB-104');

-- ------------------------------------------------------------ reviews
-- Jane has no review on purpose: she writes one on AB-103 in the tests and the demo.
-- Reviews without an action are still waiting in the administrator's moderation queue.
INSERT INTO review (customer_id, trip_id, rating, comment, review_date,
                    moderated_by, moderation_action, moderated_at)
SELECT u.user_id, t.trip_id, x.rating, x.comment, t.arrival_time + INTERVAL '1 day',
       m.user_id, x.moderation_action,
       CASE WHEN m.user_id IS NOT NULL THEN t.arrival_time + INTERVAL '2 days' END
FROM   (VALUES
    ('ali@example.com',    'AB-103', 5, 'On time and very comfortable seats.',       'approved'),
    ('zeynep@example.com', 'AB-103', 4, 'Friendly crew, but the wifi was slow.',     'approved'),
    ('ali@example.com',    'AB-104', 3, 'We left 20 minutes late.',                  NULL),
    ('zeynep@example.com', 'AB-104', 5, 'Clean bus and a smooth ride.',              NULL)
) AS x(email, trip_code, rating, comment, moderation_action)
JOIN   app_user u ON u.email = x.email
JOIN   trip t     ON t.trip_code = x.trip_code
LEFT JOIN app_user m ON m.email = 'admin@mttbms.com' AND x.moderation_action IS NOT NULL;
