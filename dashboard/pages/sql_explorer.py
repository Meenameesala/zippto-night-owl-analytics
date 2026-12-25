"""Page 8 — Interactive Read-Only DuckDB SQL Explorer."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.components.kpi_cards import render_hero_header, render_section_title
from src.sql_engine import execute_readonly_query, is_safe_readonly_sql, load_all_named_queries


def render(filtered_df: pd.DataFrame, ctx: dict) -> None:
    render_hero_header(
        title="SQL Explorer — Live DuckDB Workbench",
        subtitle="Inspect and execute all 12 official business-question queries or run safe read-only SELECT queries",
        status_text="Read-Only Guard Active",
        refresh_label="DuckDB In-Process",
    )

    named = load_all_named_queries()
    keys = list(named.keys())

    c1, c2 = st.columns([2.2, 1.0])
    with c1:
        selected_key = st.selectbox("Select Predefined Analytical Query", options=keys, index=0)
    with c2:
        st.markdown("")
        if st.button("Load Selected Query", width="stretch"):
            st.session_state["sql_editor_text"] = named[selected_key]

    if "sql_editor_text" not in st.session_state:
        st.session_state["sql_editor_text"] = named[selected_key]

    query_text = st.text_area(
        "Read-Only SQL Query (SELECT / WITH only — destructive commands are blocked)",
        value=st.session_state["sql_editor_text"],
        height=210,
        key="sql_editor_box",
    )
    st.session_state["sql_editor_text"] = query_text

    run_col, info_col = st.columns([1.0, 3.0])
    with run_col:
        run_clicked = st.button("▶ Run SQL Query", type="primary", width="stretch")
    with info_col:
        st.caption(
            "Available tables: `orders_delivered`, `refunds_clean`, `cancelled_clean`, `store_nights`, "
            "`customers`, `stores`, `riders`, `experiment_assignment`, `cost_rider_by_hour`, "
            "`data_quality_report`, `raw_orders_audit`, `pipeline_metadata`"
        )

    if run_clicked:
        ok, reason = is_safe_readonly_sql(query_text)
        if not ok:
            st.error(f"Blocked query: {reason}")
        else:
            try:
                res_df = execute_readonly_query(query_text)
                st.session_state["sql_last_result"] = res_df
                st.success(f"Query executed successfully — {len(res_df):,} row(s) returned.")
            except Exception as exc:
                st.error(f"SQL execution error: {exc}")

    if "sql_last_result" in st.session_state:
        res_df = st.session_state["sql_last_result"]
        render_section_title(f"Query Results ({len(res_df):,} rows)", "📋")
        st.dataframe(res_df, width="stretch", hide_index=True)
        csv_bytes = res_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="⬇️ Download Results as CSV",
            data=csv_bytes,
            file_name=f"{selected_key}.csv",
            mime="text/csv",
        )


if __name__ == "__main__":
    st.switch_page("app.py")
