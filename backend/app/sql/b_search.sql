-- =====================================================================
-- Part B – named queries. One statement per "-- @id" block, parameters as :name.
-- Ids must be unique across all files (the app refuses to start otherwise).
-- =====================================================================

-- ------------------------------------------------------------- SEARCH --
-- The *_class columns name the cheapest fare class that still has enough seats for all
-- passengers. NULL means that no single class has room (available_seats adds up all classes).

-- @search_trips
-- Design report query + passengers filter + book_class.
SELECT v.trip_id, v.trip_code, v.transport_type, v.company_name,
       v.origin_station, v.destination_station, v.departure_time, v.arrival_time,
       v.duration AS duration_min, v.min_price, v.available_seats,
       (SELECT fa.fare_class FROM v_fare_availability fa
        WHERE  fa.trip_id = v.trip_id AND fa.available_seats >= :passengers
        ORDER  BY fa.price LIMIT 1) AS book_class
FROM   v_trip_search v
WHERE  v.origin_city      = :origin_city
  AND  v.destination_city = :destination_city
  AND  v.departure_time::date = :travel_date
  AND  (CAST(:transport_type AS VARCHAR) IS NULL OR v.transport_type = :transport_type)
  AND  (CAST(:max_price AS NUMERIC)      IS NULL OR v.min_price <= :max_price)
  AND  (CAST(:max_hours AS INT)          IS NULL OR v.duration <= make_interval(hours => :max_hours))
  AND  (CAST(:company_id AS INT)         IS NULL OR v.company_id = :company_id)
  AND  v.available_seats >= :passengers
ORDER  BY CASE WHEN :sort = 'price'    THEN v.min_price END,
          CASE WHEN :sort = 'duration' THEN v.duration  END,
          v.departure_time;

-- @search_round_trip
-- Design report query + trip codes, arrival times and fare classes.
SELECT o.trip_id AS outbound_trip, o.trip_code AS outbound_code, o.company_name AS outbound_company,
       o.departure_time AS outbound_departure, o.arrival_time AS outbound_arrival,
       r.trip_id AS return_trip, r.trip_code AS return_code, r.company_name AS return_company,
       r.departure_time AS return_departure, r.arrival_time AS return_arrival,
       o.min_price + r.min_price AS total_price,
       (SELECT fa.fare_class FROM v_fare_availability fa
        WHERE  fa.trip_id = o.trip_id AND fa.available_seats >= :passengers
        ORDER  BY fa.price LIMIT 1) AS outbound_class,
       (SELECT fa.fare_class FROM v_fare_availability fa
        WHERE  fa.trip_id = r.trip_id AND fa.available_seats >= :passengers
        ORDER  BY fa.price LIMIT 1) AS return_class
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
ORDER  BY total_price, o.departure_time, r.departure_time;

-- @search_two_leg
-- Design report query + company, stations, times and fare class of each leg.
SELECT l1.trip_id AS first_trip, l1.trip_code AS first_code, l1.company_name AS first_company,
       l1.departure_time AS first_departure, l1.arrival_time AS first_arrival,
       l1.origin_station AS first_departs_from, l1.destination_station AS first_arrives_at,
       l2.trip_id AS second_trip, l2.trip_code AS second_code, l2.company_name AS second_company,
       l2.departure_time AS second_departure, l2.arrival_time AS second_arrival,
       l2.origin_station AS second_departs_from, l2.destination_station AS second_arrives_at,
       l1.destination_city                 AS connection_city,
       l2.departure_time - l1.arrival_time AS connection_time_min,
       l1.min_price + l2.min_price         AS total_price,
       l2.arrival_time - l1.departure_time AS total_duration_min,
       (SELECT fa.fare_class FROM v_fare_availability fa
        WHERE  fa.trip_id = l1.trip_id AND fa.available_seats >= :passengers
        ORDER  BY fa.price LIMIT 1) AS first_class,
       (SELECT fa.fare_class FROM v_fare_availability fa
        WHERE  fa.trip_id = l2.trip_id AND fa.available_seats >= :passengers
        ORDER  BY fa.price LIMIT 1) AS second_class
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
ORDER  BY total_price, total_duration_min;

-- @cities
SELECT DISTINCT city FROM station ORDER BY city;

