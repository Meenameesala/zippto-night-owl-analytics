"""Zippto Night Owl — Main Streamlit Dashboard Entry Point."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.components.filters import render_global_filters
from dashboard.components.sidebar import render_sidebar
from dashboard.pages import (
    ask_data,
    customer_insights,
    data_quality,
    demand_forecast,
    executive_overview,
    experiment_analysis,
    sql_explorer,
    unit_economics,
)
from main import compute_customer_insights, run_pipeline
from src.config import (
    DQ_REPORT_CSV,
    DQ_SUMMARY_JSON,
    DUCKDB_PATH,
    ORDERS_CLEAN_PARQUET,
    REPORTS_DIR,
    STORE_NIGHTS_PARQUET,
)
from src.experiment_analysis import run_experiment_analysis
from src.forecasting import build_night_demand_forecast
from src.metrics import compute_business_answers
from src.sql_engine import execute_readonly_query
from src.unit_economics import compute_unit_economics_summary

st.set_page_config(
    page_title="Zippto Night Owl — Analytics & Gen AI Dashboard",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _inject_css() -> None:
    css_path = Path(__file__).resolve().parent / "styles" / "custom.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


@st.cache_data(show_spinner="Loading Zippto Night Owl analytical datasets...")
def load_dashboard_data():
    """Load preprocessed Parquet/DuckDB outputs efficiently with caching.

    Reads dimension tables (customers, experiment_assignment) directly from DuckDB
    once processed files exist, avoiding redundant raw CSV reads during deployment.
    """
    processed_ready = (
        ORDERS_CLEAN_PARQUET.is_file()
        and STORE_NIGHTS_PARQUET.is_file()
        and DUCKDB_PATH.is_file()
        and DQ_REPORT_CSV.is_file()
        and DQ_SUMMARY_JSON.is_file()
    )
    if not processed_ready:
        run_pipeline(generate_reports=False)

    orders = pd.read_parquet(ORDERS_CLEAN_PARQUET)
    store_nights = pd.read_parquet(STORE_NIGHTS_PARQUET)
    dq_report = pd.read_csv(DQ_REPORT_CSV)
    dq_summary = json.loads(DQ_SUMMARY_JSON.read_text(encoding="utf-8"))

    # Load dimension tables straight from DuckDB (no raw CSV dependency once built)
    experiment_assignment = execute_readonly_query(
        "SELECT customer_id, experiment_group, assigned_at FROM experiment_assignment",
        db_path=DUCKDB_PATH,
    )
    customers = execute_readonly_query(
        "SELECT customer_id, city, signup_date FROM customers",
        db_path=DUCKDB_PATH,
    )
    customers["signup_date"] = pd.to_datetime(customers["signup_date"])
    experiment_assignment["assigned_at"] = pd.to_datetime(experiment_assignment["assigned_at"])

    # Lightweight validation results from cleaned parquet vs raw dims
    checks = [
        {"check": "Unique order_id in delivered_clean", "passed": bool(orders["order_id"].is_unique), "detail": f"{len(orders):,} unique rows"},
        {"check": "No test orders in delivered_clean", "passed": bool((~orders["is_test"]).all()), "detail": f"test rows={int(orders['is_test'].sum())}"},
        {"check": "Only canonical city names", "passed": orders["city"].nunique() == 4, "detail": f"{sorted(orders['city'].unique().tolist())}"},
        {"check": "No NaT timestamps (IST)", "passed": int(orders["created_at_ist"].isna().sum()) == 0, "detail": f"{orders['created_at_ist'].min()} to {orders['created_at_ist'].max()}"},
        {"check": "No pre-launch delivered night orders", "passed": int(((~orders["since_launch"]) & orders["is_night"]).sum()) == 0, "detail": "Verified 0"},
        {"check": "100% refunds matched to delivered order", "passed": int(dq_summary.get("unmatched_refunds", 0)) == 0, "detail": f"unmatched={dq_summary.get('unmatched_refunds', 0)}"},
        {"check": "Store-night cost grid complete", "passed": len(store_nights) == 896, "detail": f"{len(store_nights)} store-nights (16×56)"},
        {"check": "Delivered GMV strictly positive", "passed": bool((orders["gmv"] > 0).all()), "detail": f"min=₹{orders['gmv'].min():.2f}"},
    ]

    ans_csv = REPORTS_DIR / "answer_table.csv"
    answers_df = pd.read_csv(ans_csv) if ans_csv.is_file() else compute_business_answers()
    ue = compute_unit_economics_summary(orders[orders["since_launch"]], store_nights)
    exp = run_experiment_analysis(orders, experiment_assignment, customers, n_boot=500)
    cust = compute_customer_insights(orders)
    fc = build_night_demand_forecast(orders, horizon_days=28)

    ctx = {
        "dq_report": dq_report,
        "dq_summary": dq_summary,
        "validation_checks": checks,
        "answers_df": answers_df,
        "ue": ue,
        "exp": exp,
        "customer_metrics": cust,
        "forecast": fc,
        "store_nights": store_nights,
    }
    return orders, ctx


def main() -> None:
    _inject_css()
    try:
        orders, ctx = load_dashboard_data()
    except FileNotFoundError as exc:
        st.error("### Dataset Files Missing on Deployment")
        st.code(str(exc), language="text")
        st.info(
            "**How to resolve safely:**\n"
            "1. Confirm whether competition sharing rules allow committing the dataset to a **public** repository. "
            "If not, use a **private GitHub repository** on Streamlit Cloud.\n"
            "2. Either provide all required raw files in `data/raw/` (`orders.csv`, `customers.csv`, "
            "`stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, `cost_sheet.json`), "
            "**or** provide the pre-built `data/processed/` files (`orders_delivered_clean.parquet`, "
            "`store_nights.parquet`, `zippto.duckdb`, `data_quality_report.csv`, `data_quality_summary.json`).\n"
            "3. Verify `.gitignore` is not excluding the files required by your deployment."
        )
        st.stop()

    page_key = render_sidebar(ctx["dq_summary"])

    # Global filters apply dynamically on data-sliced pages
    filtered_df = render_global_filters(orders)

    PAGE_ROUTER = {
        "executive_overview": executive_overview.render,
        "data_quality": data_quality.render,
        "unit_economics": unit_economics.render,
        "experiment_analysis": experiment_analysis.render,
        "customer_insights": customer_insights.render,
        "demand_forecast": demand_forecast.render,
        "ask_data": ask_data.render,
        "sql_explorer": sql_explorer.render,
    }
    PAGE_ROUTER[page_key](filtered_df, ctx)


if __name__ == "__main__":
    main()
