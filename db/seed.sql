-- Small sample data used to test every query of the design report.
-- All demo accounts use the password  Demo1234!  (bcrypt hash below).

INSERT INTO app_user (email, password_hash, account_status) VALUES
 ('admin@mttbms.com',     '$2b$12$8uYnZQSWLZuf/fZW2EtcX.Nbyd3C49Ggltcm8UkrpK8elcBQd9aLG', 'active'),   -- 1 admin
 ('ops@anadolubus.com',   '$2b$12$8uYnZQSWLZuf/fZW2EtcX.Nbyd3C49Ggltcm8UkrpK8elcBQd9aLG', 'active'),   -- 2 company (bus)
 ('ops@skyline.com',      '$2b$12$8uYnZQSWLZuf/fZW2EtcX.Nbyd3C49Ggltcm8UkrpK8elcBQd9aLG', 'active'),   -- 3 company (airline)
 ('jane@example.com',     '$2b$12$8uYnZQSWLZuf/fZW2EtcX.Nbyd3C49Ggltcm8UkrpK8elcBQd9aLG', 'active'),   -- 4 customer
 ('ali@example.com',      '$2b$12$8uYnZQSWLZuf/fZW2EtcX.Nbyd3C49Ggltcm8UkrpK8elcBQd9aLG', 'active'),   -- 5 customer
 ('zeynep@example.com',   '$2b$12$8uYnZQSWLZuf/fZW2EtcX.Nbyd3C49Ggltcm8UkrpK8elcBQd9aLG', 'active');   -- 6 customer

INSERT INTO admin VALUES (1, 'Ayse', 'Kaya', 3);
INSERT INTO company (user_id, company_name, tax_number, street, city, country, website,
                     approval_status, approved_by, approval_date) VALUES
 (2, 'Anadolu Bus', '1111111111', 'Bahcelievler 1', 'Ankara', 'Turkey', 'anadolubus.com', 'approved', 1, CURRENT_DATE - 30),
 (3, 'Skyline Air', '2222222222', 'Yesilkoy 5', 'Istanbul', 'Turkey', 'skyline.com', 'approved', 1, CURRENT_DATE - 30);
INSERT INTO customer VALUES
 (4, 'Jane', 'Doe', '1998-03-14', 'female', 'Turkey'),
 (5, 'Ali', 'Demir', '2001-07-02', 'male', 'Turkey'),
 (6, 'Zeynep', 'Acar', '1995-11-20', 'female', 'Turkey');
INSERT INTO user_phone VALUES (4, '+905321112233'), (4, '+905441112233');

INSERT INTO station (station_name, station_code, station_type, city, country) VALUES
 ('Ankara AŞTİ',          'ANK-B', 'bus_terminal', 'Ankara',   'Turkey'),  -- 1
 ('Eskisehir Terminal',   'ESK-B', 'bus_terminal', 'Eskisehir','Turkey'),  -- 2
 ('Istanbul Esenler',     'IST-B', 'bus_terminal', 'Istanbul', 'Turkey'),  -- 3
 ('Istanbul Airport',     'IST',   'airport',      'Istanbul', 'Turkey'),  -- 4
 ('Izmir Adnan Menderes', 'ADB',   'airport',      'Izmir',    'Turkey'),  -- 5
 ('Ankara Esenboga',      'ESB',   'airport',      'Ankara',   'Turkey');  -- 6

INSERT INTO route (company_id, origin_station_id, destination_station_id, route_name, distance_km) VALUES
 (2, 1, 3, 'Ankara - Istanbul (bus)', 450),   -- 1
 (2, 3, 1, 'Istanbul - Ankara (bus)', 450),   -- 2
 (3, 4, 5, 'Istanbul - Izmir (air)',  330),   -- 3
 (3, 6, 4, 'Ankara - Istanbul (air)', 350);   -- 4
INSERT INTO route_stop VALUES (1, 2, 1, 150), (2, 2, 1, 210);

INSERT INTO vehicle (company_id, model, manufacture_year) VALUES
 (2, 'Mercedes Travego', 2022),   -- 1
 (3, 'Airbus A320neo',  2021);    -- 2
