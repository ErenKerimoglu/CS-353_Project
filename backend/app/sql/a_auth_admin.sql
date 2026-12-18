-- =====================================================================
-- Part A – authentication, account, notifications, administrator
-- One statement per "-- @id" block; :name = parameter (see app/queries.py).
-- =====================================================================

-- @health
SELECT 1 AS ok;

-- @login
SELECT u.user_id, u.email, u.password_hash, u.account_status,
       (SELECT co.approval_status FROM company co WHERE co.user_id = u.user_id) AS company_status,
       CASE WHEN EXISTS (SELECT 1 FROM customer c WHERE c.user_id = u.user_id) THEN 'customer'
            WHEN EXISTS (SELECT 1 FROM company  c WHERE c.user_id = u.user_id) THEN 'company'
            WHEN EXISTS (SELECT 1 FROM admin    a WHERE a.user_id = u.user_id) THEN 'admin'
       END AS role
FROM   app_user u
WHERE  u.email = :email;

-- @login_display_name
SELECT COALESCE(cu.first_name || ' ' || cu.last_name,
                co.company_name,
                ad.first_name || ' ' || ad.last_name) AS display_name
FROM   app_user u
LEFT JOIN customer cu ON cu.user_id = u.user_id
LEFT JOIN company  co ON co.user_id = u.user_id
LEFT JOIN admin    ad ON ad.user_id = u.user_id
WHERE  u.user_id = :user_id;

-- @session_user_status
SELECT account_status FROM app_user WHERE user_id = :user_id;

-- ===================================================================== A1 registration
-- (design report §3.1: register_customer / register_company / create_admin are split into single statements)

-- @email_taken
SELECT EXISTS (SELECT 1 FROM app_user WHERE email = :email) AS email_taken;

-- @insert_app_user
INSERT INTO app_user (email, password_hash, account_status)
VALUES (:email, :password_hash, :account_status)
RETURNING user_id;

-- @insert_customer
INSERT INTO customer (user_id, first_name, last_name, date_of_birth, gender, nationality)
VALUES (:user_id, :first_name, :last_name, :date_of_birth, :gender, :nationality);

-- @insert_user_phone
INSERT INTO user_phone (user_id, phone_number)
VALUES (:user_id, :phone_number);

-- @insert_company
INSERT INTO company (user_id, company_name, tax_number, street, city, country, website)
VALUES (:user_id, :company_name, :tax_number, :street, :city, :country, :website);

-- @insert_admin
INSERT INTO admin (user_id, first_name, last_name, admin_level)
VALUES (:user_id, :first_name, :last_name, :admin_level);

-- ===================================================================== A2 account

-- @my_profile
SELECT u.user_id, u.email, u.registration_date, u.account_status,
       CASE WHEN cu.user_id IS NOT NULL THEN 'customer'
            WHEN co.user_id IS NOT NULL THEN 'company' ELSE 'admin' END AS role,
       COALESCE(cu.first_name, ad.first_name)  AS first_name,
       COALESCE(cu.last_name,  ad.last_name)   AS last_name,
       cu.date_of_birth, cu.gender, cu.nationality,
       co.company_name, co.tax_number, co.street, co.city, co.country, co.website,
       co.approval_status, co.approval_date,
       ad.admin_level,
       COALESCE((SELECT ARRAY_AGG(p.phone_number ORDER BY p.phone_number)
                 FROM user_phone p WHERE p.user_id = u.user_id), '{}') AS phones
FROM   app_user u
LEFT JOIN customer cu ON cu.user_id = u.user_id
LEFT JOIN company  co ON co.user_id = u.user_id
LEFT JOIN admin    ad ON ad.user_id = u.user_id
WHERE  u.user_id = :user_id;

-- @update_customer_profile
UPDATE customer
SET    first_name = :first_name, last_name = :last_name, gender = :gender, nationality = :nationality
WHERE  user_id = :user_id;

-- @update_company_profile
UPDATE company
SET    street = :street, city = :city, country = :country, website = :website
WHERE  user_id = :user_id;

-- @update_admin_profile
UPDATE admin
SET    first_name = :first_name, last_name = :last_name
WHERE  user_id = :user_id;

-- @delete_user_phone
DELETE FROM user_phone
WHERE  user_id = :user_id AND phone_number = :phone_number
RETURNING phone_number;

-- @phone_count
SELECT COUNT(*) AS n FROM user_phone WHERE user_id = :user_id;

