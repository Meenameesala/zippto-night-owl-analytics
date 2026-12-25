"""Automated tests for experiment analysis denominator, balance, and lift."""

from __future__ import annotations

import pandas as pd

from src.config import ORDERS_CLEAN_PARQUET
from src.data_loader import load_raw_dataset
from src.experiment_analysis import run_experiment_analysis
from src.sql_engine import execute_readonly_query


def test_experiment_uses_all_assigned_users():
    orders = pd.read_parquet(ORDERS_CLEAN_PARQUET)
    raw = load_raw_dataset()
    res = run_experiment_analysis(orders, raw.experiment_assignment, raw.customers, n_boot=200)

    summ = res["summary_table"].set_index("experiment_group")
    assert int(summ["assigned_users"].sum()) == len(raw.experiment_assignment) == 42000
    assert res["balance"]["srm_p"] > 0.05  # No sample ratio mismatch

    # Cross-check orders per assigned user against DuckDB SQL
    sql_exp = execute_readonly_query(
        """
        WITH un AS (
            SELECT customer_id, COUNT(*) AS n
            FROM orders_delivered WHERE since_launch AND is_night GROUP BY customer_id
        )
        SELECT ea.experiment_group, AVG(COALESCE(un.n, 0.0)) AS opu
        FROM experiment_assignment ea LEFT JOIN un ON ea.customer_id = un.customer_id
        GROUP BY ea.experiment_group
        """
    ).set_index("experiment_group")["opu"].to_dict()

    assert abs(summ.loc["free_delivery", "night_orders_per_user"] - sql_exp["free_delivery"]) < 1e-6
    assert abs(summ.loc["control", "night_orders_per_user"] - sql_exp["control"]) < 1e-6

    # Novelty decay check: Week 1 lift > Week 8 lift
    wk_lift = res["weekly_lift"].set_index("exp_week")["pct_lift"]
    assert wk_lift.loc[1] > wk_lift.loc[8]
