"""Page 3 — Unit Economics & P&L Breakdown."""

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
    ue_global = ctx["ue"]
    nt = ue_global["night_totals"]
    dt = ue_global["day_totals"]
    sn_audit = ue_global["store_night_audit"]

    render_hero_header(
        title="Unit Economics & Contribution Waterfall",
        subtitle="Full P&L using cost_sheet.json (22% gross margin, ₹7 pack, ₹2,300/store-night) & hourly rider costs",
        status_text=f"{sn_audit['total_store_nights']} Store-Nights Accounted",
        refresh_label=f"Zero-Order Nights: {sn_audit['zero_order_store_nights']}",
    )

    if filtered_df.empty:
        st.warning("No orders match the current filter selection.")
        return

    # KPI strip for filtered slice (default = post-launch)
    n_ord = len(filtered_df)
    net_rev_po = float(filtered_df["net_revenue"].sum()) / n_ord
    rider_po = float(filtered_df["rider_cost"].sum()) / n_ord
    pack_po = float(filtered_df["packaging_cost"].sum()) / n_ord
    store_po = float(filtered_df["store_night_cost"].sum()) / n_ord
    cm_po = float(filtered_df["contribution"].sum()) / n_ord

    r1 = st.columns(5)
    with r1[0]:
        render_kpi_card("Net Revenue / Order", f"₹{net_rev_po:,.2f}", f"Total: ₹{filtered_df['net_revenue'].sum():,.0f}", tone="default", icon="💵")
    with r1[1]:
        render_kpi_card("Rider Cost / Order", f"₹{rider_po:,.2f}", "₹58 night • ₹42 shoulder • ₹34 day", tone="amber", icon="🛵")
    with r1[2]:
        render_kpi_card("Packaging / Order", f"₹{pack_po:,.2f}", "Fixed from cost_sheet.json", icon="📦")
    with r1[3]:
        render_kpi_card("Night Store / Order", f"₹{store_po:,.2f}", f"₹2,300 × {sn_audit['total_store_nights']} nights", tone="indigo", icon="🏪")
    with r1[4]:
        render_kpi_card(
            "Contribution / Order",
            f"₹{cm_po:,.2f}",
            f"Total: ₹{filtered_df['contribution'].sum():,.0f}",
            tone="positive" if cm_po >= 0 else "negative",
            delta_class="up" if cm_po >= 0 else "down",
            icon="⚖️",
        )

    render_insight_panel(
        "OFFICIAL NIGHT vs DAY UNIT ECONOMICS (ALL POST-LAUNCH STORE-NIGHTS INCLUDED)",
        f"""
        • <strong>Night (00:00–03:59 IST):</strong> Net Rev <strong>₹{nt['net_rev_per_order']:,.2f}</strong> − Rider <strong>₹{nt['rider_cost_per_order']:,.2f}</strong>
        − Packaging <strong>₹{nt['packaging_cost_per_order']:,.2f}</strong> − Store Overhead <strong>₹{nt['store_night_cost_per_order']:,.2f}</strong>
        = <strong>₹{nt['cm_per_order']:,.2f}/order</strong> (Total: <strong>₹{nt['contribution']:,.0f}</strong>).<br/>
        • <strong>Store-Night Reconciliation:</strong> {sn_audit['observed_store_nights']} observed + {sn_audit['zero_order_store_nights']} zero-order =
        <strong>{sn_audit['total_store_nights']}</strong> total store-nights (₹{sn_audit['total_store_night_cost']:,.0f}; reconciliation diff = ₹{sn_audit['reconciliation_diff']:.2f}).<br/>
        • <strong>Ex-Store Variable Margin (Night):</strong> <strong>₹{nt['cm_ex_store_per_order']:,.2f}/order</strong> —
        requires <strong>{nt['breakeven_orders_per_store_night']:.1f} orders/store-night</strong> to cover ₹2,300 fixed store cost
        (current avg: <strong>{nt['orders'] / sn_audit['total_store_nights']:.1f} orders/store-night</strong>).
        """,
        variant="red" if nt["cm_per_order"] < 0 else "green",
    )

    # Row 1: Waterfall & Night vs Day comparison
    render_section_title("Per-Order Revenue Waterfall & Night vs Day", "💧")
    c1, c2 = st.columns([1.4, 1.0])
    with c1:
        # Night per-order waterfall (official post-launch night totals)
        wf_x = [
            "Gross GMV × 22%",
            "Discounts × 22%",
            "Refunds × 22%",
            "Delivery Fee",
            "Net Revenue",
            "Rider Cost",
            "Packaging",
            "Store Night",
            "Contribution",
        ]
        n = nt["orders"]
        gross_m = 0.22 * nt["gmv"] / n
        disc_m = -0.22 * nt["discount"] / n
        ref_m = -0.22 * nt["refund_gmv"] / n
        deliv_f = nt["delivery_fee"] / n
        wf_y = [
            gross_m,
            disc_m,
            ref_m,
            deliv_f,
            0,
            -nt["rider_cost_per_order"],
            -nt["packaging_cost_per_order"],
            -nt["store_night_cost_per_order"],
            0,
        ]
        wf_measure = ["relative", "relative", "relative", "relative", "total", "relative", "relative", "relative", "total"]
        fig_wf = go.Figure(
            go.Waterfall(
                x=wf_x,
                y=wf_y,
                measure=wf_measure,
                textposition="outside",
                text=[
                    f"+₹{gross_m:.1f}",
                    f"₹{disc_m:.1f}",
                    f"₹{ref_m:.1f}",
                    f"+₹{deliv_f:.1f}",
                    f"₹{nt['net_rev_per_order']:.1f}",
                    f"-₹{nt['rider_cost_per_order']:.1f}",
                    f"-₹{nt['packaging_cost_per_order']:.1f}",
                    f"-₹{nt['store_night_cost_per_order']:.1f}",
                    f"₹{nt['cm_per_order']:.2f}",
                ],
                textfont=dict(color="#E2E8F0", size=11),
                increasing=dict(marker=dict(color=PALETTE["green"])),
                decreasing=dict(marker=dict(color=PALETTE["red"])),
                totals=dict(marker=dict(color=PALETTE["cyan"])),
                connector=dict(line=dict(color="rgba(148,163,184,0.35)", width=1.2)),
            )
        )
        apply_dark_theme(fig_wf, "Night Order P&L Waterfall (₹ per Order, Post-Launch)", height=390)
        fig_wf.update_yaxes(tickprefix="₹")
        st.plotly_chart(fig_wf, width="stretch")

    with c2:
        nd_df = ue_global["by_day_part"]
        fig_nd = go.Figure()
        fig_nd.add_bar(name="Net Rev/Order", x=nd_df["day_part"], y=nd_df["net_rev_per_order"], marker_color=PALETTE["cyan"])
        fig_nd.add_bar(name="Rider Cost", x=nd_df["day_part"], y=nd_df["rider_cost_per_order"], marker_color=PALETTE["amber"])
        fig_nd.add_bar(name="Store + Pack", x=nd_df["day_part"], y=nd_df["store_night_cost_per_order"] + nd_df["packaging_cost_per_order"], marker_color=PALETTE["purple"])
        fig_nd.add_bar(name="CM / Order", x=nd_df["day_part"], y=nd_df["cm_per_order"], marker_color=[PALETTE["red"] if v < 0 else PALETTE["green"] for v in nd_df["cm_per_order"]])
        fig_nd.update_layout(barmode="group")
        fig_nd.add_hline(y=0, line_color="#94A3B8", line_width=1, line_dash="dash")
        apply_dark_theme(fig_nd, "Night vs Day Per-Order Economics (₹)", height=390)
        fig_nd.update_yaxes(tickprefix="₹")
        st.plotly_chart(fig_nd, width="stretch")

    # Row 2: City profitability & Hourly Heatmap
    render_section_title("City & Hourly Profitability", "🗺️")
    c3, c4 = st.columns([1.0, 1.35])
    with c3:
        cn = ue_global["by_city_night"].sort_values("cm_per_order")
        fig_cn = go.Figure(
            go.Bar(
                y=cn["city"],
                x=cn["cm_per_order"],
                orientation="h",
                marker_color=[PALETTE["green"] if v >= 0 else PALETTE["red"] for v in cn["cm_per_order"]],
                text=[f"₹{v:,.2f}/ord" for v in cn["cm_per_order"]],
                textposition="outside",
                textfont=dict(color="#F8FAFC"),
            )
        )
        fig_cn.add_vline(x=0, line_color="#94A3B8", line_dash="dash")
        apply_dark_theme(fig_cn, "Night Contribution Margin per Order by City", height=360)
        fig_cn.update_xaxes(tickprefix="₹", range=[min(cn["cm_per_order"].min() * 1.28, -10), max(cn["cm_per_order"].max() * 1.2, 10)])
        st.plotly_chart(fig_cn, width="stretch")

    with c4:
        # City × Hour CM/order heatmap on filtered post-launch data
        hm_src = filtered_df.groupby(["city", "hour_ist"], as_index=False)["contribution"].mean()
        piv = hm_src.pivot(index="city", columns="hour_ist", values="contribution").fillna(0)
        fig_hm = go.Figure(
            go.Heatmap(
                z=piv.values,
                x=[f"{h:02d}" for h in piv.columns],
                y=piv.index.tolist(),
                colorscale=[[0.0, "#BE123C"], [0.42, "#FB7185"], [0.5, "#1E293B"], [0.65, "#10B981"], [1.0, "#059669"]],
                zmid=0,
                colorbar=dict(title="CM/ord (₹)", tickprefix="₹"),
                hovertemplate="City: %{y}<br>Hour: %{x}:00 IST<br>CM/order: ₹%{z:,.2f}<extra></extra>",
            )
        )
        apply_dark_theme(fig_hm, "Hour-wise Contribution Margin Heatmap (City × Hour IST)", height=360)
        st.plotly_chart(fig_hm, width="stretch")

    # Row 3: Weekly contribution trend
    render_section_title("Weekly Contribution Trend & Store Breakdown", "📈")
    wk = ue_global["by_week"]
    fig_w = px.line(
        wk,
        x="week_label",
        y="contribution",
        color="day_part",
        markers=True,
        color_discrete_map={"Day": PALETTE["green"], "Night": PALETTE["red"]},
        labels={"week_label": "Week", "contribution": "Total Contribution (₹)", "day_part": "Segment"},
    )
    fig_w.add_hline(y=0, line_color="#94A3B8", line_dash="dash")
    fig_w.update_traces(line=dict(width=3), marker=dict(size=8))
    apply_dark_theme(fig_w, "Weekly Total Contribution — Night vs Day (₹)", height=340)
    fig_w.update_yaxes(tickprefix="₹")
    st.plotly_chart(fig_w, width="stretch")

    with st.expander("🏪 Store-Level Night Profitability (16 Night-Enabled Stores)", expanded=False):
        st.dataframe(
            ue_global["by_store_night"][
                ["store_id", "city", "orders", "aov", "net_rev_per_order", "store_night_cost_per_order", "cm_ex_store_per_order", "cm_per_order", "contribution", "on_time_pct"]
            ].style.format(
                {
                    "aov": "₹{:,.2f}",
                    "net_rev_per_order": "₹{:,.2f}",
                    "store_night_cost_per_order": "₹{:,.2f}",
                    "cm_ex_store_per_order": "₹{:,.2f}",
                    "cm_per_order": "₹{:,.2f}",
                    "contribution": "₹{:,.0f}",
                    "on_time_pct": "{:.1f}%",
                }
            ),
            width="stretch",
            hide_index=True,
        )


if __name__ == "__main__":
    st.switch_page("app.py")
