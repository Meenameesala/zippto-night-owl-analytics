-- Zippto Night Owl: Experiment Analysis Queries

-- @name: exp_weekly_novelty
WITH grp_sizes AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
wk AS (
    SELECT
        exp_week,
        experiment_group,
        COUNT(*) AS night_orders,
        COUNT(DISTINCT customer_id) AS night_converters,
        ROUND(SUM(contribution), 2) AS total_night_contribution
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY exp_week, experiment_group
)
SELECT
    w.exp_week,
    w.experiment_group,
    g.assigned_users,
    w.night_orders,
    ROUND(1.0 * w.night_orders / g.assigned_users, 5) AS orders_per_user,
    ROUND(100.0 * w.night_converters / g.assigned_users, 3) AS conversion_pct,
    ROUND(w.total_night_contribution / g.assigned_users, 2) AS cm_per_user
FROM wk w
JOIN grp_sizes g ON w.experiment_group = g.experiment_group
ORDER BY w.exp_week, w.experiment_group DESC;

-- @name: exp_city_balance
SELECT
    c.city,
    ea.experiment_group,
    COUNT(*) AS assigned_users
FROM experiment_assignment ea
JOIN customers c ON ea.customer_id = c.customer_id
GROUP BY c.city, ea.experiment_group
ORDER BY c.city, ea.experiment_group;
