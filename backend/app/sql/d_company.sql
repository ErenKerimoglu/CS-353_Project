-- =====================================================================
-- Part D – named queries. One statement per "-- @id" block, parameters as :name.
-- Ids must be unique across all files (the app refuses to start otherwise).
-- =====================================================================

-- Every statement on company data filters by :company_id, which the API always takes from the session.

-- ===================================================================== stations (shared by all companies)

-- @list_stations
SELECT station_id, station_name, station_code, station_type, city, country
FROM   station
WHERE  CAST(:city AS TEXT) IS NULL OR city ILIKE :city
ORDER  BY city, station_name;

-- @insert_station
INSERT INTO station (station_name, station_code, station_type, city, country)
VALUES (:station_name, :station_code, :station_type, :city, :country)
RETURNING station_id, station_name, station_code, station_type, city, country;

-- ===================================================================== routes and stops

-- @company_routes
SELECT r.route_id, r.route_name, r.distance_km,
       os.station_id AS origin_station_id, os.station_name AS origin_station, os.city AS origin_city,
       ds.station_id AS destination_station_id, ds.station_name AS destination_station, ds.city AS destination_city,
       (SELECT COUNT(*) FROM route_stop rs WHERE rs.route_id = r.route_id) AS stop_count,
       (SELECT COUNT(*) FROM trip t WHERE t.route_id = r.route_id)         AS trip_count
FROM   route r
JOIN   station os ON os.station_id = r.origin_station_id
JOIN   station ds ON ds.station_id = r.destination_station_id
WHERE  r.company_id = :company_id
ORDER  BY r.route_name;

-- @company_route
SELECT r.route_id, r.route_name, r.distance_km,
       os.station_id AS origin_station_id, os.station_name AS origin_station, os.city AS origin_city,
       ds.station_id AS destination_station_id, ds.station_name AS destination_station, ds.city AS destination_city,
       EXISTS (SELECT 1 FROM trip t WHERE t.route_id = r.route_id) AS has_trips
FROM   route r
JOIN   station os ON os.station_id = r.origin_station_id
JOIN   station ds ON ds.station_id = r.destination_station_id
WHERE  r.route_id = :route_id AND r.company_id = :company_id;

-- @route_stops
SELECT rs.stop_order, rs.station_id, s.station_name, s.city, rs.minutes_from_origin
FROM   route_stop rs
JOIN   station s ON s.station_id = rs.station_id
WHERE  rs.route_id = :route_id
ORDER  BY rs.stop_order;

-- @insert_route
INSERT INTO route (company_id, origin_station_id, destination_station_id, route_name, distance_km)
VALUES (:company_id, :origin_station_id, :destination_station_id, :route_name, :distance_km)
RETURNING route_id;

-- @insert_route_stop
INSERT INTO route_stop (route_id, station_id, stop_order, minutes_from_origin)
VALUES (:route_id, :station_id, :stop_order, :minutes_from_origin);

-- @delete_route_stops
DELETE FROM route_stop WHERE route_id = :route_id;

-- ===================================================================== vehicles and seats

-- @company_vehicles
SELECT v.vehicle_id, v.model, v.manufacture_year,
       CASE WHEN b.vehicle_id IS NOT NULL THEN 'bus'
            WHEN tr.vehicle_id IS NOT NULL THEN 'train' ELSE 'aircraft' END        AS type,
       COALESCE(b.plate_number, tr.train_code, a.tail_number)                      AS identifier,
       b.bus_class, tr.wagon_count, a.aircraft_type,
       (SELECT COUNT(*) FROM seat s WHERE s.vehicle_id = v.vehicle_id AND s.seat_class = 'economy')  AS economy_seats,
       (SELECT COUNT(*) FROM seat s WHERE s.vehicle_id = v.vehicle_id AND s.seat_class = 'business') AS business_seats,
       (SELECT COUNT(*) FROM seat s WHERE s.vehicle_id = v.vehicle_id AND s.seat_class = 'first')    AS first_seats,
       COALESCE((SELECT ARRAY_AGG(va.amenity ORDER BY va.amenity)
                 FROM vehicle_amenity va WHERE va.vehicle_id = v.vehicle_id), '{}')  AS amenities,
       (SELECT COUNT(*) FROM trip t WHERE t.vehicle_id = v.vehicle_id
          AND t.trip_status IN ('scheduled', 'delayed') AND t.departure_time > CURRENT_TIMESTAMP) AS upcoming_trips
