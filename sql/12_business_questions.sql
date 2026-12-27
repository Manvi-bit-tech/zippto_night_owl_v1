-- Q1. How many delivered orders are there after cleaning (all 16 weeks)? -> 316,981
SELECT COUNT(*) AS delivered_orders
FROM orders_clean
WHERE status = 'DELIVERED';

-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
WITH refunds AS (
  SELECT regexp_replace(order_id,'-R$','') AS order_id, -SUM(gmv) AS refund
  FROM orders_clean WHERE status='REFUNDED' GROUP BY 1)
SELECT city_clean, ROUND(SUM(gmv - COALESCE(refund,0)),2) AS net_gmv
FROM orders_clean LEFT JOIN refunds USING (order_id)
WHERE status='DELIVERED' AND created_at_ist >= '2026-09-28'
GROUP BY 1 ORDER BY 2 DESC;

-- Q3. Share of orders since launch that are night orders (%). -> 16.89%
SELECT
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
FROM orders_clean
WHERE status = 'DELIVERED'
  AND created_at_ist >= '2026-09-28';

-- Q4. Average order value (GMV) of night and of day orders since launch.
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS window_type,
    ROUND(AVG(gmv), 2) AS aov
FROM orders_clean
WHERE status = 'DELIVERED'
  AND created_at_ist >= '2026-09-28'
GROUP BY is_night;

-- Q5. On-time % (delivered within the promised minutes) for night and day orders since launch
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS window_type,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
FROM orders_clean
WHERE status = 'DELIVERED'
  AND created_at_ist >= '2026-09-28'
GROUP BY is_night;

-- Q6. Contribution margin per order for night and day orders since launch (net revenue after discounts, minus rider, packaging and night store cost, including store-nights with no orders).
-- (incl. zero-order store-nights: 16 night-enabled stores * 56 nights * 2300 = INR 2,060,800))
SELECT
    'Night' AS window_type,
    ROUND((SUM(cm1) - (16 * 56 * 2300.0)) / COUNT(*), 2) AS cm_per_order
FROM delivered_night_post
UNION ALL
SELECT
    'Day' AS window_type,
    ROUND(AVG(cm1), 2) AS cm_per_order
FROM delivered_day_post;

-- Q7. Which city has the most negative contribution margin per night order? -> Hyderabad (-52.14)
SELECT
    city_clean,
    ROUND((SUM(cm1) - (4 * 56 * 2300.0)) / COUNT(*), 2) AS cm2_per_night_order
FROM delivered_night_post
GROUP BY city_clean
ORDER BY cm2_per_night_order ASC;

-- Q8. Night repeat rate: of customers with a night order since launch, what % placed 2 or more? -> 85.72%
WITH cust_counts AS (
    SELECT customer_id, COUNT(*) AS n_orders
    FROM delivered_night_post
    GROUP BY customer_id
)
SELECT ROUND(100.0 * AVG(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END), 2) AS night_repeat_rate_pct
FROM cust_counts;

-- Q9. Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
WITH refunds AS (
  SELECT regexp_replace(order_id,'-R$','') AS order_id, -SUM(gmv) AS refund
  FROM orders_clean WHERE status='REFUNDED' GROUP BY 1)
SELECT is_night, ROUND(100*SUM(COALESCE(refund,0))/SUM(gmv),2) AS refund_rate_pct
FROM orders_clean LEFT JOIN refunds USING (order_id)
WHERE status='DELIVERED' AND created_at_ist >= '2026-09-28'
GROUP BY 1;

-- Q10. How many duplicate order rows did you remove? -> 3,702 (1,133 exact + 2,569 order_id)
SELECT
    (SELECT COUNT(*) FROM orders_raw) - (SELECT COUNT(DISTINCT order_id) FROM orders_raw) AS duplicates_removed;

-- Q11. How many raw rows have timestamps in UTC? -> 102,224
-- SELECT COUNT(*) AS raw_utc_rows
-- FROM orders_raw
-- WHERE created_at LIKE '%Z';
-- Q11. Raw rows with timestamps in UTC -> 102,224
SELECT COUNT(*) AS raw_utc_rows
FROM orders_raw
WHERE CAST(created_at AS VARCHAR) LIKE '%Z'
   OR source_system = 'legacy_pos';

-- Q12. Experiment: night orders per assigned user in the free-delivery and control groups since launch, and the % lift.
WITH u AS (
  SELECT e.experiment_group, e.customer_id, COUNT(o.order_id) AS n
  FROM experiment_assignment e
  LEFT JOIN delivered_night_post o USING (customer_id)
  GROUP BY 1,2),
g AS (SELECT experiment_group, AVG(n) AS per_user FROM u GROUP BY 1)
SELECT t.per_user AS free, c.per_user AS control,
       ROUND(100*(t.per_user/c.per_user - 1),2) AS lift_pct
FROM g t, g c
WHERE t.experiment_group='free_delivery' AND c.experiment_group='control';