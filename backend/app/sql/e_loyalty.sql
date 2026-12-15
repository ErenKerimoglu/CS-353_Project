-- =====================================================================
-- Part E – loyalty program. One statement per "-- @id" block, parameters as :name.
-- Ids from the design report (docs/design/sql/queries.sql) are kept; the multi-statement blocks
-- company_create_program and redeem_points are split into single statements run in one tx().
-- =====================================================================

-- ------------------------------------------------------------ customer side

-- @list_programs
-- Active programs of approved companies that the customer has not joined yet.
-- (design query + point_value and the tier list with multipliers and perks for the cards)
SELECT lp.program_id, lp.program_name, co.company_name, lp.points_per_try, lp.point_value,
       STRING_AGG(lt.tier_name, ' > ' ORDER BY lt.min_points) AS tiers,
       JSON_AGG(JSON_BUILD_OBJECT(
                  'tier_name', lt.tier_name,
                  'min_points', lt.min_points,
                  'bonus_multiplier', lt.bonus_multiplier,
                  'perks', COALESCE((SELECT JSON_AGG(tp.perk ORDER BY tp.perk) FROM tier_perk tp
                                     WHERE tp.program_id = lt.program_id AND tp.tier_name = lt.tier_name),
                                    '[]'::json))
                ORDER BY lt.min_points) AS tier_list
FROM   loyalty_program lp
JOIN   company co      ON co.user_id     = lp.company_id
JOIN   loyalty_tier lt ON lt.program_id  = lp.program_id
WHERE  lp.is_active AND co.approval_status = 'approved'
  AND  NOT EXISTS (SELECT 1 FROM membership m
                   WHERE m.program_id = lp.program_id AND m.customer_id = :customer_id)
GROUP  BY lp.program_id, co.company_name
ORDER  BY co.company_name, lp.program_name;

-- @enroll
-- Starts at the lowest tier. No row -> program unknown / inactive / company not approved (404).
-- A second enrolment violates membership_customer_id_program_id_key -> 409 ALREADY_MEMBER.
INSERT INTO membership (customer_id, program_id, tier_name)
SELECT :customer_id, lt.program_id, lt.tier_name
FROM   loyalty_tier lt
JOIN   loyalty_program lp ON lp.program_id = lt.program_id AND lp.is_active
JOIN   company co         ON co.user_id    = lp.company_id AND co.approval_status = 'approved'
WHERE  lt.program_id = :program_id
ORDER  BY lt.min_points
LIMIT  1
RETURNING membership_no;

-- @loyalty_dashboard
-- (design query + program/tier details needed for the card and its progress bar)
SELECT ms.membership_no, ms.program_id, ms.program_name, ms.company_name, ms.tier_name,
       ms.bonus_multiplier, ms.enrollment_date, ms.point_value, lp.is_active AS program_active,
       ms.points_balance, ms.lifetime_points,
       ROUND(ms.points_balance * ms.point_value, 2)            AS balance_value_try,
       cur.min_points                                          AS tier_min_points,
       nxt.tier_name                                           AS next_tier,
       nxt.min_points                                          AS next_tier_min_points,
       nxt.min_points - ms.lifetime_points                     AS points_to_next_tier
FROM   v_membership_status ms
JOIN   loyalty_program lp ON lp.program_id = ms.program_id
JOIN   loyalty_tier cur   ON cur.program_id = ms.program_id AND cur.tier_name = ms.tier_name
LEFT JOIN LATERAL (SELECT lt.tier_name, lt.min_points
                   FROM loyalty_tier lt
                   WHERE lt.program_id = ms.program_id
                     AND lt.min_points > ms.lifetime_points
                   ORDER BY lt.min_points
                   LIMIT 1) nxt ON TRUE
WHERE  ms.customer_id = :customer_id
ORDER  BY ms.membership_no;

-- @tier_perks
SELECT perk FROM tier_perk
WHERE  program_id = :program_id AND tier_name = :tier_name
ORDER  BY perk;

-- @membership_owner
-- The membership if it belongs to the customer (ownership check for history and redeem).
SELECT m.*, lp.point_value, lp.company_id, lp.is_active AS program_active
FROM   membership m
JOIN   loyalty_program lp ON lp.program_id = m.program_id
WHERE  m.membership_no = :membership_no AND m.customer_id = :customer_id;