INSERT INTO bus VALUES (1, '06 ABC 123', 'premium');
INSERT INTO aircraft VALUES (2, 'TC-SKA', 'A320neo');
INSERT INTO vehicle_amenity VALUES (1, 'wifi'), (1, 'usb charger'), (2, 'wifi');
INSERT INTO seat VALUES
 (1,'1A','economy','window'),(1,'1B','economy','aisle'),(1,'2A','economy','window'),(1,'2B','economy','aisle'),
 (2,'1A','business','window'),(2,'1C','business','aisle'),
 (2,'10A','economy','window'),(2,'10B','economy','middle'),(2,'10C','economy','aisle');

INSERT INTO cancellation_policy (company_id, policy_name, description) VALUES
 (2, 'Flexible bus', 'Full refund until 24 h, 50% until 3 h'),
 (3, 'Standard air', '80% refund until 48 h, 30% until 6 h');
INSERT INTO policy_rule VALUES
 (1, 1, 24, 100, 0), (1, 2, 3, 50, 10),
 (2, 1, 48, 80, 50), (2, 2, 6, 30, 50);

INSERT INTO trip (trip_code, route_id, vehicle_id, policy_id, departure_time, arrival_time) VALUES
 ('AB-101', 1, 1, 1, CURRENT_DATE + 10 + TIME '08:00', CURRENT_DATE + 10 + TIME '13:30'),  -- 1 Ankara->Ist bus
 ('AB-202', 2, 1, 1, CURRENT_DATE + 14 + TIME '16:00', CURRENT_DATE + 14 + TIME '21:30'),  -- 2 Ist->Ankara bus (return)
 ('SK-301', 4, 2, 2, CURRENT_DATE + 10 + TIME '07:00', CURRENT_DATE + 10 + TIME '08:15'),  -- 3 Ankara->Ist air
 ('SK-401', 3, 2, 2, CURRENT_DATE + 10 + TIME '10:00', CURRENT_DATE + 10 + TIME '11:10'),  -- 4 Ist->Izmir air (connection)
 ('AB-103', 1, 1, 1, CURRENT_DATE - 20 + TIME '08:00', CURRENT_DATE - 20 + TIME '13:30');  -- 5 past trip
INSERT INTO fare VALUES
 (1,'economy',650,20),(2,'economy',650,20),(5,'economy',600,20),
 (3,'economy',1400,15),(3,'business',3200,30),
 (4,'economy',1100,15),(4,'business',2600,30);

INSERT INTO discount (company_id, code, discount_type, discount_value, valid_from, valid_until, min_purchase, usage_limit)
VALUES (2, 'STUDENT10', 'percent', 10, CURRENT_DATE - 5, CURRENT_DATE + 60, 0, 500);

INSERT INTO loyalty_program (company_id, program_name, points_per_try, point_value) VALUES
 (3, 'SkyMiles', 1.0, 0.10),
 (2, 'Anadolu Club', 0.5, 0.10);
INSERT INTO loyalty_tier VALUES
 (1,'Bronze',0,1.00),(1,'Silver',2000,1.25),(1,'Gold',5000,1.50),
 (2,'Bronze',0,1.00),(2,'Silver',1000,1.20);
INSERT INTO tier_perk VALUES (1,'Gold','Lounge access'),(1,'Gold','Extra baggage'),(1,'Silver','Priority boarding');

-- a past completed booking of Jane (used for reviews and "past reservations")
INSERT INTO booking (customer_id, pnr_code, booking_time, booking_status, trip_type)
VALUES (4, 'PAST01', CURRENT_DATE - 25, 'confirmed', 'one_way');                       -- booking 1
INSERT INTO ticket (booking_id, ticket_no, trip_id, fare_class, seat_vehicle_id, seat_no,
                    passenger_first_name, passenger_last_name, passenger_birth_date, price_paid, ticket_status)
VALUES (1, 1, 5, 'economy', 1, '1A', 'Jane', 'Doe', '1998-03-14', 600, 'confirmed');
UPDATE ticket SET ticket_status = 'used' WHERE booking_id = 1;
UPDATE trip SET trip_status = 'completed' WHERE trip_id = 5;
INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref)
VALUES (1, 600, 'charge', 'credit_card', 'TX-PAST01');
