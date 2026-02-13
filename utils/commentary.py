"""
Commentary Engine - auto-generates MBR narrative from KPI results.
Uses templates from the KPI config plus smart delta interpretation.
"""

import pandas as pd

from .kpi_engine import load_config, format_value


def _format_display_date(value) -> str:
    """Format dates as MM/DD/YYYY for display."""
    if value is None:
        return "N/A"
    text = str(value).strip()
    try:
        if len(text) == 7 and text[4] == "-":
            return pd.Period(text, freq="M").to_timestamp(how="end").strftime("%m/%d/%Y")
        return pd.to_datetime(value).strftime("%m/%d/%Y")
    except Exception:
        return text


def generate_commentary(kpi_row: dict, config: dict = None) -> str:
    """
    Generate a commentary string for a single KPI result row.

    kpi_row should contain: kpi_id, value, target, delta, delta_pct,
                            target_status, trend, format, decimals, direction
    """
    if config is None:
        config = load_config()

    commentary_settings = config.get("commentary", {})
    kpi_defs = {k["id"]: k for k in config.get("kpis", [])}
    kpi_def = kpi_defs.get(kpi_row.get("kpi_id"), {})

    template = kpi_def.get("commentary_template", "{kpi_name}: {value}")

    # Format values
    fmt = kpi_row.get("format", "number")
    decimals = kpi_row.get("decimals")
    value_str = format_value(kpi_row.get("value", 0), fmt, decimals)
    target_str = format_value(kpi_row.get("target", 0), fmt, decimals) if kpi_row.get("target") else "N/A"

    delta_pct = kpi_row.get("delta_pct", 0)
    if delta_pct is None:
        delta_pct = 0

    delta_str = f"{abs(delta_pct) * 100:.1f}%"
    if delta_pct > 0:
        delta_pct_str = f"up {delta_str}"
    elif delta_pct < 0:
        delta_pct_str = f"down {delta_str}"
    else:
        delta_pct_str = "flat"

    # Status commentary
    status = kpi_row.get("target_status", "no_target")
    trend = kpi_row.get("trend", "stable")

    if status == "met":
        status_text = commentary_settings.get("target_met_text", "Target achieved.").format(
            target=target_str
        )
    elif status == "missed":
        gap = abs(kpi_row.get("value", 0) - kpi_row.get("target", 0))
        gap_str = format_value(gap, fmt, decimals)
        status_text = commentary_settings.get("target_missed_text", "Below target.").format(
            target=target_str, gap=gap_str
        )
    else:
        status_text = ""

    if trend == "improving":
        trend_text = commentary_settings.get("improving_text", "Trending positively.")
    elif trend == "declining":
        trend_text = commentary_settings.get("declining_text", "Requires attention.")
    else:
        trend_text = commentary_settings.get("stable_text", "Stable within expected range.")

    # Fill template
    try:
        text = template.format(
            value=value_str,
            target=target_str,
            delta=format_value(abs(kpi_row.get("delta", 0)), fmt, decimals),
            delta_pct=delta_pct_str,
            status=status,
            status_commentary=status_text,
            trend_commentary=trend_text,
            kpi_name=kpi_row.get("kpi_name", ""),
        )
    except (KeyError, IndexError):
        text = f"{kpi_row.get('kpi_name', '')}: {value_str} ({delta_pct_str} vs prior)"

    return text.strip()


def generate_executive_summary(kpi_results_df, config: dict = None) -> str:
    """
    Generate a multi-paragraph executive summary from all KPI results
    for the latest period.
    """
    if config is None:
        config = load_config()

    if kpi_results_df.empty:
        return "No data available for the selected period."

    # Get latest period
    latest = kpi_results_df["period"].max()
    latest_display = _format_display_date(latest)
    latest_df = kpi_results_df[kpi_results_df["period"] == latest]

    # Categorize
    highlights = latest_df[latest_df["trend"] == "improving"].sort_values("delta_pct", ascending=False)
    concerns = latest_df[latest_df["trend"] == "declining"].sort_values("delta_pct")
    targets_met = latest_df[latest_df["target_status"] == "met"]

    sections = []

    # Overview
    total_kpis = len(latest_df)
    met_count = len(targets_met)
    sections.append(
        f"For the period ending {latest_display}, {met_count} of {total_kpis} tracked KPIs "
        f"met or exceeded their targets."
    )

    # Highlights
    if len(highlights) > 0:
        top = highlights.head(3)
        highlight_items = []
        for _, row in top.iterrows():
            v = format_value(row["value"], row["format"], row.get("decimals"))
            d = f"{abs(row['delta_pct']) * 100:.1f}%" if row["delta_pct"] else ""
            highlight_items.append(f"{row['kpi_name']} ({v}, up {d})")
        sections.append("Key highlights: " + ", ".join(highlight_items) + ".")

    # Concerns
    if len(concerns) > 0:
        top_c = concerns.head(3)
        concern_items = []
        for _, row in top_c.iterrows():
            v = format_value(row["value"], row["format"], row.get("decimals"))
            d = f"{abs(row['delta_pct']) * 100:.1f}%" if row["delta_pct"] else ""
            concern_items.append(f"{row['kpi_name']} ({v}, down {d})")
        sections.append("Areas requiring attention: " + ", ".join(concern_items) + ".")

    return "\n\n".join(sections)


def generate_category_commentary(kpi_results_df, category: str, config: dict = None) -> str:
    """Generate commentary for a specific KPI category."""
    if config is None:
        config = load_config()

    latest = kpi_results_df["period"].max()
    cat_df = kpi_results_df[
        (kpi_results_df["period"] == latest) & (kpi_results_df["category"] == category)
    ]

    if cat_df.empty:
        return f"No {category} KPIs to report."

    lines = []
    for _, row in cat_df.iterrows():
        lines.append(generate_commentary(row.to_dict(), config))

    return "\n\n".join(lines)