-- @approved_companies
SELECT user_id, company_name
FROM   company
WHERE  approval_status = 'approved'
ORDER  BY company_name;

-- ------------------------------------------------------- TRIP DETAILS --

-- @trip_header
-- Design report query + trip_id, company_id and transport_type.
SELECT t.trip_id, t.trip_code, t.departure_time, t.arrival_time,
       t.arrival_time - t.departure_time AS duration_min,
       t.trip_status, os.station_name AS origin, ds.station_name AS destination,
       co.user_id AS company_id, co.company_name, co.website, v.model AS vehicle_model,
       CASE WHEN b.vehicle_id  IS NOT NULL THEN 'bus'
            WHEN tr.vehicle_id IS NOT NULL THEN 'train'
            ELSE 'aircraft' END AS transport_type,
       STRING_AGG(DISTINCT va.amenity, ', ') AS amenities,
       cp.policy_name,
       (SELECT ROUND(AVG(rv.rating), 1)
        FROM review rv JOIN trip t2 ON t2.trip_id = rv.trip_id
        JOIN route r2 ON r2.route_id = t2.route_id
        WHERE r2.company_id = co.user_id AND rv.moderation_action IS DISTINCT FROM 'hidden') AS company_rating
FROM   trip t
JOIN   route r    ON r.route_id    = t.route_id
JOIN   company co ON co.user_id    = r.company_id
JOIN   station os ON os.station_id = r.origin_station_id
JOIN   station ds ON ds.station_id = r.destination_station_id
JOIN   vehicle v  ON v.vehicle_id  = t.vehicle_id
JOIN   cancellation_policy cp ON cp.policy_id = t.policy_id
LEFT JOIN bus   b  ON b.vehicle_id  = v.vehicle_id
LEFT JOIN train tr ON tr.vehicle_id = v.vehicle_id
LEFT JOIN vehicle_amenity va ON va.vehicle_id = v.vehicle_id
WHERE  t.trip_id = :trip_id
GROUP  BY t.trip_id, os.station_name, ds.station_name, co.user_id, v.model,
          b.vehicle_id, tr.vehicle_id, cp.policy_name;

-- @trip_exists
SELECT trip_id FROM trip WHERE trip_id = :trip_id;

-- @trip_schedule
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

-- @policy_rules_of_trip
SELECT pr.min_hours_before, pr.refund_percentage, pr.cancellation_fee
FROM   trip t
JOIN   policy_rule pr ON pr.policy_id = t.policy_id
WHERE  t.trip_id = :trip_id
ORDER  BY pr.min_hours_before DESC;

-- @trip_fares
SELECT fare_class, price, baggage_allowance, total_seats, available_seats
FROM   v_fare_availability
WHERE  trip_id = :trip_id
ORDER  BY price;

-- @seat_map
SELECT s.seat_no, s.seat_class, s.seat_position,
       EXISTS (SELECT 1 FROM ticket tk
               WHERE tk.trip_id = t.trip_id
                 AND tk.seat_vehicle_id = s.vehicle_id AND tk.seat_no = s.seat_no
                 AND tk.ticket_status IN ('reserved', 'confirmed')) AS is_taken
FROM   trip t
JOIN   seat s ON s.vehicle_id = t.vehicle_id
WHERE  t.trip_id = :trip_id
ORDER  BY s.seat_class, s.seat_no;

-- ------------------------------------------------------------ REVIEWS --

-- @trip_company_reviews
-- Latest visible reviews of the company that operates this trip.
SELECT rv.rating, rv.comment, rv.review_date, c.first_name AS customer_first_name, t2.trip_code
FROM   trip t
JOIN   route r    ON r.route_id    = t.route_id
JOIN   route r2   ON r2.company_id = r.company_id
JOIN   trip t2    ON t2.route_id   = r2.route_id
JOIN   review rv  ON rv.trip_id    = t2.trip_id
JOIN   customer c ON c.user_id     = rv.customer_id
WHERE  t.trip_id = :trip_id
  AND  rv.moderation_action IS DISTINCT FROM 'hidden'
ORDER  BY rv.review_date DESC, rv.review_id DESC
LIMIT  20;

