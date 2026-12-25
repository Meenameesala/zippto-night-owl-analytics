-- Zippto Night Owl: Unit Economics Queries

-- @name: ue_hourly_profitability
SELECT
    hour_ist,
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov,
    ROUND(AVG(net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(rider_cost), 2) AS rider_cost_per_order,
    ROUND(AVG(packaging_cost), 2) AS packaging_per_order,
    ROUND(AVG(store_night_cost), 2) AS store_cost_per_order,
    ROUND(AVG(contribution), 2) AS cm_per_order,
    ROUND(SUM(contribution), 2) AS total_contribution
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY hour_ist, day_part
ORDER BY hour_ist;

-- @name: ue_store_night_profitability
WITH store_ord AS (
    SELECT
        store_id,
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost + packaging_cost) AS variable_cost
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY store_id, city
),
store_fix AS (
    SELECT
        store_id,
        COUNT(*) AS active_nights,
        SUM(CASE WHEN is_zero_order_night THEN 1 ELSE 0 END) AS zero_order_nights,
        SUM(store_night_cost) AS total_store_cost
    FROM store_nights
    GROUP BY store_id
)
SELECT
    o.store_id,
    o.city,
    f.active_nights,
    f.zero_order_nights,
    o.night_orders,
    ROUND(1.0 * o.night_orders / f.active_nights, 1) AS avg_orders_per_night,
    ROUND(o.net_revenue - o.variable_cost - f.total_store_cost, 2) AS total_contribution,
    ROUND((o.net_revenue - o.variable_cost - f.total_store_cost) / o.night_orders, 2) AS cm_per_order
FROM store_ord o
JOIN store_fix f ON o.store_id = f.store_id
ORDER BY cm_per_order ASC;

-- @name: ue_weekly_night_vs_day
SELECT
    week_num,
    week_label,
    day_part,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gmv,
    ROUND(SUM(net_revenue), 2) AS net_revenue,
    ROUND(SUM(contribution), 2) AS total_contribution,
    ROUND(AVG(contribution), 2) AS cm_per_order
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY week_num, week_label, day_part
ORDER BY week_num, day_part DESC;
