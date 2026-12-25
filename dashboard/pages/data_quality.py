"""Page 2 — Data Quality & Pipeline Audit."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import PALETTE, apply_dark_theme
from dashboard.components.kpi_cards import (
    render_hero_header,
    render_insight_panel,
    render_kpi_card,
    render_section_title,
)


def render(filtered_df: pd.DataFrame, ctx: dict) -> None:
    dq = ctx["dq_summary"]
    dq_report = ctx["dq_report"]
    checks = ctx["validation_checks"]

    render_hero_header(
        title="Data Quality & Cleaning Audit",
        subtitle="End-to-end remediation of every planted anomaly before business metrics are computed (full raw pipeline audit)",
        status_text=f"{sum(c['passed'] for c in checks)}/{len(checks)} Checks Passed",
        refresh_label=f"{dq['raw_order_rows']:,} Raw Rows Audited",
    )

    bd = dq["duplicate_breakdown"]
    st.markdown("<div style='height:0.25rem'></div>", unsafe_allow_html=True)
    r1 = st.columns(4, gap="medium")
    with r1[0]:
        render_kpi_card("Raw Order Rows", f"{dq['raw_order_rows']:,}", "orders.csv untouched", icon="🗂️")
    with r1[1]:
        render_kpi_card(
            "Clean Delivered",
            f"{dq['clean_delivered_orders']:,}",
            f"{dq['clean_delivered_orders'] / dq['raw_order_rows'] * 100:.1f}% retained as delivered",
            tone="positive",
            icon="✅",
        )
    with r1[2]:
        render_kpi_card(
            "Duplicates Removed",
            f"{bd['total']:,}",
            f"{bd['exact_raw']:,} exact + {bd['hidden_by_source_or_city']:,} hidden",
            tone="amber",
            icon="🧬",
        )
    with r1[3]:
        render_kpi_card(
            "UTC Rows Converted",
            f"{dq['raw_utc_rows']:,}",
            f"{dq['utc_reclassified_night_day']:,} shifted Night/Day",
            tone="indigo",
            icon="🕒",
        )

    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
    r2 = st.columns(4, gap="medium")
    with r2[0]:
        render_kpi_card(
            "Test Orders Excluded",
            f"{dq['unique_test_orders_removed']:,}",
            f"{dq['raw_test_rows']:,} raw C_TEST_QA rows",
            tone="negative",
            icon="🧪",
        )
    with r2[1]:
        render_kpi_card(
            "Refund Rows Linked",
            f"{dq['clean_unique_refunds']:,}",
            f"{dq['unmatched_refunds']} unmatched (100% linked)",
            tone="indigo",
            icon="↩️",
        )
    with r2[2]:
        render_kpi_card(
            "City Corrections",
            f"{dq['city_rows_modified']:,}",
            f"{dq['city_raw_variants']} → {dq['city_clean_variants']} canonical cities",
            icon="📍",
        )
    with r2[3]:
        render_kpi_card(
            "Null Deliv. Min (Clean)",
            f"{dq['delivered_missing_delivered_minutes']}",
            f"Raw nulls: {dq['raw_missing_delivered_minutes']:,} (cancel/refund)",
            tone="positive",
            icon="🔎",
        )

    render_insight_panel(
        "TWO CRITICAL DATA TRAPS CAUGHT & FIXED",
        f"""
        1. <strong>Hidden Duplicates ({bd['hidden_by_source_or_city']:,} missed by naive dedup):</strong>
        A naive <code>df.drop_duplicates()</code> removes only <strong>{bd['exact_raw']:,}</strong> rows. After converting
        UTC→IST and normalizing city spellings, <strong>{bd['total']:,}</strong> duplicate <code>order_id</code> rows are
        revealed (identical business records ingested twice across <code>app</code> IST and <code>legacy_pos</code> UTC
        or with different city spellings like <em>Mumbai</em> vs <em>mumbai</em>).<br/><br/>
        2. <strong>+6.0h Refund Timestamp Shift:</strong> Every negative refund row carries a timestamp exactly
        <strong>6 hours later</strong> than its original order. Without linking by base <code>order_id</code>,
        <strong>{dq['refund_shifted_day_to_night']:,}</strong> evening refunds masquerade as late-night rows,
        <strong>{dq['refund_shifted_night_to_day']:,}</strong> night refunds shift into daytime, and
        <strong>{dq['refund_shifted_pre_to_post_launch']:,}</strong> pre-launch orders appear post-launch!
        """,
    )

    render_section_title("Before vs After Cleaning Funnel", "📉")
    c1, c2 = st.columns([1.25, 1.0], gap="medium")
    with c1:
        funnel_labels = [
            "Raw orders.csv",
            "After Dedup (order_id)",
            "After Test Exclusion",
            "Non-Cancelled Rows",
            "Clean Delivered (1:1)",
        ]
        funnel_vals = [
            dq["raw_order_rows"],
            dq["rows_after_dedup"],
            dq["non_test_unique_rows"],
            dq["clean_delivered_orders"] + dq["clean_unique_refunds"],
            dq["clean_delivered_orders"],
        ]
        fig_f = go.Figure(
            go.Bar(
                x=funnel_labels,
                y=funnel_vals,
                marker_color=[PALETTE["slate"], PALETTE["blue"], PALETTE["indigo"], PALETTE["amber"], PALETTE["green"]],
                text=[f"{v:,}" for v in funnel_vals],
                textposition="outside",
                textfont=dict(color="#F8FAFC"),
            )
        )
        apply_dark_theme(fig_f, "Row Reconciliation Funnel (Raw → Clean Delivered)", height=360)
        fig_f.update_yaxes(range=[0, dq["raw_order_rows"] * 1.18])
        st.plotly_chart(fig_f, width="stretch")

    with c2:
        raw_cities = pd.DataFrame(
            [{"city_raw": str(k), "count": int(v)} for k, v in dq["raw_city_counts"].items()]
        ).sort_values("count", ascending=True)
        fig_c = px.bar(
            raw_cities,
            y="city_raw",
            x="count",
            orientation="h",
            color_discrete_sequence=[PALETTE["cyan"]],
            labels={"city_raw": "Raw Spelling", "count": "Raw Rows"},
        )
        apply_dark_theme(fig_c, f"Raw City Variants ({dq['city_raw_variants']} → 4 Canonical)", height=360)
        st.plotly_chart(fig_c, width="stretch")

    render_section_title("Data Quality Issue Ledger", "📋")
    st.dataframe(dq_report, width="stretch", hide_index=True)

    render_section_title("Automated Validation Checklist", "✅")
    val_df = pd.DataFrame(
        [
            {"Status": "PASS ✅" if c["passed"] else "FAIL ❌", "Check": c["check"], "Details": c["detail"]}
            for c in checks
        ]
    )
    st.dataframe(val_df, width="stretch", hide_index=True)

    with st.expander("🔍 Duplicate Breakdown by Status & Source"):
        st.json(dq["duplicate_breakdown"])


if __name__ == "__main__":
    st.switch_page("app.py")
