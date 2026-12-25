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
from src.data_loader import load_raw_dataset
from src.experiment_analysis import run_experiment_analysis
from src.forecasting import build_night_demand_forecast
from src.metrics import compute_business_answers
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
    """Load preprocessed Parquet/DuckDB outputs efficiently with caching."""
    if not (ORDERS_CLEAN_PARQUET.exists() and DUCKDB_PATH.exists() and STORE_NIGHTS_PARQUET.exists()):
        run_pipeline(generate_reports=False)

    orders = pd.read_parquet(ORDERS_CLEAN_PARQUET)
    store_nights = pd.read_parquet(STORE_NIGHTS_PARQUET)
    dq_report = pd.read_csv(DQ_REPORT_CSV)
    dq_summary = json.loads(DQ_SUMMARY_JSON.read_text(encoding="utf-8"))

    raw = load_raw_dataset()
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
    answers_df = pd.read_csv(ans_csv) if ans_csv.exists() else compute_business_answers()
    ue = compute_unit_economics_summary(orders[orders["since_launch"]], store_nights)
    exp = run_experiment_analysis(orders, raw.experiment_assignment, raw.customers, n_boot=500)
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
    orders, ctx = load_dashboard_data()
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
