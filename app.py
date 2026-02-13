"""
Automated KPI Reporting Engine entrypoint with explicit page navigation.
"""

import streamlit as st
import pandas as pd
from pathlib import Path


st.set_page_config(
    page_title="KPI Reporting Engine",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner="Loading data...")
def load_cached_data(source, uploaded_file=None):
    from utils.data_loader import load_data, generate_synthetic_data, load_retail_data

    if source == "Generate synthetic demo":
        return generate_synthetic_data()
    if source == "Upload CSV/Excel" and uploaded_file is not None:
        import os
        import tempfile

        suffix = Path(uploaded_file.name).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(uploaded_file.getvalue())
            tmp_path = tmp.name
        try:
            return load_retail_data(tmp_path)
        finally:
            os.unlink(tmp_path)

    return load_data()


@st.cache_data(show_spinner="Computing KPIs...")
def compute_cached_kpis(_df_hash, df):
    from utils.kpi_engine import load_config, compute_all_kpis, compute_period_comparison

    config = load_config()
    kpi_results = compute_all_kpis(df, config)
    kpi_results = compute_period_comparison(kpi_results)
    return kpi_results, config


def render_home() -> None:
    st.markdown(
        """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
    .stApp { font-family: 'Source Sans 3', sans-serif; }
    .subtitle { font-size: 1.1rem; color: inherit !important; margin-top: 0.3rem; margin-bottom: 1.5rem; }
    .card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 1.25rem; }
    .card-title { font-size: 0.8rem; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.05em; font-family: 'JetBrains Mono', monospace; }
    .card-value { font-size: 1.8rem; font-weight: 700; color: #0f172a; }
    .section-title { font-size: 1.2rem; font-weight: 700; color: inherit !important; border-bottom: 2px solid #e2e8f0; padding-bottom: 0.4rem; margin-top: 1.5rem; }
    .category-title {
        font-size: 1.75rem;
        font-weight: 700;
        color: inherit !important;
        text-decoration: underline;
        text-underline-offset: 0.22em;
        text-decoration-thickness: 2px;
        margin-top: 1rem;
        margin-bottom: 0.5rem;
    }
</style>
""",
        unsafe_allow_html=True,
    )

    st.sidebar.markdown("### Data Source")
    data_source = st.sidebar.radio(
        "Load data from:",
        ["Auto-detect (data/ folder)", "Upload CSV/Excel", "Generate synthetic demo"],
        index=0,
    )

    uploaded_file = None
    if data_source == "Upload CSV/Excel":
        uploaded_file = st.sidebar.file_uploader("Upload file", type=["csv", "xlsx", "xls"])
        if uploaded_file is None:
            st.info("Upload a CSV or Excel file to get started.")
            st.stop()

    try:
        df = load_cached_data(data_source, uploaded_file)
        st.session_state["df"] = df
    except Exception as exc:
        st.error(f"Error loading data: {exc}")
        st.info("Try selecting 'Generate synthetic demo' to explore the app.")
        st.stop()

    df_hash = pd.util.hash_pandas_object(df.head(100)).sum()
    kpi_results, config = compute_cached_kpis(df_hash, df)
    st.session_state["kpi_results"] = kpi_results
    st.session_state["config"] = config

    st.title("\U0001F4CA KPI Reporting Engine")
    st.markdown(
        '<p class="subtitle">Ref-table-driven KPI computation | Auto-generated commentary | Exportable MBR reports</p>',
        unsafe_allow_html=True,
    )

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.markdown(
            f"""<div class="card"><div class="card-title">Rows</div>
<div class="card-value">{len(df):,}</div></div>""",
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            f"""<div class="card"><div class="card-title">Invoices</div>
<div class="card-value">{df['Invoice'].nunique():,}</div></div>""",
            unsafe_allow_html=True,
        )
    with col3:
        n_cust = df["Customer ID"].nunique() if "Customer ID" in df.columns else 0
        st.markdown(
            f"""<div class="card"><div class="card-title">Customers</div>
<div class="card-value">{n_cust:,}</div></div>""",
            unsafe_allow_html=True,
        )
    with col4:
        st.markdown(
            f"""<div class="card"><div class="card-title">Date Range</div>
<div class="card-value" style="font-size:1rem">{df['InvoiceDate'].min().strftime('%m/%d/%Y')}<br>to {df['InvoiceDate'].max().strftime('%m/%d/%Y')}</div></div>""",
            unsafe_allow_html=True,
        )
    with col5:
        n_kpis = len([k for k in config.get("kpis", []) if k.get("enabled", True)])
        st.markdown(
            f"""<div class="card"><div class="card-title">Active KPIs</div>
<div class="card-value">{n_kpis}</div></div>""",
            unsafe_allow_html=True,
        )

    st.markdown('<p class="section-title">Latest Period KPI Snapshot</p>', unsafe_allow_html=True)

    latest_period = kpi_results["period"].max()
    latest_kpis = kpi_results[kpi_results["period"] == latest_period]

    from utils.kpi_engine import format_value

    categories = latest_kpis["category"].unique()
    for cat in categories:
        st.markdown(f'<p class="category-title">{cat}</p>', unsafe_allow_html=True)
        cat_kpis = latest_kpis[latest_kpis["category"] == cat]
        cols = st.columns(min(4, len(cat_kpis)))

        for i, (_, row) in enumerate(cat_kpis.iterrows()):
            with cols[i % len(cols)]:
                val = format_value(row["value"], row["format"], row.get("decimals"))
                delta = row.get("delta_pct", 0)
                if delta and not pd.isna(delta):
                    delta_str = f"{delta * 100:+.1f}%"
                else:
                    delta_str = "-"

                status_icon = "Met" if row.get("target_status") == "met" else "Missed" if row.get("target_status") == "missed" else ""
                st.metric(
                    label=f"{status_icon} {row['kpi_name']}".strip(),
                    value=val,
                    delta=delta_str if delta_str != "-" else None,
                )

    st.markdown('<p class="section-title">Dashboard Pages</p>', unsafe_allow_html=True)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown("**📈 KPI Dashboard**\n\nInteractive charts showing all KPIs over time with targets and trends.")
    with col2:
        st.markdown("**📋 Monthly Business Review**\n\nOne-click MBR generation with commentary and PDF/PPT export.")
    with col3:
        st.markdown("**🔍 KPI Explorer**\n\nDeep-dive into individual KPIs with breakdowns by country, product, time.")
    with col4:
        st.markdown("**⚙ Config Editor**\n\nView and modify the KPI reference table live.")

    st.markdown("---")
    st.caption("Shane Hendel · [LinkedIn](https://www.linkedin.com/in/shanehendel)")


if hasattr(st, "navigation") and hasattr(st, "Page"):
    nav = st.navigation(
        [
            st.Page(render_home, title="KPI Reporting Engine", icon="📊"),
            st.Page("pages/1_KPI_Dashboard.py", title="KPI Dashboard", icon="📈"),
            st.Page("pages/2_Monthly_Business_Review.py", title="Monthly Business Review", icon="📋"),
            st.Page("pages/3_KPI_Explorer.py", title="KPI Explorer", icon="🔍"),
            st.Page("pages/4_Config_Editor.py", title="Config Editor", icon="⚙"),
        ],
        position="sidebar",
    )
    nav.run()
else:
    render_home()
