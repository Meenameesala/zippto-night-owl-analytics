"""Custom branded sidebar navigation for Zippto Night Owl (single source of truth)."""

from __future__ import annotations

import streamlit as st

PAGES = [
    ("🏠 Executive Overview", "executive_overview"),
    ("🧹 Data Quality", "data_quality"),
    ("💰 Unit Economics", "unit_economics"),
    ("🧪 Experiment Analysis", "experiment_analysis"),
    ("👥 Customer Insights", "customer_insights"),
    ("📈 Demand Forecast", "demand_forecast"),
    ("🤖 Ask Data", "ask_data"),
    ("🗄️ SQL Explorer", "sql_explorer"),
]


def render_sidebar(dq_summary: dict) -> str:
    """Render sidebar branding, 8-page navigation, and dataset status metadata."""
    labels = [p[0] for p in PAGES]
    page_keys = {p[0]: p[1] for p in PAGES}

    # Initialize radio state exactly once (never conflict index + key)
    if "nav_radio" not in st.session_state or st.session_state["nav_radio"] not in labels:
        st.session_state["nav_radio"] = labels[0]

    with st.sidebar:
        st.markdown(
            """
            <div class="brand-box">
                <div class="brand-title">🦉 ZIPTTO NIGHT OWL</div>
                <div class="brand-sub">Executive BI &amp; Gen AI Suite</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        choice = st.radio(
            "Navigation",
            options=labels,
            label_visibility="collapsed",
            key="nav_radio",
        )

        st.markdown(
            f"""
            <div class="sidebar-meta">
                <strong>📊 Dataset Snapshot</strong><br/>
                Raw rows: <strong>{dq_summary.get('raw_order_rows', 0):,}</strong><br/>
                Clean delivered: <strong>{dq_summary.get('clean_delivered_orders', 0):,}</strong><br/>
                Duplicates removed: <strong>{dq_summary.get('duplicate_order_id_removed', 0):,}</strong><br/>
                UTC rows fixed: <strong>{dq_summary.get('raw_utc_rows', 0):,}</strong><br/>
                <hr/>
                <strong>🕒 Definitions (IST)</strong><br/>
                Night: 00:00 – 03:59 IST<br/>
                Launch: 28 Sep 2026<br/>
                Stores: 16 night-enabled<br/>
                Engine: <strong>DuckDB + Streamlit</strong>
            </div>
            """,
            unsafe_allow_html=True,
        )

    return page_keys[choice]