-- @point_history
-- (design query without the LIMIT 20, so the history page shows every transaction)
SELECT pt.transaction_no, pt.transaction_time, pt.transaction_type, pt.points, bk.pnr_code
FROM   point_transaction pt
LEFT JOIN booking bk ON bk.booking_id = pt.booking_id
WHERE  pt.membership_no = :membership_no
ORDER  BY pt.transaction_time DESC, pt.transaction_no DESC;

-- @eligible_memberships
-- Memberships of the customer in active programs of companies that operate one of the trips.
SELECT ms.membership_no, ms.program_name, ms.company_name, ms.tier_name,
       ms.points_balance, ms.point_value
FROM   v_membership_status ms
JOIN   loyalty_program lp ON lp.program_id = ms.program_id
WHERE  ms.customer_id = :customer_id
  AND  lp.is_active
  AND  EXISTS (SELECT 1 FROM trip t JOIN route r ON r.route_id = t.route_id
               WHERE t.trip_id = ANY(:trip_ids::int[]) AND r.company_id = lp.company_id)
ORDER  BY ms.points_balance DESC, ms.membership_no;

-- ------------------------------------------------------------ booking side (called by Part C)

-- @lock_memberships_of_customer
-- Serialises redeem/earn of one customer: a second booking transaction waits here, so its
-- trg_check_redeem sees the committed balance and MAX(transaction_no) + 1 cannot collide.
-- Always locked in membership_no order (also in lock_memberships_of_booking) -> no deadlocks.
SELECT membership_no FROM membership
WHERE  customer_id = :customer_id
ORDER  BY membership_no
FOR UPDATE;

-- @lock_memberships_of_booking
SELECT m.membership_no
FROM   membership m
WHERE  m.customer_id = (SELECT customer_id FROM booking WHERE booking_id = :booking_id)
ORDER  BY m.membership_no
FOR UPDATE;

-- @membership_booking_match
-- True if the membership's program is active, the booking belongs to the member and the
-- program's company operates at least one trip of the booking (ticket -> trip -> route).
SELECT EXISTS (
    SELECT 1
    FROM   membership m
    JOIN   loyalty_program lp ON lp.program_id = m.program_id AND lp.is_active
    JOIN   booking bk         ON bk.booking_id = :booking_id AND bk.customer_id = m.customer_id
    JOIN   ticket tk          ON tk.booking_id = bk.booking_id
    JOIN   trip t             ON t.trip_id     = tk.trip_id
    JOIN   route r            ON r.route_id    = t.route_id AND r.company_id = lp.company_id
    WHERE  m.membership_no = :membership_no
) AS ok;

-- @insert_redeem_tx
-- First statement of the design's redeem_points. trg_check_redeem rejects it if the balance is too low.
INSERT INTO point_transaction (membership_no, transaction_no, booking_id, points, transaction_type)
SELECT :membership_no, COALESCE(MAX(transaction_no), 0) + 1, :booking_id, -(:points::int), 'redeem'
FROM   point_transaction
WHERE  membership_no = :membership_no
RETURNING transaction_no, points;

-- @insert_points_payment
-- Second statement of the design's redeem_points: the part of the price paid with points.
INSERT INTO payment (booking_id, amount, payment_type, payment_method, transaction_ref)
SELECT :booking_id, :points::int * lp.point_value, 'charge', 'points',
       'PT-' || :membership_no || '-' || :booking_id
FROM   membership m JOIN loyalty_program lp ON lp.program_id = m.program_id
WHERE  m.membership_no = :membership_no
RETURNING payment_id, amount;

-- @earn_points
-- Design query + RETURNING, and a guard so that calling it twice for a booking does not earn twice.
-- trg_update_tier moves the membership to the new tier afterwards.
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
  AND  NOT EXISTS (SELECT 1 FROM point_transaction px
                   WHERE px.membership_no = m.membership_no AND px.booking_id = bk.booking_id
                     AND px.transaction_type = 'earn')
GROUP  BY m.membership_no, bk.booking_id, lp.points_per_try, lt.bonus_multiplier
HAVING FLOOR(SUM(tk.price_paid) * lp.points_per_try * lt.bonus_multiplier) > 0
RETURNING membership_no, points;

-- ------------------------------------------------------------ company side

-- @insert_program
INSERT INTO loyalty_program (company_id, program_name, points_per_try, point_value)
VALUES (:company_id, :program_name, :points_per_try, :point_value)
RETURNING program_id;

