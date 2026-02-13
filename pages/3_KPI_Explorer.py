"""
KPI Explorer - Deep-dive analysis for selected KPIs.
"""

import streamlit as st
import pandas as pd
import plotly.express as px

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.kpi_engine import format_value

st.title("\U0001F50D KPI Explorer")

if "kpi_results" not in st.session_state or "df" not in st.session_state:
    st.warning("Load data from the main page first.")
    st.stop()

kpi_results = st.session_state["kpi_results"].copy()
df = st.session_state["df"].copy()


def _format_period_label(value) -> str:
    text = str(value).strip()
    try:
        if len(text) == 7 and text[4] == "-":
            return pd.Period(text, freq="M").strftime("%b %Y")
        return pd.to_datetime(text).strftime("%b %Y")
    except Exception:
        return text


st.sidebar.markdown("### Explorer Filters")

kpi_options = (
    kpi_results[["kpi_id", "kpi_name"]]
    .drop_duplicates()
    .sort_values("kpi_name")
)
kpi_label_to_id = {
    f"{row.kpi_name} ({row.kpi_id})": row.kpi_id
    for row in kpi_options.itertuples(index=False)
}
selected_kpi_label = st.sidebar.selectbox("KPI", list(kpi_label_to_id.keys()))
selected_kpi_id = kpi_label_to_id[selected_kpi_label]

periods = sorted(kpi_results["period"].dropna().astype(str).unique().tolist())
if len(periods) >= 2:
    period_range = st.sidebar.select_slider(
        "Period Range",
        options=periods,
        value=(periods[0], periods[-1]),
        format_func=_format_period_label,
    )
else:
    period_range = (periods[0], periods[0]) if periods else (None, None)

kpi_df = kpi_results[kpi_results["kpi_id"] == selected_kpi_id].copy()
if period_range[0] is not None:
    kpi_df = kpi_df[(kpi_df["period"] >= period_range[0]) & (kpi_df["period"] <= period_range[1])]

if kpi_df.empty:
    st.info("No KPI data available for the current selection.")
    st.stop()

kpi_df = kpi_df.sort_values("period")
kpi_df["period_display"] = kpi_df["period"].apply(_format_period_label)
latest = kpi_df.iloc[-1]
previous = kpi_df.iloc[-2] if len(kpi_df) > 1 else None

col1, col2, col3, col4 = st.columns(4)
col1.metric("Latest Value", format_value(latest["value"], latest.get("format", "number"), latest.get("decimals")))
col2.metric("Period", _format_period_label(latest["period"]))
col3.metric(
    "Target",
    format_value(latest.get("target"), latest.get("format", "number"), latest.get("decimals"))
    if pd.notna(latest.get("target"))
    else "N/A",
)
if previous is not None and pd.notna(previous["value"]) and previous["value"] != 0:
    delta_pct = (latest["value"] - previous["value"]) / abs(previous["value"])
    col4.metric("vs Prior", f"{delta_pct * 100:+.1f}%")
else:
    col4.metric("vs Prior", "N/A")

st.markdown("### KPI Trend")
trend_fig = px.line(
    kpi_df,
    x="period_display",
    y="value",
    markers=True,
    title=f"{latest['kpi_name']} Over Time",
)
trend_fig.update_layout(height=420, xaxis_title="", yaxis_title="Value")
st.plotly_chart(trend_fig, use_container_width=True)

st.markdown("### Revenue Breakdown")
if "is_cancellation" in df.columns:
    valid_df = df[~df["is_cancellation"]].copy()
else:
    valid_df = df.copy()

possible_dims = ["Country", "Description", "Customer ID", "StockCode", "DayOfWeek"]
available_dims = [c for c in possible_dims if c in valid_df.columns]

if "Revenue" not in valid_df.columns or not available_dims:
    st.info("Revenue breakdown is unavailable for this dataset.")
else:
    dim = st.selectbox("Break down by", available_dims, index=0)
    top_n = st.slider("Top N", min_value=5, max_value=30, value=10, step=1)

    breakdown = (
        valid_df.groupby(dim, dropna=False)["Revenue"]
        .sum()
        .sort_values(ascending=False)
        .head(top_n)
        .reset_index()
    )
    breakdown[dim] = breakdown[dim].fillna("Unknown").astype(str)

    bar_fig = px.bar(
        breakdown,
        x=dim,
        y="Revenue",
        title=f"Top {top_n} by Revenue",
    )
    bar_fig.update_layout(height=450, xaxis_title="", yaxis_title="Revenue ($)")
    st.plotly_chart(bar_fig, use_container_width=True)

    display_tbl = breakdown.copy()
    display_tbl["Revenue"] = display_tbl["Revenue"].map(lambda x: f"${x:,.2f}")
    st.dataframe(display_tbl, use_container_width=True, hide_index=True)

if "InvoiceDate" in valid_df.columns and "Revenue" in valid_df.columns:
    st.markdown("### Daily Revenue Trend")
    daily = (
        valid_df.assign(Date=pd.to_datetime(valid_df["InvoiceDate"]).dt.date)
        .groupby("Date")["Revenue"]
        .sum()
        .reset_index()
    )
    daily_fig = px.line(daily, x="Date", y="Revenue")
    daily_fig.update_layout(height=360, xaxis_title="", yaxis_title="Revenue ($)")
    st.plotly_chart(daily_fig, use_container_width=True)
