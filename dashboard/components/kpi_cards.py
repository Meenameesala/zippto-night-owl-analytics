"""Reusable styled KPI cards, headers, badges, and insight panels."""

from __future__ import annotations

import streamlit as st


def render_hero_header(
    title: str,
    subtitle: str,
    period_label: str = "03 Aug – 22 Nov 2026 (IST)",
    status_text: str = "DuckDB Verified",
    refresh_label: str = "316,981 Clean Orders",
) -> None:
    st.markdown(
        f"""
        <div class="hero-header">
            <div>
                <h1 class="hero-title">{title}</h1>
                <p class="hero-subtitle">{subtitle}</p>
            </div>
            <div class="status-badges">
                <span class="badge badge-cyan">📅 {period_label}</span>
                <span class="badge badge-green">● {status_text}</span>
                <span class="badge">⚡ {refresh_label}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    delta: str = "",
    tone: str = "default",
    delta_class: str = "neutral",
    icon: str = "",
) -> None:
    tone_cls = {
        "positive": "kpi-positive",
        "negative": "kpi-negative",
        "amber": "kpi-amber",
        "indigo": "kpi-indigo",
    }.get(tone, "")
    delta_html = f'<div class="kpi-delta"><span class="{delta_class}">{delta}</span></div>' if delta else ""
    icon_html = f'<span>{icon}</span>' if icon else ""
    st.markdown(
        f"""
        <div class="kpi-card {tone_cls}">
            <div class="kpi-label"><span>{label}</span>{icon_html}</div>
            <div class="kpi-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_panel(heading: str, body_html: str, variant: str = "default") -> None:
    cls = {
        "red": "verdict-red",
        "green": "verdict-green",
    }.get(variant, "")
    st.markdown(
        f"""
        <div class="insight-panel {cls}">
            <div class="insight-heading">{heading}</div>
            <div class="insight-body">{body_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_title(text: str, icon: str = "") -> None:
    prefix = f"{icon} " if icon else ""
    st.markdown(f'<div class="section-title">{prefix}{text}</div>', unsafe_allow_html=True)
