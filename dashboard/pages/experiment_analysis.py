"""Page 4 — Randomized Experiment Analysis (Night Free Delivery)."""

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
    exp = ctx["exp"]
    summ = exp["summary_table"].set_index("experiment_group")
    tests = exp["tests"]
    bal = exp["balance"]
    wk_raw = exp["weekly_raw"]
    wk_lift = exp["weekly_lift"]

    fd = summ.loc["free_delivery"]
    ct = summ.loc["control"]

    render_hero_header(
        title="Free-Delivery Experiment Analysis (A/B Test)",
        subtitle="Intent-to-Treat (ITT) analysis across all 42,000 assigned users — testing demand lift vs novelty & margin",
        status_text=f"SRM p = {bal['srm_p']:.3f} (Balanced)",
        refresh_label=f"42,000 Assigned Users",
    )

    # KPI Row
    opu = tests["night_orders_per_user"]
    conv = tests["night_conversion"]
    naov = tests["night_aov"]
    cm_u = tests["night_cm_per_user"]

    r1 = st.columns(4)
    with r1[0]:
        render_kpi_card(
            "Night Orders / User",
            f"{fd['night_orders_per_user']:.4f} vs {ct['night_orders_per_user']:.4f}",
            f"Lift: {opu['pct_lift']:+.2f}% (p={opu['p_value']:.2e})",
            tone="positive" if opu["diff"] > 0 else "negative",
            delta_class="up" if opu["p_value"] < 0.05 else "neutral",
            icon="🧪",
        )
    with r1[1]:
        render_kpi_card(
            "Night Conversion Rate",
            f"{fd['night_conversion_pct']:.2f}% vs {ct['night_conversion_pct']:.2f}%",
            f"Diff: {conv['diff'] * 100:+.2f} pp (p={conv['p_value']:.2e})",
            tone="indigo",
            icon="🎯",
        )
    with r1[2]:
        render_kpi_card(
            "Night AOV (Order Level)",
            f"₹{fd['night_aov']:,.2f} vs ₹{ct['night_aov']:,.2f}",
            f"Diff: ₹{naov['diff']:+.2f} (p={naov['p_value']:.3f})",
            tone="default",
            delta_class="up" if naov["p_value"] < 0.05 and naov["diff"] > 0 else "neutral",
            icon="🛒",
        )
    with r1[3]:
        render_kpi_card(
            "Night CM / Assigned User",
            f"₹{fd['night_cm_per_user']:,.2f} vs ₹{ct['night_cm_per_user']:,.2f}",
            f"Diff: ₹{cm_u['diff']:+.2f}/user (p={cm_u['p_value']:.2e})",
            tone="negative" if cm_u["diff"] < 0 else "positive",
            delta_class="down" if cm_u["diff"] < 0 else "up",
            icon="💸",
        )

    e12 = tests["early_wk1_2"]
    l78 = tests["late_wk7_8"]
    render_insight_panel(
        "PLAIN-ENGLISH EXPERIMENT VERDICT",
        f"""
        • <strong>Did free delivery increase orders?</strong> Yes — across the 8-week test,
        <code>free_delivery</code> placed <strong>{opu['pct_lift']:+.2f}%</strong> more night orders per assigned user
        than <code>control</code> (95% bootstrap CI: [{opu['boot_ci_low']:+.4f}, {opu['boot_ci_high']:+.4f}], Mann-Whitney p = {tests['mann_whitney_p']:.2e}).<br/>
        • <strong>Novelty Effect Check:</strong> Weeks 1–2 lift was <strong>{e12['pct_lift']:+.2f}%</strong>
        vs <strong>{l78['pct_lift']:+.2f}%</strong> in Weeks 7–8! Check the weekly novelty chart below to see how demand responds after launch excitement.<br/>
        • <strong>Does it make money?</strong> <strong>No.</strong> Waiving the ₹25 delivery fee shifts Night CM/assigned user by
        <strong>₹{cm_u['diff']:+.2f}/user</strong> (p = {cm_u['p_value']:.2e}). Free delivery buys volume at a steep loss —
        a subsidy that should NOT be continued unconditionally.
        """,
        variant="red" if cm_u["diff"] < 0 else "green",
    )

    # Row 1: Novelty effect weekly chart & Lift % trend
    render_section_title("Weekly Novelty Effect Analysis (Weeks 1–8 of Experiment)", "📉")
    c1, c2 = st.columns([1.35, 1.0])
    with c1:
        fig_wk = px.line(
            wk_raw,
            x="exp_week",
            y="orders_per_user",
            color="experiment_group",
            markers=True,
            color_discrete_map={"free_delivery": PALETTE["cyan"], "control": PALETTE["control"]},
            labels={"exp_week": "Experiment Week (1 = 28 Sep)", "orders_per_user": "Night Orders / Assigned User", "experiment_group": "Group"},
        )
        fig_wk.update_traces(line=dict(width=3), marker=dict(size=8))
        fig_wk.update_xaxes(dtick=1)
        apply_dark_theme(fig_wk, "Weekly Night Orders per Assigned User (ITT)", height=360)
        st.plotly_chart(fig_wk, width="stretch")

    with c2:
        fig_lift = go.Figure()
        fig_lift.add_bar(
            x=wk_lift["exp_week"],
            y=wk_lift["pct_lift"],
            marker_color=[PALETTE["cyan"] if v > 0 else PALETTE["red"] for v in wk_lift["pct_lift"]],
            text=[f"{v:+.1f}%" for v in wk_lift["pct_lift"]],
            textposition="outside",
            textfont=dict(color="#F8FAFC"),
        )
        fig_lift.add_hline(y=0, line_color="#94A3B8", line_dash="dash")
        fig_lift.update_xaxes(dtick=1, title="Experiment Week")
        fig_lift.update_yaxes(title="% Lift vs Control", ticksuffix="%")
        apply_dark_theme(fig_lift, "Weekly Treatment Lift (% vs Control)", height=360)
        st.plotly_chart(fig_lift, width="stretch")

    # Row 2: Forest plot of treatment effects with 95% CI & City heterogeneity
    render_section_title("Statistical Confidence Intervals & Balance Checks", "📐")
    c3, c4 = st.columns([1.15, 1.0])
    with c3:
        ci_rows = [
            ("Night Orders/User (diff)", opu["diff"], opu["ci_low"], opu["ci_high"], opu["p_value"]),
            ("Overall Orders/User (diff)", tests["overall_orders_per_user"]["diff"], tests["overall_orders_per_user"]["ci_low"], tests["overall_orders_per_user"]["ci_high"], tests["overall_orders_per_user"]["p_value"]),
            ("Early Wk 1–2 Orders/User", e12["diff"], e12["ci_low"], e12["ci_high"], e12["p_value"]),
            ("Late Wk 7–8 Orders/User", l78["diff"], l78["ci_low"], l78["ci_high"], l78["p_value"]),
        ]
        ci_df = pd.DataFrame(ci_rows, columns=["metric", "diff", "low", "high", "p_value"])
        fig_ci = go.Figure()
        fig_ci.add_trace(
            go.Scatter(
                x=ci_df["diff"],
                y=ci_df["metric"],
                mode="markers",
                marker=dict(size=11, color=PALETTE["cyan"]),
                error_x=dict(
                    type="data",
                    symmetric=False,
                    array=(ci_df["high"] - ci_df["diff"]).tolist(),
                    arrayminus=(ci_df["diff"] - ci_df["low"]).tolist(),
                    color="#7DD3FC",
                    thickness=2,
                ),
                hovertemplate="<b>%{y}</b><br>Diff: %{x:+.4f}<extra></extra>",
            )
        )
        fig_ci.add_vline(x=0, line_color=PALETTE["red"], line_dash="dash")
        apply_dark_theme(fig_ci, "95% Confidence Intervals — Orders/User Lift", height=320)
        st.plotly_chart(fig_ci, width="stretch")

    with c4:
        ch = exp["city_heterogeneity"]
        fig_ch = go.Figure(
            go.Bar(
                x=ch["city"],
                y=ch["lift_pct"],
                marker_color=PALETTE["indigo"],
                text=[f"{v:+.1f}%" for v in ch["lift_pct"]],
                textposition="outside",
                textfont=dict(color="#F8FAFC"),
            )
        )
        apply_dark_theme(fig_ch, "Treatment Lift (%) by City", height=320)
        fig_ch.update_yaxes(ticksuffix="%")
        st.plotly_chart(fig_ch, width="stretch")

    # Full summary & balance tables
    render_section_title("Treatment vs Control Summary Table", "📊")
    st.dataframe(exp["summary_table"], width="stretch", hide_index=True)

    with st.expander("⚖️ Randomization Balance Tests & Limitations", expanded=False):
        b_df = pd.DataFrame(
            [
                {"Check": "Sample Ratio Mismatch (50/50 split)", "Statistic": f"χ² = {bal['srm_chi2']:.3f}", "p-value": f"{bal['srm_p']:.4f}", "Status": "PASS ✅" if bal["srm_p"] > 0.05 else "CHECK ⚠️"},
                {"Check": "City Distribution Balance", "Statistic": f"χ² = {bal['city_chi2']:.3f}", "p-value": f"{bal['city_p']:.4f}", "Status": "PASS ✅" if bal["city_p"] > 0.05 else "CHECK ⚠️"},
                {"Check": "Signup Quarter Cohort Balance", "Statistic": f"χ² = {bal['cohort_chi2']:.3f}", "p-value": f"{bal['cohort_p']:.4f}", "Status": "PASS ✅" if bal["cohort_p"] > 0.05 else "CHECK ⚠️"},
                {"Check": "Pre-Launch Orders / User", "Statistic": f"diff = {bal['pre_orders_test']['diff']:+.4f}", "p-value": f"{bal['pre_orders_test']['p_value']:.4f}", "Status": "PASS ✅" if bal["pre_orders_test"]["p_value"] > 0.05 else "CHECK ⚠️"},
            ]
        )
        st.dataframe(b_df, width="stretch", hide_index=True)
        st.markdown(
            """
            **Experiment Limitations:**
            - **SUTVA / Store-level interference:** Both groups draw from the same 16 dark stores and riders; high free-delivery demand could slightly affect control delivery times.
            - **8-week horizon:** Sufficient to observe early novelty dynamics, but long-term retention post-subsidy removal is unobserved.
            - **Single price point:** Tests only ₹0 vs ₹25 fee; does not test minimum-order thresholds (e.g., free delivery above ₹599) or targeted cohorts.
            """
        )


if __name__ == "__main__":
    st.switch_page("app.py")
