# Zippto Night Owl: report

## Data quality
Raw rows: 340,249. After deduplication: 336,547. Delivered after cleaning: 316,981.

| Issue | Rows affected | Fix |
|---|---|---|
| Duplicate order rows | 3,702 (1,133 exact, 2,569 by order_id) | Keep one row per order_id |
| Test orders | 917 raw, 900 after dedup | Removed |
| City spellings (13 variants) | 102,359 raw rows non-canonical | Mapped to 4 cities |
| UTC timestamps (legacy_pos) | 102,224 raw | Converted to IST (+05:30) |
| Refunds as negative rows | 10,005 | Linked to the original order, not counted as orders |
| Cancelled orders | 8,661 | Excluded from delivered |

## The 12 answers (queries below, same numbering)
| Q | Answer |
|---|---|
| 1 | 316,981 |
| 2 | Bengaluru ₹3,21,23,771.74; Mumbai ₹2,91,64,027.49; Gurugram ₹1,70,17,372.66; Hyderabad ₹1,68,15,852.52 |
| 3 | 16.89% |
| 4 | Night ₹475.08; day ₹575.30 |
| 5 | Night 80.31%; day 66.58% |
| 6 | Night ₹-21.52; day ₹97.17 |
| 7 | Hyderabad (₹-52.14) |
| 8 | 85.72% |
| 9 | Night 2.72%; day 1.81% |
| 10 | 3,702 |
| 11 | 102,224 |
| 12 | Free 0.7467; control 0.6501; lift +14.85% |

## Contribution margin per order by city and hour band (₹, since launch)
Night includes store cost for all store-nights.

| City | 00-04 | 04-10 | 10-16 | 16-20 | 20-24 |
|---|---|---|---|---|---|
| Bengaluru | -1.77 | 98.01 | 98.86 | 96.97 | 94.44 |
| Mumbai | -9.41 | 97.36 | 98.29 | 97.32 | 95.52 |
| Gurugram | -50.65 | 97.75 | 98.79 | 98.29 | 95.43 |
| Hyderabad | -52.14 | 97.38 | 97.53 | 97.89 | 95.72 |

## Experiment statistics
21,098 free-delivery and 20,902 control users (SRM p = 0.34). Metrics are per assigned user unless stated. Output of notebook 03:
```
pre_orders: control=3.4141 free=3.4076 diff=-0.0065 CI=[-0.0648, 0.0517] p=0.826
night_orders: control=0.6501 free=0.7467 diff=0.0966 CI=[0.0670, 0.1262] p=1.66e-10
night_conv: control=0.2118 free=0.2153 diff=0.0035 CI=[-0.0043, 0.0114] p=0.377
all_orders: control=4.0714 free=4.2006 diff=0.1292 CI=[0.0635, 0.1949] p=0.000115
night_cm_before_store: control=40.2984 free=27.8211 diff=-12.4774 CI=[-14.1554, -10.7993] p=5.5e-48
all_cm_after_store: control=326.1314 free=311.9727 diff=-14.1587 CI=[-20.3885, -7.9289] p=8.43e-06
gmv per night order: diff=0.99 CI=[-4.34  5.99]
cm per night order: diff=-24.73 CI=[-25.87 -23.63]
```

## Queries
The views they use are created in `sql/run_sql_check.py`.
```sql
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
```