-- @can_review
-- The customer travelled on this trip: a valid ticket and a departure in the past.
SELECT EXISTS (SELECT 1
               FROM   booking bk
               JOIN   ticket tk ON tk.booking_id = bk.booking_id
               JOIN   trip t    ON t.trip_id     = tk.trip_id
               WHERE  bk.customer_id = :user_id
                 AND  t.trip_id      = :trip_id
                 AND  tk.ticket_status IN ('used', 'confirmed')
                 AND  t.departure_time < CURRENT_TIMESTAMP) AS can_review;

-- @insert_review
INSERT INTO review (customer_id, trip_id, rating, comment)
VALUES (:user_id, :trip_id, :rating, :comment)
RETURNING review_id;

-- @my_reviews
SELECT rv.review_id, rv.trip_id, t.trip_code, co.company_name, r.route_name, t.departure_time,
       rv.rating, rv.comment, rv.review_date,
       COALESCE(rv.moderation_action, 'pending') AS moderation_status
FROM   review rv
JOIN   trip t     ON t.trip_id  = rv.trip_id
JOIN   route r    ON r.route_id = t.route_id
JOIN   company co ON co.user_id = r.company_id
WHERE  rv.customer_id = :user_id
ORDER  BY rv.review_date DESC;

-- ------------------------------------------------------- PRICE ALERTS --

-- @my_alerts
SELECT alert_id, origin_city, destination_city, start_date, end_date,
       transport_type, max_price, is_active
FROM   price_alert
WHERE  customer_id = :user_id
ORDER  BY is_active DESC, alert_id DESC;

-- @insert_alert
INSERT INTO price_alert (customer_id, origin_city, destination_city, start_date, end_date,
                         transport_type, max_price)
VALUES (:user_id, :origin_city, :destination_city, :start_date, :end_date, :transport_type, :max_price)
RETURNING alert_id;

-- @deactivate_alert
UPDATE price_alert SET is_active = FALSE
WHERE  alert_id = :alert_id AND customer_id = :user_id
RETURNING alert_id;

-- @match_price_alerts
-- For every active alert: take the cheapest matching trip, notify the customer once and close the alert.
-- The alerts are locked first, so two runs at the same time never notify twice. The notification ids are
-- drawn in advance because both inserts need to know which notification belongs to which alert.
WITH open_alert AS MATERIALIZED (
    SELECT *
    FROM   price_alert
    WHERE  is_active AND end_date >= CURRENT_DATE
    FOR    UPDATE SKIP LOCKED
),
hit AS MATERIALIZED (
    SELECT a.alert_id, a.customer_id, a.origin_city, a.destination_city,
           v.trip_code, v.min_price, v.departure_time,
           nextval(pg_get_serial_sequence('notification', 'notification_id'))::int AS notification_id
    FROM   open_alert a
    CROSS  JOIN LATERAL (
        SELECT s.trip_code, s.min_price, s.departure_time
        FROM   v_trip_search s
        WHERE  s.origin_city      = a.origin_city
          AND  s.destination_city = a.destination_city
          AND  s.departure_time::date BETWEEN a.start_date AND a.end_date
          AND  (a.transport_type IS NULL OR s.transport_type = a.transport_type)
          AND  s.min_price <= a.max_price
          AND  s.available_seats > 0
        ORDER  BY s.min_price, s.departure_time
        LIMIT  1) v
),
new_notification AS (
    INSERT INTO notification (notification_id, user_id, title, message)
    SELECT notification_id, customer_id, 'Price alert',
           'Price alert: ' || origin_city || ' → ' || destination_city || ' from '
           || REPLACE(TRANSLATE(TO_CHAR(min_price, 'FM99,999,990.00'), ',.', '.,'), ',00', '')
           || ' TRY on ' || TO_CHAR(departure_time, 'FMDD Mon') || ', trip ' || trip_code
    FROM   hit
),
new_alert_notification AS (
    INSERT INTO alert_notification (notification_id, alert_id, matched_price)
    SELECT notification_id, alert_id, min_price FROM hit
)
UPDATE price_alert p SET is_active = FALSE
FROM   hit
WHERE  p.alert_id = hit.alert_id
RETURNING p.alert_id, hit.notification_id, hit.trip_code, hit.min_price;