-- @get_password_hash
SELECT password_hash FROM app_user WHERE user_id = :user_id;

-- @update_password
UPDATE app_user SET password_hash = :password_hash WHERE user_id = :user_id;

-- ===================================================================== A2 notifications
-- kind = the subclass of the notification ISA (booking / cancellation / alert / waitlist)

-- @my_notifications
SELECT n.notification_id, n.title, n.message, n.created_at, n.is_read,
       CASE WHEN bn.notification_id IS NOT NULL THEN 'booking'
            WHEN cn.notification_id IS NOT NULL THEN 'cancellation'
            WHEN an.notification_id IS NOT NULL THEN 'alert'
            WHEN wn.notification_id IS NOT NULL THEN 'waitlist'
            ELSE 'general' END                       AS kind,
       COALESCE(bn.booking_id, c.booking_id)         AS booking_id,
       bn.event_type,
       an.alert_id, an.matched_price,
       wn.entry_id, wn.response_deadline
FROM   notification n
LEFT JOIN booking_notification      bn ON bn.notification_id = n.notification_id
LEFT JOIN cancellation_notification cn ON cn.notification_id = n.notification_id
LEFT JOIN cancellation              c  ON c.cancellation_id  = cn.cancellation_id
LEFT JOIN alert_notification        an ON an.notification_id = n.notification_id
LEFT JOIN waitlist_notification     wn ON wn.notification_id = n.notification_id
WHERE  n.user_id = :user_id
  AND  (CAST(:unread_only AS BOOLEAN) IS NOT TRUE OR NOT n.is_read)
ORDER  BY n.created_at DESC, n.notification_id DESC
LIMIT  50;

-- @unread_count
SELECT COUNT(*) AS count FROM notification WHERE user_id = :user_id AND NOT is_read;

-- @mark_read
UPDATE notification SET is_read = TRUE
WHERE  notification_id = :notification_id AND user_id = :user_id
RETURNING notification_id;

-- @mark_all_read
UPDATE notification SET is_read = TRUE
WHERE  user_id = :user_id AND NOT is_read;

-- @insert_notification
-- (helper for every part: a plain notification without a subclass row)
INSERT INTO notification (user_id, title, message)
VALUES (:user_id, :title, :message)
RETURNING notification_id;

-- ===================================================================== A3 administrator

-- @admin_level
SELECT admin_level FROM admin WHERE user_id = :user_id;

-- @admin_stats
SELECT (SELECT COUNT(*) FROM customer)                                              AS customers,
       (SELECT COUNT(*) FROM company WHERE approval_status = 'approved')            AS companies_approved,
       (SELECT COUNT(*) FROM company WHERE approval_status = 'pending')             AS companies_pending,
       (SELECT COUNT(*) FROM app_user WHERE account_status = 'suspended')           AS users_suspended,
       (SELECT COUNT(*) FROM trip WHERE trip_status IN ('scheduled', 'delayed')
                                   AND departure_time > CURRENT_TIMESTAMP)          AS upcoming_trips,
       (SELECT COUNT(*) FROM booking
        WHERE  booking_time >= date_trunc('month', CURRENT_DATE))                   AS bookings_this_month,
       (SELECT COALESCE(SUM(CASE WHEN payment_type = 'charge' THEN amount ELSE -amount END), 0)
        FROM   payment
        WHERE  payment_status = 'completed'
          AND  payment_time >= date_trunc('month', CURRENT_DATE))                   AS revenue_this_month,
       (SELECT COUNT(*) FROM review WHERE moderated_by IS NULL)                     AS reviews_to_moderate;

-- @pending_companies
-- (design report §3.1)
SELECT co.user_id, co.company_name, co.tax_number, co.city, co.country,
       u.email, u.registration_date
FROM   company co
JOIN   app_user u ON u.user_id = co.user_id
WHERE  co.approval_status = 'pending'
ORDER  BY u.registration_date;

-- @admin_companies
SELECT co.user_id, co.company_name, co.tax_number, co.street, co.city, co.country, co.website,
       co.approval_status, co.approval_date, u.email, u.registration_date, u.account_status,
       ad.first_name || ' ' || ad.last_name AS decided_by
FROM   company co
JOIN   app_user u ON u.user_id = co.user_id
LEFT JOIN admin ad ON ad.user_id = co.approved_by
WHERE  co.approval_status = :status
ORDER  BY CASE WHEN :status = 'pending' THEN u.registration_date END,
          co.approval_date DESC NULLS LAST, co.company_name;

