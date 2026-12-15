-- =====================================================================
-- Part A – authentication, account, notifications, administrator
-- One statement per "-- @id" block; :name = parameter (see app/queries.py).
-- =====================================================================

-- @health
SELECT 1 AS ok;

-- @login
SELECT u.user_id, u.email, u.password_hash, u.account_status,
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