FROM   vehicle v
LEFT JOIN bus      b  ON b.vehicle_id  = v.vehicle_id
LEFT JOIN train    tr ON tr.vehicle_id = v.vehicle_id
LEFT JOIN aircraft a  ON a.vehicle_id  = v.vehicle_id
WHERE  v.company_id = :company_id
ORDER  BY type, v.model, v.vehicle_id;

-- @owns_vehicle
SELECT vehicle_id FROM vehicle WHERE vehicle_id = :vehicle_id AND company_id = :company_id;

-- @vehicle_seats
SELECT s.seat_no, s.seat_class, s.seat_position
FROM   seat s
JOIN   vehicle v ON v.vehicle_id = s.vehicle_id
WHERE  s.vehicle_id = :vehicle_id AND v.company_id = :company_id
ORDER  BY s.seat_no;

-- @vehicle_seat_classes
SELECT seat_class, COUNT(*) AS seats FROM seat WHERE vehicle_id = :vehicle_id GROUP BY seat_class;

-- @insert_vehicle
INSERT INTO vehicle (company_id, model, manufacture_year)
VALUES (:company_id, :model, :manufacture_year)
RETURNING vehicle_id;

-- @insert_bus
INSERT INTO bus (vehicle_id, plate_number, bus_class) VALUES (:vehicle_id, :plate_number, :bus_class);

-- @insert_train
INSERT INTO train (vehicle_id, train_code, wagon_count) VALUES (:vehicle_id, :train_code, :wagon_count);

-- @insert_aircraft
INSERT INTO aircraft (vehicle_id, tail_number, aircraft_type) VALUES (:vehicle_id, :tail_number, :aircraft_type);

-- @insert_seat
INSERT INTO seat (vehicle_id, seat_no, seat_class, seat_position)
VALUES (:vehicle_id, :seat_no, :seat_class, :seat_position);

-- @insert_amenity
INSERT INTO vehicle_amenity (vehicle_id, amenity) VALUES (:vehicle_id, :amenity);

-- @delete_amenities
DELETE FROM vehicle_amenity WHERE vehicle_id = :vehicle_id;

-- ===================================================================== cancellation policies

-- @company_policies
SELECT cp.policy_id, cp.policy_name, cp.description,
       COALESCE((SELECT JSON_AGG(JSON_BUILD_OBJECT('rule_no', pr.rule_no, 'min_hours_before', pr.min_hours_before,
                                                   'refund_percentage', pr.refund_percentage,
                                                   'cancellation_fee', pr.cancellation_fee)
                                 ORDER BY pr.min_hours_before DESC)
                 FROM policy_rule pr WHERE pr.policy_id = cp.policy_id), '[]') AS rules,
       (SELECT COUNT(*) FROM trip t WHERE t.policy_id = cp.policy_id)  AS trip_count
FROM   cancellation_policy cp
WHERE  cp.company_id = :company_id
ORDER  BY cp.policy_name;

-- @owns_policy
SELECT policy_id FROM cancellation_policy WHERE policy_id = :policy_id AND company_id = :company_id;

-- @insert_policy
INSERT INTO cancellation_policy (company_id, policy_name, description)
VALUES (:company_id, :policy_name, :description)
RETURNING policy_id;

-- @insert_policy_rule
INSERT INTO policy_rule (policy_id, rule_no, min_hours_before, refund_percentage, cancellation_fee)
VALUES (:policy_id, :rule_no, :min_hours_before, :refund_percentage, :cancellation_fee);

-- ===================================================================== trips and fares

