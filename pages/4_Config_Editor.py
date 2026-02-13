"""
Config Editor - View and modify the KPI reference table live.
"""

import streamlit as st
import yaml
import pandas as pd
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.kpi_engine import load_config, compute_all_kpis, compute_period_comparison

st.title("\u2699 KPI Reference Table Editor")

st.markdown("""
This is the **ref-table-driven** configuration that powers the entire engine.
Every KPI is defined declaratively - add, modify, or disable KPIs without touching code.
""")

CONFIG_PATH = Path(__file__).parent.parent / "config" / "kpi_config.yaml"
config = load_config(str(CONFIG_PATH))
kpis = config.get("kpis", [])


def _refresh_session_kpis(updated_config: dict) -> None:
    """Recompute session KPI results so dashboard pages reflect config edits immediately."""
    if "df" not in st.session_state:
        return

    df = st.session_state["df"]
    kpi_results = compute_all_kpis(df, updated_config)
    kpi_results = compute_period_comparison(kpi_results)

    st.session_state["config"] = updated_config
    st.session_state["kpi_results"] = kpi_results


# KPI Overview Table
st.markdown("### Active KPI Definitions")

table_data = []
for kpi in kpis:
    table_data.append(
        {
            "ID": kpi["id"],
            "Name": kpi["name"],
            "Category": kpi.get("category", "Other"),
            "Calculation": kpi["calculation"],
            "Column": kpi.get("column", "-"),
            "Format": kpi.get("format", "number"),
            "Target": kpi.get("target", None),
            "Direction": kpi.get("direction", "-"),
            "Enabled": bool(kpi.get("enabled", True)),
        }
    )

editable_df = pd.DataFrame(table_data)
edited_df = st.data_editor(
    editable_df,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Enabled": st.column_config.CheckboxColumn("Enabled", help="Toggle KPI on/off"),
        "Target": st.column_config.NumberColumn("Target", help="Edit KPI target value", step=0.1),
    },
    disabled=[col for col in editable_df.columns if col not in ["Enabled", "Target"]],
    key="kpi_settings_editor",
)

if st.button("Save KPI Settings", type="primary"):
    try:
        enabled_map = {}
        target_map = {}

        for _, row in edited_df.iterrows():
            kpi_id = row["ID"]
            enabled_map[kpi_id] = bool(row["Enabled"])

            raw_target = row["Target"]
            if raw_target is None or (isinstance(raw_target, str) and raw_target.strip() == "") or pd.isna(raw_target):
                target_map[kpi_id] = None
            else:
                target_value = float(raw_target)
                target_map[kpi_id] = int(target_value) if target_value.is_integer() else target_value

        for kpi in kpis:
            kpi_id = kpi["id"]
            kpi["enabled"] = enabled_map.get(kpi_id, bool(kpi.get("enabled", True)))
            if kpi_id in target_map:
                kpi["target"] = target_map[kpi_id]

        config["kpis"] = kpis
        with open(CONFIG_PATH, "w", encoding="utf-8-sig") as f:
            yaml.safe_dump(config, f, sort_keys=False, allow_unicode=True)

        _refresh_session_kpis(config)
        st.success("KPI settings saved to config/kpi_config.yaml")
        st.rerun()
    except Exception as e:
        st.error(f"Failed to save settings: {e}")

# KPI Schema Reference
st.markdown("### KPI Definition Schema")

schema_data = [
    {"Field": "id", "Required": "Yes", "Type": "string", "Description": "Unique identifier for the KPI"},
    {"Field": "name", "Required": "Yes", "Type": "string", "Description": "Display name shown in dashboard and reports"},
    {"Field": "category", "Required": "Yes", "Type": "string", "Description": "Grouping: Financial, Customer, Product, Operational"},
    {"Field": "calculation", "Required": "Yes", "Type": "enum", "Description": "sum, mean, count, count_distinct, ratio, custom"},
    {"Field": "column", "Required": "Yes", "Type": "string", "Description": "DataFrame column to aggregate (or numerator for ratio)"},
    {"Field": "denominator", "Required": "ratio only", "Type": "string", "Description": "Denominator column or KPI id for ratio calculation"},
    {"Field": "filter", "Required": "No", "Type": "dict", "Description": "Column:value pairs to filter data before computation"},
    {"Field": "format", "Required": "No", "Type": "enum", "Description": "currency, number, percent, decimal"},
    {"Field": "decimals", "Required": "No", "Type": "int", "Description": "Decimal places for display"},
    {"Field": "target", "Required": "No", "Type": "number", "Description": "Monthly target value for goal tracking"},
    {"Field": "direction", "Required": "No", "Type": "enum", "Description": "higher_is_better or lower_is_better"},
    {"Field": "commentary_template", "Required": "No", "Type": "string", "Description": "Template with {value}, {target}, {delta_pct}, {status_commentary}"},
    {"Field": "enabled", "Required": "No", "Type": "bool", "Description": "Toggle KPI on/off without deleting definition"},
]

st.dataframe(pd.DataFrame(schema_data), use_container_width=True, hide_index=True)

# Add KPI Helper
st.markdown("### Quick Add KPI")
st.caption("Add a KPI directly to config/kpi_config.yaml.")

with st.form("add_kpi"):
    col1, col2 = st.columns(2)
    with col1:
        new_id = st.text_input("ID", placeholder="e.g., avg_basket_size")
        new_name = st.text_input("Name", placeholder="e.g., Average Basket Size")
        new_category = st.selectbox("Category", ["Financial", "Customer", "Product", "Operational"])
        new_calc = st.selectbox("Calculation", ["sum", "mean", "count", "count_distinct", "ratio", "custom"])
    with col2:
        new_column = st.text_input("Column", placeholder="e.g., Revenue")
        new_format = st.selectbox("Format", ["currency", "number", "percent", "decimal"])
        new_target = st.number_input("Target (optional)", value=0.0)
        new_direction = st.selectbox("Direction", ["higher_is_better", "lower_is_better"])

    submitted = st.form_submit_button("Add KPI to Config", type="primary")

    if submitted:
        new_id = new_id.strip()
        new_name = new_name.strip()
        new_column = new_column.strip()

        if not new_id or not new_name:
            st.error("ID and Name are required.")
        elif any(k.get("id") == new_id for k in kpis):
            st.error(f"A KPI with id '{new_id}' already exists.")
        elif not new_column and new_calc != "custom":
            st.error("Column is required unless calculation is custom.")
        else:
            new_kpi = {
                "id": new_id,
                "name": new_name,
                "category": new_category,
                "calculation": new_calc,
                "column": new_column,
                "format": new_format,
                "target": new_target if new_target else None,
                "direction": new_direction,
                "enabled": True,
            }

            config.setdefault("kpis", []).append(new_kpi)

            try:
                with open(CONFIG_PATH, "w", encoding="utf-8-sig") as f:
                    yaml.safe_dump(config, f, sort_keys=False, allow_unicode=True)
                _refresh_session_kpis(config)
                st.success(f"Added KPI '{new_name}' to config/kpi_config.yaml")
                st.rerun()
            except Exception as e:
                st.error(f"Failed to update config: {e}")

# Commentary Settings
st.markdown("### Commentary Configuration")
commentary = config.get("commentary", {})
st.json(commentary)

# YAML Preview
st.markdown("### Raw Configuration (YAML)")
st.caption("Edit config/kpi_config.yaml directly to add or modify KPIs. Changes take effect on app restart.")

with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
    yaml_content = f.read()

st.code(yaml_content, language="yaml", line_numbers=True)