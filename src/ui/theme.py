"""Theme and styling helpers for S5G-RMS.

Visual direction: light warm background, navy headings, teal primary,
green/amber/red for status only. Rounded cards, clean sans-serif.
Status must always show TEXT labels, never color alone.
"""
from __future__ import annotations

import streamlit as st

STATUS_COLORS = {
    "Healthy": "#1f9d6a",   # green
    "Warning": "#d89a1c",   # amber
    "Violated": "#d9534f",  # red
    "Unknown": "#6b7280",
}

STATUS_ICONS = {
    "Healthy": "OK",
    "Warning": "WARN",
    "Violated": "ALERT",
    "Unknown": "N/A",
}


def inject_css() -> None:
    """Inject global CSS for the S5G-RMS theme."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;600;700&display=swap');
        html, body, [class*="css"] {
            font-family: 'Source Sans 3', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }
        .stApp {
            background-color: #FAF8F5;
            color: #1f2d3d;
        }
        h1, h2, h3, h4 {
            color: #16324F !important;
            letter-spacing: -0.01em;
        }
        /* Sidebar */
        section[data-testid="stSidebar"] {
            background-color: #F0EFEB;
            border-right: 1px solid #E2E0D8;
        }
        /* Cards */
        .s5g-card {
            background: #FFFFFF;
            border: 1px solid #E8E5DF;
            border-radius: 12px;
            padding: 1rem 1.1rem;
            box-shadow: 0 1px 2px rgba(22,50,79,0.04);
            margin-bottom: 0.75rem;
        }
        .s5g-card-title {
            font-size: 0.85rem;
            color: #5a6a7a;
            margin-bottom: 0.25rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.03em;
        }
        .s5g-card-value {
            font-size: 1.7rem;
            font-weight: 700;
            color: #16324F;
            line-height: 1.2;
        }
        .s5g-card-sub {
            font-size: 0.8rem;
            color: #6b7280;
            margin-top: 0.25rem;
        }
        /* Status badge - always text + color */
        .s5g-status {
            display: inline-block;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 700;
            border: 1px solid transparent;
        }
        .s5g-status-healthy { background: #e8f7f1; color: #166b4a; border-color: #bfe6d5; }
        .s5g-status-warning { background: #fff8e6; color: #8a6208; border-color: #f0dea8; }
        .s5g-status-violated { background: #fdebec; color: #a12f2c; border-color: #f2c9cb; }
        .s5g-status-unknown { background: #f3f4f6; color: #4b5563; border-color: #d1d5db; }
        /* Simulation badge */
        .s5g-sim-badge {
            display: inline-block;
            background: #E6F4F4;
            color: #0F766E;
            border: 1px solid #9FD6D3;
            padding: 0.2rem 0.7rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.02em;
        }
        .s5g-disclaimer {
            font-size: 0.78rem;
            color: #5f6f7f;
            background: #F7F5F2;
            border: 1px solid #E6E2DB;
            border-radius: 8px;
            padding: 0.5rem 0.75rem;
            margin-top: 0.5rem;
        }
        /* Buttons */
        .stButton > button {
            border-radius: 8px;
            font-weight: 600;
        }
        /* Dataframe container */
        [data-testid="stDataFrame"] {
            border-radius: 8px;
            overflow: hidden;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> str:
    """Return HTML for a text-first status badge."""
    normalized = status if status in STATUS_COLORS else "Unknown"
    cls = f"s5g-status s5g-status-{normalized.lower()}"
    icon = STATUS_ICONS.get(normalized, "")
    # Text is always visible; color is secondary
    return f'<span class="{cls}">{icon} {normalized}</span>'


def render_simulation_badge() -> None:
    """Render the visible Simulation badge and disclaimer."""
    st.sidebar.markdown(
        '<div class="s5g-sim-badge">SIMULATION MODE</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        '<div class="s5g-disclaimer">'
        "This is a software-only simulation. Values shown are modeled demo data, "
        "not real 5G network measurements."
        "</div>",
        unsafe_allow_html=True,
    )


def kpi_card(title: str, value: str, subtitle: str = "") -> str:
    """Return HTML for a KPI card."""
    sub_html = f'<div class="s5g-card-sub">{subtitle}</div>' if subtitle else ""
    return (
        f'<div class="s5g-card">'
        f'<div class="s5g-card-title">{title}</div>'
        f'<div class="s5g-card-value">{value}</div>'
        f"{sub_html}</div>"
    )