-- @company_trips
-- status: upcoming = open for booking; past = departed or completed; cancelled
SELECT t.trip_id, t.trip_code, t.departure_time, t.arrival_time, t.trip_status,
       t.arrival_time - t.departure_time                       AS duration_min,
       r.route_id, r.route_name, os.city AS origin_city, ds.city AS destination_city,
       v.vehicle_id, v.model AS vehicle_model,
       COALESCE((SELECT SUM(fa.sold_seats)  FROM v_fare_availability fa WHERE fa.trip_id = t.trip_id), 0) AS sold_seats,
       COALESCE((SELECT SUM(fa.total_seats) FROM v_fare_availability fa WHERE fa.trip_id = t.trip_id), 0) AS total_seats,
       COALESCE((SELECT SUM(tk.price_paid) FROM ticket tk
                 WHERE tk.trip_id = t.trip_id AND tk.ticket_status <> 'cancelled'), 0)                     AS revenue
FROM   trip t
JOIN   route r    ON r.route_id     = t.route_id
JOIN   station os ON os.station_id  = r.origin_station_id
JOIN   station ds ON ds.station_id  = r.destination_station_id
JOIN   vehicle v  ON v.vehicle_id   = t.vehicle_id
WHERE  r.company_id = :company_id
  AND  CASE :status
         WHEN 'upcoming'  THEN t.trip_status IN ('scheduled', 'delayed') AND t.arrival_time > CURRENT_TIMESTAMP
         WHEN 'past'      THEN t.trip_status = 'completed'
                               OR (t.trip_status IN ('scheduled', 'delayed') AND t.arrival_time <= CURRENT_TIMESTAMP)
         WHEN 'cancelled' THEN t.trip_status = 'cancelled'
       END
ORDER  BY CASE WHEN :status = 'upcoming' THEN t.departure_time END ASC,
          t.departure_time DESC
LIMIT  :limit;

-- @company_trip
SELECT t.trip_id, t.trip_code, t.departure_time, t.arrival_time, t.trip_status,
       t.arrival_time - t.departure_time AS duration_min,
       t.departure_time > CURRENT_TIMESTAMP AS is_future,
       t.arrival_time  <= CURRENT_TIMESTAMP AS has_arrived,
       r.route_id, r.route_name, os.station_name AS origin_station, ds.station_name AS destination_station,
       v.vehicle_id, v.model AS vehicle_model, cp.policy_id, cp.policy_name,
       tc.cancel_time, tc.reason AS cancel_reason
FROM   trip t
JOIN   route r    ON r.route_id     = t.route_id
JOIN   station os ON os.station_id  = r.origin_station_id
JOIN   station ds ON ds.station_id  = r.destination_station_id
JOIN   vehicle v  ON v.vehicle_id   = t.vehicle_id
JOIN   cancellation_policy cp ON cp.policy_id = t.policy_id
LEFT JOIN trip_cancellation tc ON tc.trip_id = t.trip_id
WHERE  t.trip_id = :trip_id AND r.company_id = :company_id;

-- @company_trip_fares
SELECT fare_class, price, baggage_allowance, total_seats, sold_seats, available_seats
FROM   v_fare_availability
WHERE  trip_id = :trip_id
ORDER  BY price;

-- @owns_route
SELECT route_id FROM route WHERE route_id = :route_id AND company_id = :company_id;

-- @insert_trip
INSERT INTO trip (trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time)
VALUES (:trip_code, :route_id, :vehicle_id, :policy_id, :departure_time, :arrival_time)
RETURNING trip_id;

-- @insert_fare
INSERT INTO fare (trip_id, fare_class, price, baggage_allowance)
VALUES (:trip_id, :fare_class, :price, :baggage_allowance);

-- @update_fare_price
UPDATE fare f
SET    price = :price
FROM   trip t, route r
WHERE  f.trip_id = :trip_id AND f.fare_class = :fare_class
  AND  t.trip_id = f.trip_id AND r.route_id = t.route_id AND r.company_id = :company_id
  AND  t.trip_status IN ('scheduled', 'delayed') AND t.departure_time > CURRENT_TIMESTAMP
RETURNING f.fare_class, f.price;

-- @delay_trip
UPDATE trip t
SET    departure_time = :new_departure_time, arrival_time = :new_arrival_time, trip_status = 'delayed'
FROM   route r
WHERE  t.trip_id = :trip_id AND r.route_id = t.route_id AND r.company_id = :company_id
  AND  t.trip_status IN ('scheduled', 'delayed')
