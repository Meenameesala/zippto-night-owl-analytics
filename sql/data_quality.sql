-- Zippto Night Owl: Data Quality Audit Queries

-- @name: dq_summary_table
SELECT * FROM data_quality_report;

-- @name: dq_raw_status_breakdown
SELECT
    status,
    is_test,
    COUNT(*) AS raw_rows,
    SUM(CASE WHEN is_duplicate_order_id THEN 1 ELSE 0 END) AS dup_rows
FROM raw_orders_audit
GROUP BY status, is_test
ORDER BY status, is_test;

-- @name: dq_city_normalization_impact
SELECT
    city_raw,
    city AS city_canonical,
    COUNT(*) AS delivered_orders
FROM orders_delivered
GROUP BY city_raw, city
ORDER BY city, delivered_orders DESC;

-- @name: dq_refund_linkage_check
SELECT
    COUNT(*) AS total_refund_rows,
    SUM(CASE WHEN orig_gmv IS NULL THEN 1 ELSE 0 END) AS unmatched_refunds,
    ROUND(AVG(refund_ratio) * 100, 2) AS avg_refund_pct_of_orig,
    ROUND(SUM(refund_gmv), 2) AS total_refunded_gmv
FROM refunds_clean;