-- @insert_tier
-- Only into a program of this company (no row -> 404).
INSERT INTO loyalty_tier (program_id, tier_name, min_points, bonus_multiplier)
SELECT program_id, :tier_name, :min_points, :bonus_multiplier
FROM   loyalty_program
WHERE  program_id = :program_id AND company_id = :company_id
RETURNING program_id, tier_name;

-- @insert_perk
INSERT INTO tier_perk (program_id, tier_name, perk)
SELECT program_id, :tier_name, :perk
FROM   loyalty_program
WHERE  program_id = :program_id AND company_id = :company_id
RETURNING program_id, tier_name, perk;

-- @delete_perk
DELETE FROM tier_perk tp
USING  loyalty_program lp
WHERE  lp.program_id = tp.program_id AND lp.company_id = :company_id
  AND  tp.program_id = :program_id AND tp.tier_name = :tier_name AND tp.perk = :perk
RETURNING tp.perk;

-- @program_owner
-- The program if it belongs to the company (ownership check).
SELECT program_id, program_name, is_active
FROM   loyalty_program
WHERE  program_id = :program_id AND company_id = :company_id;

-- @program_tiers
SELECT tier_name, min_points, bonus_multiplier
FROM   loyalty_tier
WHERE  program_id = :program_id
ORDER  BY min_points;

-- @retier_members
-- After a tier is added: same rule as trg_update_tier (highest tier reached by lifetime points),
-- so existing members who already have enough points move up immediately.
UPDATE membership m
SET    tier_name = (SELECT lt.tier_name
                    FROM loyalty_tier lt
                    WHERE lt.program_id = m.program_id
                      AND lt.min_points <= (SELECT COALESCE(SUM(points), 0)
                                            FROM point_transaction
                                            WHERE membership_no = m.membership_no AND points > 0)
                    ORDER BY lt.min_points DESC
                    LIMIT 1)
WHERE  m.program_id = :program_id;

-- @company_programs
-- The company's programs with their tiers (ordered by min_points), perks and member count.
SELECT lp.program_id, lp.program_name, lp.points_per_try, lp.point_value, lp.is_active,
       (SELECT COUNT(*) FROM membership m WHERE m.program_id = lp.program_id) AS member_count,
       COALESCE((SELECT JSON_AGG(JSON_BUILD_OBJECT(
                          'tier_name', lt.tier_name,
                          'min_points', lt.min_points,
                          'bonus_multiplier', lt.bonus_multiplier,
                          'perks', COALESCE((SELECT JSON_AGG(tp.perk ORDER BY tp.perk) FROM tier_perk tp
                                             WHERE tp.program_id = lt.program_id
                                               AND tp.tier_name = lt.tier_name),
                                            '[]'::json))
                        ORDER BY lt.min_points)
                 FROM loyalty_tier lt WHERE lt.program_id = lp.program_id), '[]'::json) AS tiers
FROM   loyalty_program lp
WHERE  lp.company_id = :company_id
ORDER  BY lp.program_name;

-- @set_program_active
UPDATE loyalty_program SET is_active = :is_active
WHERE  program_id = :program_id AND company_id = :company_id
RETURNING program_id, is_active;

-- @program_members
SELECT ms.membership_no, cu.first_name || ' ' || cu.last_name AS customer_name,
       ms.tier_name, ms.points_balance, ms.lifetime_points, ms.enrollment_date
FROM   v_membership_status ms
JOIN   loyalty_program lp ON lp.program_id = ms.program_id
JOIN   customer cu        ON cu.user_id    = ms.customer_id
WHERE  ms.program_id = :program_id AND lp.company_id = :company_id
ORDER  BY ms.lifetime_points DESC, ms.membership_no;

-- @program_report
-- (design query + program_id, so the page can link the rows to the members table)
SELECT lp.program_id, lp.program_name, ms.tier_name,
       COUNT(*)                 AS members,
       SUM(ms.points_balance)   AS outstanding_points,
       SUM(ms.lifetime_points)  AS points_earned
FROM   loyalty_program lp
JOIN   v_membership_status ms ON ms.program_id = lp.program_id
WHERE  lp.company_id = :company_id
GROUP  BY lp.program_id, lp.program_name, ms.tier_name
ORDER  BY lp.program_name, MIN(ms.lifetime_points);