RETURNING t.trip_id, t.trip_code, t.departure_time, t.arrival_time, t.trip_status;

-- @notify_trip_delayed
-- one booking_notification ('trip_delayed') per booking that has an active ticket on the trip;
-- the notification ids are drawn first so that both inserts use the same id
WITH b AS (
    SELECT nextval('notification_notification_id_seq') AS nid, x.*
    FROM  (SELECT DISTINCT bk.booking_id, bk.customer_id, bk.pnr_code
           FROM   booking bk JOIN ticket tk ON tk.booking_id = bk.booking_id
           WHERE  tk.trip_id = :trip_id AND tk.ticket_status IN ('reserved', 'confirmed')) x),
n AS (
    INSERT INTO notification (notification_id, user_id, title, message)
    SELECT nid, customer_id, 'Trip delayed',
           'Trip ' || :trip_code || ' of your booking ' || pnr_code || ' now departs on '
           || to_char(CAST(:new_departure_time AS TIMESTAMP), 'DD Mon YYYY "at" HH24:MI') || '.'
    FROM   b
    RETURNING notification_id)
INSERT INTO booking_notification (notification_id, booking_id, event_type)
SELECT b.nid, b.booking_id, 'trip_delayed' FROM b JOIN n ON n.notification_id = b.nid
RETURNING booking_id;

-- @complete_trip
UPDATE trip t
SET    trip_status = 'completed'
FROM   route r
WHERE  t.trip_id = :trip_id AND r.route_id = t.route_id AND r.company_id = :company_id
  AND  t.trip_status IN ('scheduled', 'delayed') AND t.arrival_time <= CURRENT_TIMESTAMP
RETURNING t.trip_id;

-- @use_tickets
UPDATE ticket SET ticket_status = 'used'
WHERE  trip_id = :trip_id AND ticket_status IN ('reserved', 'confirmed')
RETURNING booking_id;

-- @complete_bookings
-- a booking whose tickets are all used or cancelled (and at least one used) is completed
UPDATE booking bk SET booking_status = 'completed'
WHERE  bk.booking_id IN (SELECT booking_id FROM ticket WHERE trip_id = :trip_id)
  AND  bk.booking_status = 'confirmed'
  AND  NOT EXISTS (SELECT 1 FROM ticket tk WHERE tk.booking_id = bk.booking_id
                   AND tk.ticket_status IN ('reserved', 'confirmed'));

-- @company_cancels_trip
-- (design report §3.2; trigger trg_after_trip_cancellation does the rest)
INSERT INTO trip_cancellation (trip_id, issued_by, reason)
SELECT t.trip_id, :company_user_id, :reason
FROM   trip t JOIN route r ON r.route_id = t.route_id
WHERE  t.trip_id = :trip_id AND r.company_id = :company_user_id
RETURNING trip_cancel_id;

-- @trip_cancellation_summary
SELECT COUNT(c.cancellation_id)                 AS tickets_cancelled,
       COALESCE(SUM(c.refund_amount), 0)         AS refund_total,
       COUNT(DISTINCT bk.customer_id)            AS customers_notified
FROM   trip_cancellation tc
LEFT JOIN cancellation c ON c.trip_cancel_id = tc.trip_cancel_id
LEFT JOIN booking bk     ON bk.booking_id     = c.booking_id
WHERE  tc.trip_cancel_id = :trip_cancel_id;

-- @trip_manifest
SELECT bk.pnr_code, tk.ticket_no, tk.segment_no,
       tk.passenger_first_name || ' ' || tk.passenger_last_name AS passenger,
       tk.passenger_type, tk.fare_class, tk.seat_no, tk.price_paid, tk.ticket_status, u.email AS customer_email
FROM   ticket tk
JOIN   booking bk ON bk.booking_id = tk.booking_id
JOIN   app_user u ON u.user_id     = bk.customer_id
JOIN   trip t     ON t.trip_id     = tk.trip_id
JOIN   route r    ON r.route_id    = t.route_id
WHERE  tk.trip_id = :trip_id AND r.company_id = :company_id
  AND  tk.ticket_status IN ('reserved', 'confirmed', 'used')