-- @approve_company_row
-- (design report §3.1 approve_company, first statement)
UPDATE company
SET    approval_status = 'approved', approved_by = :admin_id, approval_date = CURRENT_DATE
WHERE  user_id = :company_id AND approval_status = 'pending'
RETURNING user_id, company_name;

-- @reject_company_row
UPDATE company
SET    approval_status = 'rejected', approved_by = :admin_id, approval_date = CURRENT_DATE
WHERE  user_id = :company_id AND approval_status = 'pending'
RETURNING user_id, company_name;

-- @activate_user
-- (design report §3.1 approve_company, second statement; also reactivate_account)
UPDATE app_user SET account_status = 'active' WHERE user_id = :target_user_id
RETURNING user_id;

-- @all_users
SELECT u.user_id, u.email, u.account_status, u.registration_date,
       CASE WHEN cu.user_id IS NOT NULL THEN 'customer'
            WHEN co.user_id IS NOT NULL THEN 'company' ELSE 'admin' END AS role,
       COALESCE(cu.first_name || ' ' || cu.last_name, co.company_name,
                ad.first_name || ' ' || ad.last_name)                    AS display_name,
       co.approval_status, ad.admin_level
FROM   app_user u
LEFT JOIN customer cu ON cu.user_id = u.user_id
LEFT JOIN company  co ON co.user_id = u.user_id
LEFT JOIN admin    ad ON ad.user_id = u.user_id
WHERE  (CAST(:q AS TEXT) IS NULL
        OR u.email ILIKE '%' || :q || '%'
        OR COALESCE(cu.first_name || ' ' || cu.last_name, co.company_name,
                    ad.first_name || ' ' || ad.last_name) ILIKE '%' || :q || '%')
  AND  (CAST(:role AS TEXT) IS NULL
        OR (:role = 'customer' AND cu.user_id IS NOT NULL)
        OR (:role = 'company'  AND co.user_id IS NOT NULL)
        OR (:role = 'admin'    AND ad.user_id IS NOT NULL))
  AND  (CAST(:status AS TEXT) IS NULL OR u.account_status = :status)
ORDER  BY u.registration_date DESC, u.user_id DESC
LIMIT  200;

-- @user_role_status
SELECT u.user_id, u.account_status, ad.admin_level,
       CASE WHEN EXISTS (SELECT 1 FROM customer c WHERE c.user_id = u.user_id) THEN 'customer'
            WHEN EXISTS (SELECT 1 FROM company  c WHERE c.user_id = u.user_id) THEN 'company'
            ELSE 'admin' END AS role,
       (SELECT approval_status FROM company c WHERE c.user_id = u.user_id) AS company_status
FROM   app_user u
LEFT JOIN admin ad ON ad.user_id = u.user_id
WHERE  u.user_id = :target_user_id;

-- @suspend_account
-- (design report §3.1)
UPDATE app_user SET account_status = 'suspended' WHERE user_id = :target_user_id
RETURNING user_id;

-- @admin_reviews
SELECT rv.review_id, rv.rating, rv.comment, rv.review_date, rv.moderation_action, rv.moderated_at,
       cu.first_name || ' ' || cu.last_name AS customer_name,
       t.trip_code, t.departure_time, co.company_name,
       ad.first_name || ' ' || ad.last_name AS moderated_by_name
FROM   review rv
JOIN   customer cu ON cu.user_id   = rv.customer_id
JOIN   trip t      ON t.trip_id    = rv.trip_id
JOIN   route r     ON r.route_id   = t.route_id
JOIN   company co  ON co.user_id   = r.company_id
LEFT JOIN admin ad ON ad.user_id   = rv.moderated_by
WHERE  CASE :status WHEN 'unmoderated' THEN rv.moderated_by IS NULL
                    ELSE rv.moderation_action = :status END
ORDER  BY CASE WHEN :status = 'unmoderated' THEN rv.review_date END ASC,
          rv.moderated_at DESC NULLS LAST, rv.review_date DESC;

-- @moderate_review
UPDATE review
SET    moderated_by = :admin_id, moderation_action = :action, moderated_at = CURRENT_TIMESTAMP
WHERE  review_id = :review_id
RETURNING review_id, moderation_action;

-- @report_popular_routes
-- (design report §4.1, view v_popular_routes)
SELECT route_name, origin_city, destination_city, company_name, tickets_sold, bookings, revenue
FROM   v_popular_routes
ORDER  BY tickets_sold DESC, revenue DESC
LIMIT  10;
