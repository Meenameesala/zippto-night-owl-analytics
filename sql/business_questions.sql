-- Zippto Night Owl: Official 12 Business Questions (DuckDB SQL)
-- Definitions:
--   Night = 00:00 to before 04:00 IST (is_night = TRUE)
--   Since launch = >= 2026-09-28 00:00 IST (since_launch = TRUE)
--   Cleaned delivered non-test orders live in `orders_delivered`
--   Refunds linked by base order_id (no double counting)

-- @name: q01_total_delivered_orders
SELECT
    COUNT(*) AS total_delivered_orders
FROM orders_delivered;

-- @name: q02_net_gmv_by_city
SELECT
    ROW_NUMBER() OVER (ORDER BY SUM(net_gmv) DESC) AS rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv DESC;

-- @name: q03_night_order_share
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders_delivered
WHERE since_launch = TRUE;

-- @name: q04_aov_night_vs_day
SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov,
    ROUND(AVG(net_gmv), 2) AS net_aov
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part DESC;

-- @name: q05_on_time_pct
SELECT
    day_part,
    COUNT(*) AS orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 4) AS on_time_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part DESC;

-- @name: q06_contribution_margin_per_order
WITH store_night_total AS (
    SELECT
        SUM(store_night_cost) AS total_fixed_store_cost,
        SUM(CASE WHEN is_zero_order_night THEN store_night_cost ELSE 0 END) AS zero_order_store_cost
    FROM store_nights
),
agg AS (
    SELECT
        day_part,
        COUNT(*) AS orders,
        SUM(net_revenue) AS net_revenue,
        SUM(net_revenue_pre_refund) AS net_revenue_pre_refund,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(store_night_cost) AS allocated_store_cost
    FROM orders_delivered
    WHERE since_launch = TRUE
    GROUP BY day_part
)
SELECT
    a.day_part,
    a.orders,
    ROUND(a.net_revenue, 2) AS net_revenue,
    ROUND(a.rider_cost + a.packaging_cost + a.allocated_store_cost +
        CASE WHEN a.day_part = 'Night' THEN s.zero_order_store_cost ELSE 0 END, 2) AS total_cost,
    ROUND((a.net_revenue - (a.rider_cost + a.packaging_cost + a.allocated_store_cost +
        CASE WHEN a.day_part = 'Night' THEN s.zero_order_store_cost ELSE 0 END)), 2) AS total_contribution,
    ROUND((a.net_revenue - (a.rider_cost + a.packaging_cost + a.allocated_store_cost +
        CASE WHEN a.day_part = 'Night' THEN s.zero_order_store_cost ELSE 0 END)) / a.orders, 4) AS cm_per_order,
    ROUND((a.net_revenue_pre_refund - (a.rider_cost + a.packaging_cost + a.allocated_store_cost +
        CASE WHEN a.day_part = 'Night' THEN s.zero_order_store_cost ELSE 0 END)) / a.orders, 4) AS cm_per_order_pre_refund
FROM agg a
CROSS JOIN store_night_total s
ORDER BY a.day_part DESC;

-- @name: q07_worst_city_night_margin
WITH city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost + packaging_cost) AS variable_cost
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city
),
city_fixed AS (
    SELECT
        city,
        SUM(store_night_cost) AS total_store_night_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    ROUND(o.net_revenue - o.variable_cost - f.total_store_night_cost, 2) AS total_contribution,
    ROUND((o.net_revenue - o.variable_cost - f.total_store_night_cost) / o.night_orders, 4) AS cm_per_night_order
FROM city_orders o
JOIN city_fixed f ON o.city = f.city
ORDER BY cm_per_night_order ASC;

-- @name: q08_night_repeat_rate
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS total_night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- @name: q09_refund_rate
SELECT
    day_part,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 4) AS refund_rate_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part DESC;

-- @name: q10_duplicates_removed
SELECT
    SUM(CASE WHEN is_duplicate_order_id THEN 1 ELSE 0 END) AS duplicates_removed,
    (SELECT CAST(metric_value AS BIGINT) FROM pipeline_metadata WHERE metric_key = 'raw_exact_duplicates') AS exact_raw_duplicates,
    SUM(CASE WHEN is_duplicate_order_id AND status = 'DELIVERED' AND NOT is_test THEN 1 ELSE 0 END) AS dup_delivered_non_test,
    SUM(CASE WHEN is_duplicate_order_id AND status = 'REFUNDED' THEN 1 ELSE 0 END) AS dup_refunded,
    SUM(CASE WHEN is_duplicate_order_id AND status = 'CANCELLED' THEN 1 ELSE 0 END) AS dup_cancelled,
    SUM(CASE WHEN is_duplicate_order_id AND is_test THEN 1 ELSE 0 END) AS dup_test
FROM raw_orders_audit;

-- @name: q11_utc_raw_rows
SELECT
    SUM(CASE WHEN source_system = 'legacy_pos' OR has_utc_z THEN 1 ELSE 0 END) AS utc_raw_rows,
    SUM(CASE WHEN source_system = 'app' AND NOT has_utc_z THEN 1 ELSE 0 END) AS ist_raw_rows,
    COUNT(*) AS total_raw_rows
FROM raw_orders_audit;

-- @name: q12_experiment_lift
WITH user_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
),
grp AS (
    SELECT
        ea.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(COALESCE(un.night_orders, 0)) AS total_night_orders,
        AVG(COALESCE(un.night_orders, 0.0)) AS night_orders_per_user
    FROM experiment_assignment ea
    LEFT JOIN user_night un ON ea.customer_id = un.customer_id
    GROUP BY ea.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user
FROM grp
ORDER BY experiment_group DESC;
