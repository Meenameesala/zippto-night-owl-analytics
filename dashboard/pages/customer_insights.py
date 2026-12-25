"""Page 5 — Customer Insights & Daytime Halo Analysis."""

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
    cm = ctx["customer_metrics"]

    render_hero_header(
        title="Customer Insights & Daytime Halo Analysis",
        subtitle="Night repeat behavior, ordering frequency, city segments, and whether night users increase daytime orders",
        status_text=f"{cm['total_night_customers']:,} Night Customers",
        refresh_label=f"Repeat Rate: {cm['night_repeat_rate_pct']:.2f}%",
    )

    r1 = st.columns(4)
    with r1[0]:
        render_kpi_card("Night Customers", f"{cm['total_night_customers']:,}", "≥1 night order post-launch", tone="indigo", icon="🌙")
    with r1[1]:
        render_kpi_card("Repeat Customers (2+)", f"{cm['repeat_night_customers']:,}", f"Avg {cm['avg_night_orders_per_night_cust']:.2f} night orders/user", tone="positive", icon="🔁")
    with r1[2]:
        render_kpi_card("Night Repeat Rate", f"{cm['night_repeat_rate_pct']:.2f}%", "Q8 official metric", tone="positive", icon="⭐")
    with r1[3]:
        render_kpi_card(
            "Day Order Δ (Night Adopters)",
            f"{cm['night_cust_day_delta']:+.2f}",
            f"vs Day-Only Δ: {cm['day_only_day_delta']:+.2f}",
            tone="amber",
            delta_class="down" if cm["night_cust_day_delta"] < cm["day_only_day_delta"] else "up",
            icon="☀️",
        )

    render_insight_panel(
        "KEY CUSTOMER DISCOVERY — STRONG NIGHT HABIT, NO DAYTIME HALO",
        f"""
        • <strong>Remarkable night stickiness:</strong> <strong>{cm['night_repeat_rate_pct']:.2f}%</strong>
        ({cm['repeat_night_customers']:,} of {cm['total_night_customers']:,}) of night triers placed <strong>2+ night orders</strong>
        within just 8 weeks — averaging <strong>{cm['avg_night_orders_per_night_cust']:.2f}</strong> night orders per customer.<br/>
        • <strong>Daytime halo check (Pre vs Post Launch):</strong> Night customers placed
        <strong>{cm['night_cust_day_orders']:.2f} day orders</strong> post-launch (vs {cm['night_cust_pre_day_orders']:.2f} pre-launch,
        Δ = <strong>{cm['night_cust_day_delta']:+.2f}</strong>), compared to day-only customers who went from
        {cm['day_only_pre_day_orders']:.2f} → <strong>{cm['day_only_day_orders']:.2f}</strong>
        (Δ = <strong>{cm['day_only_day_delta']:+.2f}</strong>). Thus, <strong>night delivery does NOT demonstrably increase daytime ordering</strong> —
        it serves a core habit group rather than acquiring incremental daytime buyers.
        """,
    )

    render_section_title("Ordering Frequency & Segments", "📊")
    c1, c2 = st.columns([1.2, 1.0])
    with c1:
        fd = cm["freq_dist"].copy()
        fd["label"] = fd["orders_bucket"].apply(lambda x: f"{x}+" if x >= 8 else str(x))
        fig_f = go.Figure(
            go.Bar(
                x=fd["label"],
                y=fd["customers"],
                marker_color=PALETTE["indigo"],
                text=[f"{int(v):,}" for v in fd["customers"]],
                textposition="outside",
                textfont=dict(color="#F8FAFC"),
            )
        )
        fig_f.update_xaxes(title="Night Orders Placed Since Launch")
        fig_f.update_yaxes(title="Customers")
        apply_dark_theme(fig_f, "Night Order Frequency Distribution (Customers)", height=350)
        st.plotly_chart(fig_f, width="stretch")

    with c2:
        seg = cm["segments"].copy()
        fig_s = go.Figure(
            go.Pie(
                labels=seg["segment"],
                values=seg["customers"],
                hole=0.58,
                marker=dict(colors=[PALETTE["slate"], PALETTE["amber"], PALETTE["cyan"], PALETTE["purple"]], line=dict(color="#060B18", width=2)),
                textinfo="label+percent",
                textfont=dict(color="#F8FAFC", size=11),
            )
        )
        apply_dark_theme(fig_s, "Customer Segments (Post-Launch Base)", height=350)
        st.plotly_chart(fig_s, width="stretch")

    render_section_title("Daytime Halo & City-Wise Activity", "🏙️")
    c3, c4 = st.columns([1.15, 1.0])
    with c3:
        halo_df = pd.DataFrame(
            [
                {"Cohort": "Night Adopters (≥1 night)", "Period": "Pre-Launch (W01–W08)", "Avg Day Orders": cm["night_cust_pre_day_orders"]},
                {"Cohort": "Night Adopters (≥1 night)", "Period": "Post-Launch (W09–W16)", "Avg Day Orders": cm["night_cust_day_orders"]},
                {"Cohort": "Day-Only Customers", "Period": "Pre-Launch (W01–W08)", "Avg Day Orders": cm["day_only_pre_day_orders"]},
                {"Cohort": "Day-Only Customers", "Period": "Post-Launch (W09–W16)", "Avg Day Orders": cm["day_only_day_orders"]},
            ]
        )
        fig_h = px.bar(
            halo_df,
            x="Cohort",
            y="Avg Day Orders",
            color="Period",
            barmode="group",
            color_discrete_map={"Pre-Launch (W01–W08)": PALETTE["slate"], "Post-Launch (W09–W16)": PALETTE["cyan"]},
            text_auto=".2f",
        )
        apply_dark_theme(fig_h, "Daytime Orders: Pre- vs Post-Launch (Halo Test)", height=340)
        st.plotly_chart(fig_h, width="stretch")

    with c4:
        bc = cm["by_city"].sort_values("repeat_rate_pct", ascending=True)
        fig_c = go.Figure(
            go.Bar(
                y=bc["city"],
                x=bc["repeat_rate_pct"],
                orientation="h",
                marker_color=PALETTE["green"],
                text=[f"{v:.2f}%" for v in bc["repeat_rate_pct"]],
                textposition="outside",
                textfont=dict(color="#F8FAFC"),
            )
        )
        fig_c.update_xaxes(range=[0, 102], ticksuffix="%", title="Night Repeat Rate (%)")
        apply_dark_theme(fig_c, "Night Repeat Rate by City", height=340)
        st.plotly_chart(fig_c, width="stretch")

    render_section_title("Segment Economics Table", "📋")
    st.dataframe(
        seg.style.format(
            {
                "avg_night_orders": "{:.2f}",
                "avg_day_orders": "{:.2f}",
                "avg_day_delta": "{:+.2f}",
                "total_night_gmv": "₹{:,.0f}",
                "total_night_contrib": "₹{:,.0f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )


if __name__ == "__main__":
    st.switch_page("app.py")