ORDER  BY tk.seat_no NULLS LAST, bk.pnr_code, tk.ticket_no;

-- ===================================================================== discounts

-- @company_discounts
SELECT d.discount_id, d.code, d.discount_type, d.discount_value, d.valid_from, d.valid_until,
       d.min_purchase, d.usage_limit,
       (SELECT COUNT(*) FROM booking b
        WHERE b.discount_id = d.discount_id AND b.booking_status <> 'cancelled') AS times_used,
       CASE WHEN CURRENT_DATE < d.valid_from  THEN 'upcoming'
            WHEN CURRENT_DATE > d.valid_until THEN 'expired' ELSE 'active' END   AS status
FROM   discount d
WHERE  d.company_id = :company_id
ORDER  BY d.valid_until DESC, d.code;

-- @insert_discount
INSERT INTO discount (company_id, code, discount_type, discount_value, valid_from, valid_until,
                      min_purchase, usage_limit)
VALUES (:company_id, :code, :discount_type, :discount_value, :valid_from, :valid_until,
        :min_purchase, :usage_limit)
RETURNING discount_id;

-- @discount_used
SELECT EXISTS (SELECT 1 FROM booking WHERE discount_id = d.discount_id) AS used
FROM   discount d
WHERE  d.discount_id = :discount_id AND d.company_id = :company_id;

-- @delete_discount
DELETE FROM discount WHERE discount_id = :discount_id AND company_id = :company_id;

-- @end_discount
UPDATE discount SET valid_until = GREATEST(valid_from, CURRENT_DATE - 1)
WHERE  discount_id = :discount_id AND company_id = :company_id
RETURNING discount_id, valid_until;

-- ===================================================================== dashboard

-- @company_dashboard
SELECT (SELECT COUNT(*) FROM trip t JOIN route r ON r.route_id = t.route_id
        WHERE r.company_id = :company_id AND t.trip_status IN ('scheduled', 'delayed')
          AND t.departure_time > CURRENT_TIMESTAMP)                                         AS upcoming_trips,
       (SELECT COUNT(*) FROM ticket tk JOIN booking bk ON bk.booking_id = tk.booking_id
        JOIN trip t ON t.trip_id = tk.trip_id JOIN route r ON r.route_id = t.route_id
        WHERE r.company_id = :company_id AND tk.ticket_status <> 'cancelled'
          AND bk.booking_time >= CURRENT_TIMESTAMP - INTERVAL '30 days')                    AS tickets_sold_30d,
       (SELECT COALESCE(SUM(tk.price_paid), 0) FROM ticket tk JOIN booking bk ON bk.booking_id = tk.booking_id
        JOIN trip t ON t.trip_id = tk.trip_id JOIN route r ON r.route_id = t.route_id
        WHERE r.company_id = :company_id AND tk.ticket_status <> 'cancelled'
          AND bk.booking_time >= CURRENT_TIMESTAMP - INTERVAL '30 days')                    AS revenue_30d,
       (SELECT ROUND(100.0 * SUM(fa.sold_seats) / NULLIF(SUM(fa.total_seats), 0), 1)
        FROM v_fare_availability fa JOIN trip t ON t.trip_id = fa.trip_id
        JOIN route r ON r.route_id = t.route_id
        WHERE r.company_id = :company_id AND t.trip_status IN ('scheduled', 'delayed')
          AND t.departure_time > CURRENT_TIMESTAMP)                                         AS occupancy_pct,
       (SELECT ROUND(AVG(rv.rating), 1) FROM review rv JOIN trip t ON t.trip_id = rv.trip_id
        JOIN route r ON r.route_id = t.route_id
        WHERE r.company_id = :company_id AND rv.moderation_action IS DISTINCT FROM 'hidden') AS avg_rating,
       (SELECT COUNT(*) FROM route r WHERE r.company_id = :company_id)                     AS routes,
       (SELECT COUNT(*) FROM vehicle v WHERE v.company_id = :company_id)                   AS vehicles;
