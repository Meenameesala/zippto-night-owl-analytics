"""Consistent dark-navy SaaS Plotly styling helpers."""

from __future__ import annotations

import plotly.graph_objects as go

PALETTE = {
    "cyan": "#00D4FF",
    "blue": "#3B82F6",
    "indigo": "#6366F1",
    "green": "#10B981",
    "red": "#F43F5E",
    "amber": "#F59E0B",
    "slate": "#94A3B8",
    "purple": "#A855F7",
    "night": "#6366F1",
    "day": "#00D4FF",
    "free_delivery": "#00D4FF",
    "control": "#64748B",
}


def apply_dark_theme(fig: go.Figure, title: str = "", height: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=14, color="#E2E8F0", family="Inter, sans-serif"),
            x=0.01,
            xanchor="left",
        ) if title else None,
        paper_bgcolor="rgba(12, 21, 39, 0.85)",
        plot_bgcolor="rgba(12, 21, 39, 0.0)",
        font=dict(color="#CBD5E1", family="Inter, sans-serif", size=12),
        height=height,
        margin=dict(l=46, r=24, t=48 if title else 22, b=42),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="rgba(0,0,0,0)",
            font=dict(color="#CBD5E1", size=11),
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
        hoverlabel=dict(
            bgcolor="#0F1B33",
            bordercolor="rgba(0, 212, 255, 0.45)",
            font=dict(color="#F8FAFC", size=12),
        ),
        xaxis=dict(
            gridcolor="rgba(148, 163, 184, 0.10)",
            zerolinecolor="rgba(148, 163, 184, 0.20)",
            tickfont=dict(color="#94A3B8"),
            title_font=dict(color="#94A3B8"),
        ),
        yaxis=dict(
            gridcolor="rgba(148, 163, 184, 0.10)",
            zerolinecolor="rgba(148, 163, 184, 0.20)",
            tickfont=dict(color="#94A3B8"),
            title_font=dict(color="#94A3B8"),
        ),
    )
    return fig
