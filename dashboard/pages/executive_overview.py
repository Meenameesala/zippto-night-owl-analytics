"""Page 1 — Executive Overview (CFO Command Center)."""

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
    render_hero_header(
        title="Executive Overview — CFO Command Center",
        subtitle="Are Zippto Night Owl late-night orders (00:00–04:00 IST) making or losing money?",
        refresh_label=f"{len(filtered_df):,} Filtered Orders",
    )

    if filtered_df.empty:
        st.warning("No orders match the current filters. Please broaden your filter selection.")
        return

    night_df = filtered_df[filtered_df["is_night"]]
    day_df = filtered_df[~filtered_df["is_night"]]

    total_orders = len(filtered_df)
    total_gmv = float(filtered_df["gmv"].sum())
    net_gmv = float(filtered_df["net_gmv"].sum())
    refund_gmv = float(filtered_df["refund_gmv"].sum())
    aov = total_gmv / total_orders if total_orders else 0.0
    night_share = len(night_df) / total_orders * 100.0 if total_orders else 0.0

    night_cm = float(night_df["contribution"].mean()) if len(night_df) else 0.0
    night_cm_tot = float(night_df["contribution"].sum()) if len(night_df) else 0.0
    day_cm = float(day_df["contribution"].mean()) if len(day_df) else 0.0
    day_cm_tot = float(day_df["contribution"].sum()) if len(day_df) else 0.0

    if len(night_df):
        nc = night_df.groupby("customer_id")["order_id"].count()
        repeat_rate = float((nc >= 2).mean() * 100.0)
        repeat_cnt = int((nc >= 2).sum())
        night_custs = int(len(nc))
    else:
        repeat_rate, repeat_cnt, night_custs = 0.0, 0, 0

    # Top KPI Row 1
    r1 = st.columns(4)
    with r1[0]:
        render_kpi_card("Delivered Orders", f"{total_orders:,}", f"{len(night_df):,} night • {len(day_df):,} day", icon="📦")
    with r1[1]:
        render_kpi_card("Total Gross GMV", f"₹{total_gmv / 1e7:.2f} Cr", f"₹{total_gmv:,.0f}", icon="💳")
    with r1[2]:
        render_kpi_card("Net GMV (ex-Refunds)", f"₹{net_gmv / 1e7:.2f} Cr", f"Refunds: -₹{refund_gmv:,.0f} ({refund_gmv / max(total_gmv, 1) * 100:.2f}%)", tone="indigo", icon="🧾")
    with r1[3]:
        render_kpi_card("Average Order Value", f"₹{aov:,.2f}", f"Night: ₹{night_df['gmv'].mean() if len(night_df) else 0:,.0f} vs Day: ₹{day_df['gmv'].mean() if len(day_df) else 0:,.0f}", icon="🛒")

    # Top KPI Row 2
    r2 = st.columns(4)
    with r2[0]:
        render_kpi_card("Night Order Share", f"{night_share:.2f}%", f"00:00–03:59 IST window", tone="indigo", icon="🌙")
    with r2[1]:
        render_kpi_card(
            "Night CM / Order",
            f"₹{night_cm:,.2f}",
            f"Total Night: ₹{night_cm_tot:,.0f}",
            tone="negative" if night_cm < 0 else "positive",
            delta_class="down" if night_cm < 0 else "up",
            icon="📉" if night_cm < 0 else "📈",
        )
    with r2[2]:
        render_kpi_card(
            "Day CM / Order",
            f"₹{day_cm:,.2f}",
            f"Total Day: ₹{day_cm_tot:,.0f}",
            tone="positive" if day_cm >= 0 else "negative",
            delta_class="up" if day_cm >= 0 else "down",
            icon="☀️",
        )
    with r2[3]:
        render_kpi_card(
            "Night Repeat Rate",
            f"{repeat_rate:.2f}%",
            f"{repeat_cnt:,} of {night_custs:,} night customers",
            tone="positive" if repeat_rate >= 40 else "amber",
            icon="🔁",
        )

    # Dynamic Verdict Panel
    ue = ctx["ue"]
    nt = ue["night_totals"]
    worst_city_row = ue["by_city_night"].sort_values("cm_per_order").iloc[0]
    best_city_row = ue["by_city_night"].sort_values("cm_per_order").iloc[-1]
    exp_opu = ctx["exp"]["tests"]["night_orders_per_user"]
    e12 = ctx["exp"]["tests"]["early_wk1_2"]
    l78 = ctx["exp"]["tests"]["late_wk7_8"]

    render_insight_panel(
        "WHAT IS HAPPENING AT ZIPTTO? — EXECUTIVE VERDICT",
        f"""
        <strong>Bottom Line: Late-night orders are currently LOSING money.</strong>
        Across the 8 post-launch weeks (28 Sep – 22 Nov 2026), Zippto Night Owl delivered
        <strong>{nt['orders']:,}</strong> night orders (<strong>{nt['orders'] / (nt['orders'] + ue['day_totals']['orders']) * 100:.2f}%</strong> share),
        generating <strong>₹{nt['contribution']:,.0f}</strong> in total contribution
        (<strong>₹{nt['cm_per_order']:,.2f}/order</strong>) compared to
        <strong>₹{ue['day_totals']['cm_per_order']:,.2f}/order</strong> during the day.<br/><br/>
        • <strong>Why night bleeds cash:</strong> Smaller baskets (AOV ₹{nt['aov']:,.2f} vs ₹{ue['day_totals']['aov']:,.2f} day),
        higher rider cost (₹58 vs ₹34), higher refund rate, and ₹2,300/store-night fixed overhead spread over sub-scale orders.<br/>
        • <strong>City gap:</strong> <strong>{worst_city_row['city']}</strong> loses the most at
        <strong>₹{worst_city_row['cm_per_order']:,.2f}/order</strong>, while <strong>{best_city_row['city']}</strong>
        is closest to breakeven at <strong>₹{best_city_row['cm_per_order']:,.2f}/order</strong>.<br/>
        • <strong>Experiment reality check:</strong> Free delivery lifted night orders/assigned user by
        <strong>{exp_opu['pct_lift']:+.2f}%</strong> overall, but Weeks 1–2 lift was <strong>{e12['pct_lift']:+.1f}%</strong>
        vs <strong>{l78['pct_lift']:+.1f}%</strong> in Weeks 7–8 — while waiving ₹25 fee deepens losses per user.
        """,
        variant="red" if night_cm < 0 else "green",
    )

    # Chart Row 1: Night vs Day Orders & Weekly Order Trend
    render_section_title("Demand & Trajectory", "📊")
    c1, c2 = st.columns([1.0, 1.85])
    with c1:
        dp_counts = filtered_df.groupby("day_part", as_index=False).agg(orders=("order_id", "count"), gmv=("net_gmv", "sum"))
        fig_dp = go.Figure(
            data=[
                go.Pie(
                    labels=dp_counts["day_part"],
                    values=dp_counts["orders"],
                    hole=0.62,
                    marker=dict(colors=[PALETTE["day"], PALETTE["night"]], line=dict(color="#060B18", width=2)),
                    textinfo="label+percent",
                    textfont=dict(size=13, color="#F8FAFC"),
                    hovertemplate="<b>%{label}</b><br>Orders: %{value:,}<br>Share: %{percent}<extra></extra>",
                )
            ]
        )
        fig_dp.add_annotation(
            text=f"<b>{total_orders:,}</b><br><span style='font-size:11px;color:#94A3B8'>Orders</span>",
            x=0.5, y=0.5, showarrow=False, font=dict(size=16, color="#F8FAFC"),
        )
        apply_dark_theme(fig_dp, "1. Night vs Day Order Share", height=340)
        st.plotly_chart(fig_dp, width="stretch")

    with c2:
        wk_df = filtered_df.groupby(["week_num", "week_label", "day_part"], as_index=False)["order_id"].count().sort_values("week_num")
        fig_wk = px.line(
            wk_df,
            x="week_label",
            y="order_id",
            color="day_part",
            markers=True,
            color_discrete_map={"Day": PALETTE["day"], "Night": PALETTE["night"]},
            labels={"week_label": "Week", "order_id": "Delivered Orders", "day_part": "Segment"},
        )
        fig_wk.update_traces(line=dict(width=2.8), marker=dict(size=7))
        apply_dark_theme(fig_wk, "2. Weekly Order Trend (IST)", height=340)
        st.plotly_chart(fig_wk, width="stretch")

    # Chart Row 2: City GMV & Night vs Day Contribution
    render_section_title("Regional Scale & Profitability", "🏙️")
    c3, c4 = st.columns([1.25, 1.0])
    with c3:
        city_gmv = (
            filtered_df.groupby(["city", "day_part"], as_index=False)["net_gmv"]
            .sum()
            .sort_values("net_gmv", ascending=False)
        )
        city_order = filtered_df.groupby("city")["net_gmv"].sum().sort_values(ascending=False).index.tolist()
        fig_city = px.bar(
            city_gmv,
            x="city",
            y="net_gmv",
            color="day_part",
            barmode="stack",
            category_orders={"city": city_order},
            color_discrete_map={"Day": PALETTE["day"], "Night": PALETTE["night"]},
            labels={"net_gmv": "Net GMV (₹)", "city": "City", "day_part": "Segment"},
        )
        apply_dark_theme(fig_city, "3. City-wise Net GMV (Night vs Day)", height=340)
        fig_city.update_yaxes(tickprefix="₹")
        st.plotly_chart(fig_city, width="stretch")

    with c4:
        cm_dp = (
            filtered_df.groupby("day_part", as_index=False)
            .agg(cm_per_order=("contribution", "mean"), total_cm=("contribution", "sum"))
        )
        colors = [PALETTE["green"] if v >= 0 else PALETTE["red"] for v in cm_dp["cm_per_order"]]
        fig_cm = go.Figure(
            go.Bar(
                x=cm_dp["day_part"],
                y=cm_dp["cm_per_order"],
                marker_color=colors,
                text=[f"₹{v:,.2f}" for v in cm_dp["cm_per_order"]],
                textposition="outside",
                textfont=dict(color="#F8FAFC", size=13),
                hovertemplate="<b>%{x}</b><br>CM/order: ₹%{y:,.2f}<extra></extra>",
            )
        )
        fig_cm.add_hline(y=0, line_color="#94A3B8", line_width=1, line_dash="dash")
        apply_dark_theme(fig_cm, "4. Contribution Margin per Order (₹)", height=340)
        fig_cm.update_yaxes(tickprefix="₹")
        st.plotly_chart(fig_cm, width="stretch")

    # Chart Row 3: Revenue vs Expenses & Hourly Distribution
    render_section_title("Cost Structure & Hourly Demand", "⏱️")
    c5, c6 = st.columns([1.05, 1.45])
    with c5:
        re_df = filtered_df.groupby("day_part", as_index=False).agg(
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            store_night_cost=("store_night_cost", "sum"),
        )
        re_df["total_expenses"] = re_df["rider_cost"] + re_df["packaging_cost"] + re_df["store_night_cost"]
        fig_re = go.Figure()
        fig_re.add_bar(name="Net Revenue", x=re_df["day_part"], y=re_df["net_revenue"], marker_color=PALETTE["cyan"])
        fig_re.add_bar(name="Total Costs", x=re_df["day_part"], y=re_df["total_expenses"], marker_color=PALETTE["red"])
        fig_re.update_layout(barmode="group")
        apply_dark_theme(fig_re, "5. Net Revenue vs Total Expenses (₹)", height=340)
        fig_re.update_yaxes(tickprefix="₹")
        st.plotly_chart(fig_re, width="stretch")

    with c6:
        hr_df = filtered_df.groupby(["hour_ist", "day_part"], as_index=False)["order_id"].count().sort_values("hour_ist")
        fig_hr = px.bar(
            hr_df,
            x="hour_ist",
            y="order_id",
            color="day_part",
            color_discrete_map={"Day": PALETTE["blue"], "Night": PALETTE["purple"]},
            labels={"hour_ist": "Hour of Day (IST)", "order_id": "Delivered Orders", "day_part": "Segment"},
        )
        fig_hr.update_xaxes(dtick=1)
        apply_dark_theme(fig_hr, "6. Hourly Order Distribution (00:00–23:59 IST)", height=340)
        st.plotly_chart(fig_hr, width="stretch")

    # Official 12-question quick reference table
    with st.expander("📋 Official 12 Business Questions — Verified Answer Summary", expanded=False):
        ans_df = ctx["answers_df"]
        st.dataframe(
            ans_df[["question_number", "business_question", "answer", "business_interpretation"]],
            width="stretch",
            hide_index=True,
        )


if __name__ == "__main__":
    st.switch_page("app.py")
