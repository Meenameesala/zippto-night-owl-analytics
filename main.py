"""End-to-end Zippto Night Owl pipeline runner.

Runs:
1. Raw data loading (never modifies raw files)
2. Data cleaning + Data Quality Report + Validation
3. Feature engineering + complete store-night cost grid
4. DuckDB persistence + Parquet exports
5. Official 12 business questions via SQL + Python cross-check
6. Unit economics, Experiment analysis, Customer insights, 4-week Demand forecast
7. Reports (answer_table.csv, charts, PDF generated via report_generator)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    CLEANED_OUT_DIR,
    DQ_REPORT_CSV,
    DQ_SUMMARY_JSON,
    ORDERS_CLEAN_PARQUET,
    REFUNDS_CLEAN_PARQUET,
    CANCELLED_CLEAN_PARQUET,
    STORE_NIGHTS_PARQUET,
    ensure_directories,
)
from src.data_cleaning import clean_orders_data
from src.data_loader import load_raw_dataset
from src.data_validation import validate_cleaned_data
from src.experiment_analysis import run_experiment_analysis
from src.feature_engineering import engineer_features
from src.forecasting import build_night_demand_forecast
from src.metrics import compute_business_answers, compute_python_crosschecks, save_answer_table
from src.sql_engine import build_duckdb_database
from src.unit_economics import compute_unit_economics_summary


def compute_customer_insights(orders_enriched: pd.DataFrame) -> Dict[str, object]:
    """Compute repeat behavior, segments, and daytime halo of night customers."""
    sl = orders_enriched[orders_enriched["since_launch"]]
    night = sl[sl["is_night"]]
    day = sl[~sl["is_night"]]

    night_cnt = night.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_contrib=("contribution", "sum"),
        city=("city", "first"),
    )
    day_cnt = day.groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
    )

    cust_all = sl[["customer_id", "city"]].drop_duplicates().merge(
        night_cnt.drop(columns=["city"]), on="customer_id", how="left"
    ).merge(day_cnt, on="customer_id", how="left")
    cust_all["night_orders"] = cust_all["night_orders"].fillna(0).astype(int)
    cust_all["night_gmv"] = cust_all["night_gmv"].fillna(0.0)
    cust_all["night_contrib"] = cust_all["night_contrib"].fillna(0.0)
    cust_all["day_orders"] = cust_all["day_orders"].fillna(0).astype(int)
    cust_all["day_gmv"] = cust_all["day_gmv"].fillna(0.0)

    cust_all["segment"] = np.select(
        [
            cust_all["night_orders"] >= 3,
            cust_all["night_orders"] == 2,
            cust_all["night_orders"] == 1,
        ],
        [
            "Night Power (3+)",
            "Night Repeat (2)",
            "Night One-Time (1)",
        ],
        default="Day Only (0)",
    )

    night_only_or_both = cust_all[cust_all["night_orders"] >= 1]
    day_only = cust_all[cust_all["night_orders"] == 0]

    # Pre- vs post-launch daytime orders for night adopters (clean halo check!)
    pre_day = (
        orders_enriched[(~orders_enriched["since_launch"]) & (~orders_enriched["is_night"])]
        .groupby("customer_id")["order_id"]
        .count()
        .rename("pre_day_orders")
    )
    cust_all = cust_all.merge(pre_day, on="customer_id", how="left")
    cust_all["pre_day_orders"] = cust_all["pre_day_orders"].fillna(0)
    cust_all["day_order_delta"] = cust_all["day_orders"] - cust_all["pre_day_orders"]

    return {
        "total_night_customers": int(len(night_only_or_both)),
        "repeat_night_customers": int((night_only_or_both["night_orders"] >= 2).sum()),
        "night_repeat_rate_pct": float((night_only_or_both["night_orders"] >= 2).mean() * 100.0),
        "avg_night_orders_per_night_cust": float(night_only_or_both["night_orders"].mean()),
        "night_cust_day_orders": float(night_only_or_both["day_orders"].mean()),
        "day_only_day_orders": float(day_only["day_orders"].mean()),
        "night_cust_pre_day_orders": float(cust_all.loc[cust_all["night_orders"] >= 1, "pre_day_orders"].mean()),
        "day_only_pre_day_orders": float(cust_all.loc[cust_all["night_orders"] == 0, "pre_day_orders"].mean()),
        "night_cust_day_delta": float(cust_all.loc[cust_all["night_orders"] >= 1, "day_order_delta"].mean()),
        "day_only_day_delta": float(cust_all.loc[cust_all["night_orders"] == 0, "day_order_delta"].mean()),
        "freq_dist": night_cnt["night_orders"].clip(upper=8).value_counts().sort_index().reset_index().rename(
            columns={"night_orders": "orders_bucket", "count": "customers"}
        ),
        "segments": (
            cust_all.groupby("segment", as_index=False)
            .agg(
                customers=("customer_id", "count"),
                avg_night_orders=("night_orders", "mean"),
                avg_day_orders=("day_orders", "mean"),
                avg_day_delta=("day_order_delta", "mean"),
                total_night_gmv=("night_gmv", "sum"),
                total_night_contrib=("night_contrib", "sum"),
            )
        ),
        "by_city": (
            night_cnt.groupby("city", as_index=False)
            .agg(
                night_customers=("customer_id", "count"),
                repeat_customers=("night_orders", lambda s: int((s >= 2).sum())),
                repeat_rate_pct=("night_orders", lambda s: float((s >= 2).mean() * 100.0)),
                avg_night_orders=("night_orders", "mean"),
            )
        ),
    }


def run_pipeline(generate_reports: bool = True) -> Dict[str, object]:
    ensure_directories()
    print("1/6 Loading raw dataset...")
    raw = load_raw_dataset()

    print("2/6 Cleaning orders & building Data Quality report...")
    clean = clean_orders_data(raw)
    checks = validate_cleaned_data(clean, raw)
    failed = [c for c in checks if not c["passed"]]
    if failed:
        print("VALIDATION FAILURES:", failed)
        raise RuntimeError(f"Data validation failed: {failed}")
    print(f"    All {len(checks)}/{len(checks)} validation checks PASSED.")

    print("3/6 Engineering features & complete store-night cost grid...")
    orders_enriched, store_nights = engineer_features(clean.delivered_clean, raw)

    # Save cleaned outputs & DuckDB
    orders_enriched.to_parquet(ORDERS_CLEAN_PARQUET, index=False)
    clean.refunds_clean.to_parquet(REFUNDS_CLEAN_PARQUET, index=False)
    clean.cancelled_clean.to_parquet(CANCELLED_CLEAN_PARQUET, index=False)
    store_nights.to_parquet(STORE_NIGHTS_PARQUET, index=False)
    clean.dq_report.to_csv(DQ_REPORT_CSV, index=False, encoding="utf-8-sig")
    DQ_SUMMARY_JSON.write_text(json.dumps(clean.dq_summary, indent=2, default=str), encoding="utf-8")

    # Export clean summary CSV copy to outputs/cleaned_data/
    clean.dq_report.to_csv(CLEANED_OUT_DIR / "data_quality_report.csv", index=False, encoding="utf-8-sig")
    store_nights.to_csv(CLEANED_OUT_DIR / "store_nights.csv", index=False, encoding="utf-8-sig")

    print("4/6 Building DuckDB database & running all 12 official SQL questions...")
    db_path = build_duckdb_database(
        orders_enriched=orders_enriched,
        refunds_clean=clean.refunds_clean,
        cancelled_clean=clean.cancelled_clean,
        store_nights=store_nights,
        dq_report=clean.dq_report,
        dq_summary=clean.dq_summary,
        raw=raw,
    )
    ans_df = compute_business_answers(db_path=db_path)
    save_answer_table(ans_df)
    py_checks = compute_python_crosschecks(orders_enriched, raw.experiment_assignment, clean.dq_summary)

    print("5/6 Computing Unit Economics, Experiment Analysis, Customer Insights & 4-Week Forecast...")
    ue = compute_unit_economics_summary(orders_enriched[orders_enriched["since_launch"]], store_nights)
    exp = run_experiment_analysis(orders_enriched, raw.experiment_assignment, raw.customers, n_boot=1000)
    cust = compute_customer_insights(orders_enriched)
    fc = build_night_demand_forecast(orders_enriched, horizon_days=28)

    results = {
        "dq_report": clean.dq_report,
        "dq_summary": clean.dq_summary,
        "validation_checks": checks,
        "answers_df": ans_df,
        "py_checks": py_checks,
        "ue": ue,
        "exp": exp,
        "customer_metrics": cust,
        "forecast": fc,
        "db_path": str(db_path),
    }

    if generate_reports:
        print("6/6 Generating publication-quality charts & PDF/Markdown reports...")
        from src.report_generator import generate_all_reports

        generate_all_reports(results, orders_enriched)

    print("\n=== PIPELINE COMPLETE ===")
    print(ans_df[["question_number", "answer"]].to_string(index=False))
    return results


if __name__ == "__main__":
    run_pipeline(generate_reports=False)
