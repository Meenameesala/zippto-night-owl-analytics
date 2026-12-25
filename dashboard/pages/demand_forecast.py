"""Page 6 — 4-Week Night Demand Forecast."""

from __future__ import annotations

import pandas as pd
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
    fc = ctx["forecast"]
    diag = fc["diagnostics"]
    hist = fc["daily_history"]
    fut = fc["daily_forecast"]
    wk_comb = fc["weekly_combined"]
    wk_fut = fc["weekly_forecast"]
    cv_tbl = fc["cv_table"]
    best_cv = cv_tbl.iloc[0]

    render_hero_header(
        title="4-Week Night Demand Forecast (W17–W20)",
        subtitle=f"Time-series projection built from {diag['observed_days']} actual post-launch days (28 Sep – 22 Nov 2026)",
        status_text=fc["selected_model"],
        refresh_label=f"Holdout MAPE: {best_cv['mape_pct']:.2f}%",
    )

    r1 = st.columns(4)
    with r1[0]:
        render_kpi_card("4-Week Forecast", f"{diag['total_4wk_forecast']:,.0f}", f"95% PI: {diag['total_4wk_pi_low']:,.0f}–{diag['total_4wk_pi_high']:,.0f}", tone="indigo", icon="🔮")
    with r1[1]:
        render_kpi_card("Hist. Avg Daily Orders", f"{diag['avg_daily_orders_hist']:,.1f}", f"{diag['observed_days']} observed nights", icon="📊")
    with r1[2]:
        render_kpi_card("Holdout RMSE", f"{best_cv['rmse']:.2f}", f"MAE: {best_cv['mae']:.2f} • MAPE: {best_cv['mape_pct']:.2f}%", tone="positive", icon="🎯")
    with r1[3]:
        render_kpi_card(
            "Daily Trend Slope",
            f"{diag['trend_slope_per_day']:+.2f}/day",
            f"p = {diag['trend_slope_p_value']:.2e} (novelty decay)",
            tone="amber" if diag["trend_slope_per_day"] < 0 else "positive",
            delta_class="down" if diag["trend_slope_per_day"] < 0 else "up",
            icon="📉",
        )

    render_insight_panel(
        "FORECAST INTERPRETATION & IMPORTANT LIMITATION",
        f"""
        Using <strong>{fc['selected_model']}</strong> (selected via 14-day chronological holdout validation),
        Zippto Night Owl is projected to receive <strong>{diag['total_4wk_forecast']:,.0f} night orders</strong>
        over the next 4 weeks (23 Nov – 20 Dec 2026, 95% PI: {diag['total_4wk_pi_low']:,.0f}–{diag['total_4wk_pi_high']:,.0f}).<br/><br/>
        <strong>Key Analytical Caveat:</strong> The statistically significant negative trend slope
        (<strong>{diag['trend_slope_per_day']:+.2f} orders/day</strong>, p = {diag['trend_slope_p_value']:.2e}) is primarily
        driven by the <strong>free-delivery novelty decay</strong> inside the treatment arm (Wk 1→Wk 8 fell from 2,287 → 1,777 orders)
        rather than control demand shrinking (control stayed flat/rising: 1,659 → 1,761!). Linear extrapolation should therefore
        be treated as a <em>conservative lower-bound guide</em> — not a permanent secular decline.
        """,
    )

    render_section_title("Daily Actual vs 28-Day Forecast (with 95% Prediction Interval)", "📈")
    fig_d = go.Figure()
    fig_d.add_trace(
        go.Scatter(
            x=hist["date_ist"], y=hist["night_orders"],
            mode="lines+markers", name="Actual Night Orders",
            line=dict(color=PALETTE["cyan"], width=2.2), marker=dict(size=4),
        )
    )
    fig_d.add_trace(
        go.Scatter(
            x=fut["date_ist"], y=fut["pi_high_95"],
            mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip",
        )
    )
    fig_d.add_trace(
        go.Scatter(
            x=fut["date_ist"], y=fut["pi_low_95"],
            mode="lines", line=dict(width=0), fill="tonexty",
            fillcolor="rgba(99, 102, 241, 0.22)", name="95% Prediction Interval", hoverinfo="skip",
        )
    )
    fig_d.add_trace(
        go.Scatter(
            x=fut["date_ist"], y=fut["predicted_orders"],
            mode="lines+markers", name="Forecast (Next 28 Days)",
            line=dict(color=PALETTE["indigo"], width=2.6, dash="dash"), marker=dict(size=5),
        )
    )
    apply_dark_theme(fig_d, "Daily Night Order Demand: Historical & 4-Week Projection", height=390)
    st.plotly_chart(fig_d, width="stretch")

    render_section_title("Weekly Forecast & Model Validation", "📊")
    c1, c2 = st.columns([1.3, 1.0])
    with c1:
        fig_w = go.Figure()
        for t_label, color in [("Actual", PALETTE["cyan"]), ("Forecast", PALETTE["indigo"])]:
            sub = wk_comb[wk_comb["type"] == t_label]
            fig_w.add_bar(
                x=sub["week_label"], y=sub["orders"], name=t_label, marker_color=color,
                text=[f"{v:,.0f}" for v in sub["orders"]], textposition="outside",
                textfont=dict(color="#F8FAFC", size=10),
                error_y=dict(
                    type="data",
                    symmetric=False,
                    array=(sub["pi_high_95"] - sub["orders"]).fillna(0).tolist(),
                    arrayminus=(sub["orders"] - sub["pi_low_95"]).fillna(0).tolist(),
                    color="#A5B4FC",
                ) if t_label == "Forecast" else None,
            )
        apply_dark_theme(fig_w, "Weekly Night Orders (W09–W16 Actual vs W17–W20 Forecast)", height=350)
        st.plotly_chart(fig_w, width="stretch")

    with c2:
        st.markdown("**Chronological Holdout Evaluation (14-Day Test Set)**")
        st.dataframe(
            cv_tbl.style.format({"mae": "{:.2f}", "rmse": "{:.2f}", "mape_pct": "{:.2f}%"}),
            width="stretch",
            hide_index=True,
        )
        st.markdown("**4-Week Forecast Table (95% Prediction Interval)**")
        st.dataframe(
            wk_fut.assign(week_label="W" + wk_fut["week_num"].astype(str))[
                ["week_label", "week_start", "orders", "pi_low_95", "pi_high_95"]
            ].style.format({"orders": "{:,.0f}", "pi_low_95": "{:,.0f}", "pi_high_95": "{:,.0f}"}),
            width="stretch",
            hide_index=True,
        )


if __name__ == "__main__":
    st.switch_page("app.py")
