"""Global interactive filter bar backed by st.session_state."""

from __future__ import annotations

import pandas as pd
import streamlit as st


def render_global_filters(orders_df: pd.DataFrame) -> pd.DataFrame:
    """Render spacious, clip-free global filters and return the filtered DataFrame."""
    min_date = orders_df["date_ist"].min().date()
    max_date = orders_df["date_ist"].max().date()
    all_cities = sorted(orders_df["city"].dropna().unique().tolist())
    all_weeks = sorted(orders_df["week_label"].dropna().unique().tolist())
    all_groups = sorted(orders_df["experiment_group"].dropna().unique().tolist())

    # Initialize session state cleanly once (avoids Streamlit default-vs-key conflicts)
    defaults = {
        "flt_cities": all_cities,
        "flt_dates": (min_date, max_date),
        "flt_weeks": [],
        "flt_daypart": "All",
        "flt_hours": (0, 23),
        "flt_groups": all_groups,
        "flt_period": "Since Launch (W09–W16)",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    def _reset_filters() -> None:
        for k, v in defaults.items():
            st.session_state[k] = v

    with st.expander("🎛️ Global Filters — City, Date, Week, Night/Day, Hour & Experiment Group", expanded=False):
        c1, c2, c3 = st.columns([1.25, 1.2, 1.05], gap="medium")
        with c1:
            sel_cities = st.multiselect("City", options=all_cities, key="flt_cities")
        with c2:
            sel_date = st.date_input(
                "Date Range (IST)",
                min_value=min_date,
                max_value=max_date,
                key="flt_dates",
            )
        with c3:
            sel_weeks = st.multiselect(
                "Week",
                options=all_weeks,
                placeholder="All weeks",
                key="flt_weeks",
            )

        c4, c5, c6 = st.columns([1.0, 1.35, 1.15], gap="medium")
        with c4:
            sel_daypart = st.selectbox("Night / Day", options=["All", "Night", "Day"], key="flt_daypart")
        with c5:
            sel_hours = st.slider("Hour Window (IST)", min_value=0, max_value=23, key="flt_hours")
        with c6:
            sel_groups = st.multiselect("Experiment Group", options=all_groups, key="flt_groups")

        bottom_l, bottom_r = st.columns([3.0, 1.0])
        with bottom_l:
            period_mode = st.radio(
                "Period Scope",
                options=["Since Launch (W09–W16)", "Full 16 Weeks (W01–W16)"],
                horizontal=True,
                key="flt_period",
            )
        with bottom_r:
            st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
            st.button(
                "↺ Reset Filters",
                key="btn_reset_filters",
                width="stretch",
                on_click=_reset_filters,
            )

    # Apply filters efficiently via boolean mask
    mask = pd.Series(True, index=orders_df.index)
    if period_mode == "Since Launch (W09–W16)":
        mask &= orders_df["since_launch"]
    if sel_cities:
        mask &= orders_df["city"].isin(sel_cities)
    if isinstance(sel_date, (tuple, list)) and len(sel_date) == 2:
        d0, d1 = pd.Timestamp(sel_date[0]), pd.Timestamp(sel_date[1])
        mask &= (orders_df["date_ist"] >= d0) & (orders_df["date_ist"] <= d1)
    if sel_weeks:
        mask &= orders_df["week_label"].isin(sel_weeks)
    if sel_daypart != "All":
        mask &= orders_df["day_part"] == sel_daypart
    if sel_hours != (0, 23):
        mask &= orders_df["hour_ist"].between(sel_hours[0], sel_hours[1])
    if sel_groups:
        mask &= orders_df["experiment_group"].isin(sel_groups)

    filtered = orders_df.loc[mask]

    active_bits = [
        f"Scope: {period_mode}",
        f"Cities: {len(sel_cities)}/{len(all_cities)}",
        f"Day-Part: {sel_daypart}",
        f"Hours: {sel_hours[0]:02d}:00–{sel_hours[1]:02d}:59 IST",
        f"Filtered Orders: {len(filtered):,}",
    ]
    st.caption("  •  ".join(active_bits))
    return filtered
