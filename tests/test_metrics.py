"""Cross-check DuckDB SQL metrics against pure Pandas calculations."""

from __future__ import annotations

import json
import pandas as pd

from src.config import DQ_SUMMARY_JSON, ORDERS_CLEAN_PARQUET, REPORTS_DIR
from src.data_loader import load_raw_dataset
from src.metrics import compute_python_crosschecks
from src.sql_engine import execute_readonly_query, is_safe_readonly_sql


def test_sql_matches_python_metrics():
    orders = pd.read_parquet(ORDERS_CLEAN_PARQUET)
    raw = load_raw_dataset()
    dq = json.loads(DQ_SUMMARY_JSON.read_text(encoding="utf-8"))
    py = compute_python_crosschecks(orders, raw.experiment_assignment, dq)

    # Verify Q1 delivered orders
    sql_q1 = int(execute_readonly_query("SELECT COUNT(*) AS n FROM orders_delivered").iloc[0, 0])
    assert sql_q1 == py["q1_total_delivered"] == 316981

    # Verify Q3 night share
    sql_q3 = float(
        execute_readonly_query(
            "SELECT 100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*) FROM orders_delivered WHERE since_launch = TRUE"
        ).iloc[0, 0]
    )
    assert abs(sql_q3 - py["q3_night_share_pct"]) < 1e-6

    # Verify Q5 on-time %
    sql_q5 = execute_readonly_query(
        "SELECT day_part, 100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) AS p "
        "FROM orders_delivered WHERE since_launch = TRUE GROUP BY day_part"
    ).set_index("day_part")["p"].to_dict()
    assert abs(sql_q5["Night"] - py["q5_ontime_night_pct"]) < 1e-6
    assert abs(sql_q5["Day"] - py["q5_ontime_day_pct"]) < 1e-6

    # Verify Q8 night repeat rate
    sql_q8 = float(
        execute_readonly_query(
            "WITH cn AS (SELECT customer_id, COUNT(*) AS c FROM orders_delivered WHERE since_launch AND is_night GROUP BY customer_id) "
            "SELECT 100.0 * SUM(CASE WHEN c >= 2 THEN 1 ELSE 0 END) / COUNT(*) FROM cn"
        ).iloc[0, 0]
    )
    assert abs(sql_q8 - py["q8_night_repeat_rate_pct"]) < 1e-6

    # Verify Q9 refund rate
    sql_q9 = execute_readonly_query(
        "SELECT day_part, 100.0 * SUM(refund_gmv) / SUM(gmv) AS r FROM orders_delivered WHERE since_launch GROUP BY day_part"
    ).set_index("day_part")["r"].to_dict()
    assert abs(sql_q9["Night"] - py["q9_refund_rate_night_pct"]) < 1e-6
    assert abs(sql_q9["Day"] - py["q9_refund_rate_day_pct"]) < 1e-6

    # Verify answer_table.csv has all 12 rows
    ans = pd.read_csv(REPORTS_DIR / "answer_table.csv")
    assert len(ans) == 12
    assert ans["question_number"].tolist() == [f"Q{i}" for i in range(1, 13)]


def test_readonly_sql_guard():
    assert is_safe_readonly_sql("SELECT COUNT(*) FROM orders_delivered")[0] is True
    assert is_safe_readonly_sql("WITH x AS (SELECT 1) SELECT * FROM x")[0] is True
    assert is_safe_readonly_sql("DROP TABLE orders_delivered")[0] is False
    assert is_safe_readonly_sql("DELETE FROM orders_delivered")[0] is False
    assert is_safe_readonly_sql("SELECT 1; DROP TABLE orders_delivered")[0] is False
