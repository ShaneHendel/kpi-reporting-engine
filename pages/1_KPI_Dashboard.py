"""
KPI Dashboard - Interactive time-series visualizations for all KPIs.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.kpi_engine import format_value


st.title("\U0001F4C8 KPI Dashboard")

if "kpi_results" not in st.session_state:
    st.warning("Load data from the main page first.")
    st.stop()

kpi_results = st.session_state["kpi_results"]


def _format_period_label(value) -> str:
    text = str(value).strip()
    try:
        if len(text) == 7 and text[4] == "-":
            return pd.Period(text, freq="M").strftime("%b %Y")
        return pd.to_datetime(text).strftime("%b %Y")
    except Exception:
        return text


# Sidebar Filters
st.sidebar.markdown("### Filters")

categories = sorted(kpi_results["category"].unique())
selected_cats = st.sidebar.multiselect("Categories", categories, default=categories)

periods = sorted(kpi_results["period"].unique())
if len(periods) > 2:
    period_range = st.sidebar.select_slider(
        "Period Range",
        options=periods,
        value=(periods[0], periods[-1]),
        format_func=_format_period_label,
    )
    filtered = kpi_results[
        (kpi_results["category"].isin(selected_cats))
        & (kpi_results["period"] >= period_range[0])
        & (kpi_results["period"] <= period_range[1])
    ]
else:
    filtered = kpi_results[kpi_results["category"].isin(selected_cats)]

# Target Achievement Summary
st.markdown("### Target Achievement")
latest = filtered["period"].max()
latest_df = filtered[filtered["period"] == latest]

met = latest_df[latest_df["target_status"] == "met"]
missed = latest_df[latest_df["target_status"] == "missed"]

col1, col2, col3 = st.columns(3)
col1.metric("Targets Met", len(met))
col2.metric("Targets Missed", len(missed))
col3.metric("Total Tracked", len(latest_df))

# KPI Trend Charts
for cat in selected_cats:
    st.markdown(f"### {cat} KPIs")

    cat_kpis = filtered[filtered["category"] == cat]
    kpi_ids = cat_kpis["kpi_id"].unique()

    n_kpis = len(kpi_ids)
    cols_per_row = min(3, n_kpis)

    for row_start in range(0, n_kpis, cols_per_row):
        cols = st.columns(cols_per_row)
        for i, kpi_id in enumerate(kpi_ids[row_start : row_start + cols_per_row]):
            kpi_data = cat_kpis[cat_kpis["kpi_id"] == kpi_id].sort_values("period").copy()
            kpi_data["period_display"] = kpi_data["period"].apply(_format_period_label)

            kpi_name = kpi_data["kpi_name"].iloc[0]
            target = kpi_data["target"].iloc[0]
            direction = kpi_data["direction"].iloc[0]
            fmt = kpi_data["format"].iloc[0]

            with cols[i]:
                fig = go.Figure()

                fig.add_trace(
                    go.Scatter(
                        x=kpi_data["period_display"],
                        y=kpi_data["value"],
                        mode="lines+markers",
                        name=kpi_name,
                        line=dict(color="#0f172a", width=2.5),
                        marker=dict(size=5),
                        hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>",
                    )
                )

                if target is not None:
                    fig.add_hline(
                        y=target,
                        line_dash="dash",
                        line_color="#f59e0b",
                        annotation_text=f"Target: {format_value(target, fmt)}",
                        annotation_font_size=10,
                        annotation_font_color="#f59e0b",
                    )

                latest_val = kpi_data["value"].iloc[-1] if len(kpi_data) > 0 else 0
                if target is not None:
                    if direction == "higher_is_better":
                        area_color = (
                            "rgba(16,185,129,0.1)" if latest_val >= target else "rgba(239,68,68,0.1)"
                        )
                    else:
                        area_color = (
                            "rgba(16,185,129,0.1)" if latest_val <= target else "rgba(239,68,68,0.1)"
                        )
                else:
                    area_color = "rgba(15,23,42,0.05)"

                fig.add_trace(
                    go.Scatter(
                        x=kpi_data["period_display"],
                        y=kpi_data["value"],
                        fill="tozeroy",
                        fillcolor=area_color,
                        line=dict(width=0),
                        showlegend=False,
                        hoverinfo="skip",
                    )
                )

                fig.update_layout(
                    title=dict(text=kpi_name, font=dict(size=13)),
                    height=240,
                    margin=dict(l=0, r=10, t=35, b=20),
                    xaxis=dict(showgrid=False, tickfont=dict(size=9), title=""),
                    yaxis=dict(gridcolor="#f1f5f9", tickfont=dict(size=9)),
                    plot_bgcolor="white",
                    showlegend=False,
                    hovermode="x unified",
                )

                st.plotly_chart(fig, use_container_width=True)

# KPI Correlation Heatmap
with st.expander("KPI Correlation Matrix", expanded=False):
    pivot = filtered.pivot_table(index="period", columns="kpi_name", values="value")
    pivot.index = pivot.index.map(_format_period_label)
    if len(pivot) > 3:
        corr = pivot.corr()
        fig_corr = px.imshow(
            corr,
            text_auto=".2f",
            color_continuous_scale=["#dc2626", "#ffffff", "#0f172a"],
            zmin=-1,
            zmax=1,
        )
        fig_corr.update_layout(height=500, font=dict(size=10))
        st.plotly_chart(fig_corr, use_container_width=True)
    else:
        st.info("Need more periods for correlation analysis.")
