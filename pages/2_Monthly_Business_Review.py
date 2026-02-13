"""
Monthly Business Review - One-click MBR generation with PDF/PPT export.
"""

import streamlit as st
import pandas as pd

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.kpi_engine import format_value
from utils.commentary import generate_commentary, generate_executive_summary, generate_category_commentary
from utils.export import generate_pdf_report, generate_pptx_report

st.title("\U0001F4CB Monthly Business Review Generator")

if "kpi_results" not in st.session_state:
    st.warning("Load data from the main page first.")
    st.stop()

kpi_results = st.session_state["kpi_results"]
config = st.session_state["config"]


def _md_safe(text: str) -> str:
    return text.replace("$", r"\$")


def _format_display_date(value) -> str:
    text = str(value).strip()
    try:
        if len(text) == 7 and text[4] == "-":
            return pd.Period(text, freq="M").to_timestamp(how="end").strftime("%m/%d/%Y")
        return pd.to_datetime(value).strftime("%m/%d/%Y")
    except Exception:
        return text


st.sidebar.markdown("### Report Period")
periods = sorted(kpi_results["period"].unique())
selected_period = st.sidebar.selectbox(
    "Generate MBR for:", periods, index=len(periods) - 1, format_func=_format_display_date
)
selected_period_display = _format_display_date(selected_period)

period_df = kpi_results[kpi_results["period"] == selected_period]

st.markdown("### Executive Summary")
summary = generate_executive_summary(kpi_results[kpi_results["period"] <= selected_period], config)
st.markdown(_md_safe(f"*{summary}*"))

st.markdown("### KPI Scorecard")

categories = period_df["category"].unique()
for cat in categories:
    st.markdown(f"**{cat}**")

    cat_df = period_df[period_df["category"] == cat]

    table_data = []
    for _, row in cat_df.iterrows():
        val = format_value(row["value"], row["format"], row.get("decimals"))
        target_str = format_value(row["target"], row["format"], row.get("decimals")) if row.get("target") else "-"
        delta = row.get("delta_pct", 0)
        if delta and not pd.isna(delta):
            delta_str = f"{'▲' if delta > 0 else '▼'} {abs(delta) * 100:.1f}%"
        else:
            delta_str = "-"
        status = "Met" if row.get("target_status") == "met" else "Missed" if row.get("target_status") == "missed" else "-"
        trend = row.get("trend", "stable")
        trend_icon = "Up" if trend == "improving" else "Down" if trend == "declining" else "Flat"

        table_data.append({
            "KPI": row["kpi_name"],
            "Value": val,
            "Target": target_str,
            "vs Prior": delta_str,
            "Target Status": status,
            "Trend": trend_icon,
        })

    st.dataframe(pd.DataFrame(table_data), use_container_width=True, hide_index=True)

    with st.expander(f"{cat} Commentary", expanded=False):
        commentary = generate_category_commentary(
            kpi_results[kpi_results["period"] <= selected_period], cat, config
        )
        st.markdown(_md_safe(commentary))

st.markdown("### Detailed KPI Commentary")
st.caption("Auto-generated from templates in the KPI reference table.")

for _, row in period_df.iterrows():
    commentary = generate_commentary(row.to_dict(), config)
    with st.expander(f"{row['kpi_name']}", expanded=False):
        col1, col2, col3 = st.columns(3)
        col1.metric("Value", format_value(row["value"], row["format"], row.get("decimals")))
        target_val = format_value(row["target"], row["format"], row.get("decimals")) if row.get("target") else "N/A"
        col2.metric("Target", target_val)
        delta = row.get("delta_pct", 0)
        col3.metric("vs Prior", f"{delta * 100:+.1f}%" if delta and not pd.isna(delta) else "-")
        st.markdown(_md_safe(commentary))

st.markdown("---")
st.markdown("### Export Report")
st.caption("Generate a polished report for executive distribution.")

col1, col2, col3 = st.columns(3)
report_title = col1.text_input("Report Title", f"Monthly Business Review - {selected_period_display}")

with col2:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Generate PDF", use_container_width=True):
        with st.spinner("Generating PDF..."):
            try:
                pdf_bytes = generate_pdf_report(
                    kpi_results[kpi_results["period"] <= selected_period], config, title=report_title
                )
                st.download_button(
                    "Download PDF",
                    pdf_bytes,
                    file_name=f"MBR_{selected_period}.pdf",
                    mime="application/pdf",
                )
                st.success("PDF generated!")
            except Exception as e:
                st.error(f"PDF generation failed: {e}")

with col3:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Generate PPT", use_container_width=True):
        with st.spinner("Generating PPT..."):
            try:
                pptx_bytes = generate_pptx_report(
                    kpi_results[kpi_results["period"] <= selected_period], config, title=report_title
                )
                st.download_button(
                    "Download PPT",
                    pptx_bytes,
                    file_name=f"MBR_{selected_period}.pptx",
                    mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                )
                st.success("PPT generated!")
            except Exception as e:
                st.error(f"PPT generation failed: {e}")