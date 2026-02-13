"""
KPI Computation Engine â€” ref-table-driven KPI calculation.

Reads KPI definitions from YAML config and computes each metric
against the provided DataFrame. No code changes needed for new KPIs.
"""

import yaml
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional

CONFIG_PATH = Path(__file__).parent.parent / "config" / "kpi_config.yaml"


def load_config(config_path: str = None) -> dict:
    """Load KPI configuration from YAML."""
    path = Path(config_path) if config_path else CONFIG_PATH
    with open(path, "r", encoding="utf-8-sig") as f:
        return yaml.safe_load(f)


def get_enabled_kpis(config: dict) -> list[dict]:
    """Return only enabled KPI definitions."""
    return [k for k in config.get("kpis", []) if k.get("enabled", True)]


def compute_kpi(kpi_def: dict, df: pd.DataFrame, all_kpi_results: dict = None) -> float:
    """
    Compute a single KPI value from its definition against the DataFrame.

    Supports: sum, mean, count, count_distinct, ratio, custom.
    """
    calc = kpi_def["calculation"]
    col = kpi_def.get("column")

    # Apply filters
    filtered = _apply_filters(df, kpi_def.get("filter"))

    if calc == "sum":
        return filtered[col].sum()

    elif calc == "mean":
        return filtered[col].mean()

    elif calc == "count":
        return len(filtered)

    elif calc == "count_distinct":
        return filtered[col].nunique()

    elif calc == "ratio":
        # Ratio KPIs reference other computed KPIs or compute inline
        numerator_key = kpi_def["column"]
        denominator_key = kpi_def["denominator"]

        num = _resolve_value(numerator_key, filtered, all_kpi_results)
        den = _resolve_value(denominator_key, filtered, all_kpi_results)

        if den == 0:
            return 0.0
        return num / den

    elif calc == "custom":
        custom_id = kpi_def.get("custom_id")
        return _compute_custom(custom_id, filtered, df)

    return 0.0


def compute_all_kpis(df: pd.DataFrame, config: dict = None,
                     period_col: str = "MonthLabel") -> pd.DataFrame:
    """
    Compute all enabled KPIs, optionally grouped by period.

    Returns a DataFrame with columns: [period, kpi_id, kpi_name, category, value, target, format].
    """
    if config is None:
        config = load_config()

    kpis = get_enabled_kpis(config)

    if period_col and period_col in df.columns:
        periods = sorted(df[period_col].unique())
    else:
        periods = ["all"]

    records = []
    for period in periods:
        if period == "all":
            period_df = df
        else:
            period_df = df[df[period_col] == period]

        # Compute in order (some KPIs depend on others via ratio)
        period_results = {}
        for kpi_def in kpis:
            value = compute_kpi(kpi_def, period_df, period_results)
            period_results[kpi_def["id"]] = value

            records.append({
                "period": str(period),
                "kpi_id": kpi_def["id"],
                "kpi_name": kpi_def["name"],
                "category": kpi_def.get("category", "Other"),
                "value": value,
                "target": kpi_def.get("target"),
                "format": kpi_def.get("format", "number"),
                "decimals": kpi_def.get("decimals"),
                "direction": kpi_def.get("direction", "higher_is_better"),
            })

    return pd.DataFrame(records)


def compute_period_comparison(kpi_results: pd.DataFrame) -> pd.DataFrame:
    """
    Add period-over-period deltas to KPI results.
    Returns the same DataFrame with delta, delta_pct, and status columns added.
    """
    df = kpi_results.copy().sort_values(["kpi_id", "period"])

    df["prev_value"] = df.groupby("kpi_id")["value"].shift(1)
    df["delta"] = df["value"] - df["prev_value"]
    df["delta_pct"] = np.where(
        df["prev_value"] != 0,
        df["delta"] / df["prev_value"].abs(),
        0.0
    )

    # Status vs target
    def _status(row):
        if row["target"] is None:
            return "no_target"
        if row["direction"] == "higher_is_better":
            return "met" if row["value"] >= row["target"] else "missed"
        else:
            return "met" if row["value"] <= row["target"] else "missed"

    df["target_status"] = df.apply(_status, axis=1)

    # Trend status
    def _trend(row):
        if pd.isna(row["delta_pct"]):
            return "stable"
        if row["direction"] == "higher_is_better":
            if row["delta_pct"] > 0.05:
                return "improving"
            elif row["delta_pct"] < -0.05:
                return "declining"
        else:
            if row["delta_pct"] < -0.05:
                return "improving"
            elif row["delta_pct"] > 0.05:
                return "declining"
        return "stable"

    df["trend"] = df.apply(_trend, axis=1)

    return df


def _safe_decimals(decimals, default: int) -> int:
    """Normalize decimal precision from config into a safe integer."""
    if decimals is None or pd.isna(decimals):
        return default
    try:
        d = int(float(decimals))
    except (TypeError, ValueError):
        return default
    return max(d, 0)


def format_value(value: float, fmt: str = "number", decimals: int = None) -> str:
    """Format a KPI value for display."""
    if pd.isna(value) or value is None:
        return "N/A"

    currency_symbol = "$"

    if fmt == "currency":
        d = _safe_decimals(decimals, 0)
        if abs(value) >= 1_000_000:
            return f"{currency_symbol}{value / 1_000_000:,.{d}f}M"
        elif abs(value) >= 1_000:
            return f"{currency_symbol}{value / 1_000:,.{d}f}K"
        return f"{currency_symbol}{value:,.{max(d, 2)}f}"

    elif fmt == "percent":
        d = _safe_decimals(decimals, 1)
        return f"{value * 100 if value < 1 else value:.{d}f}%"

    elif fmt == "decimal":
        d = _safe_decimals(decimals, 2)
        return f"{value:,.{d}f}"

    else:  # number
        if abs(value) >= 1_000_000:
            return f"{value / 1_000_000:,.1f}M"
        elif abs(value) >= 1_000:
            return f"{value / 1_000:,.1f}K"
        return f"{value:,.0f}"


#INTERNAL HELPERS

def _apply_filters(df: pd.DataFrame, filters: Optional[dict]) -> pd.DataFrame:
    """Apply filter dict to DataFrame."""
    if not filters:
        return df
    mask = pd.Series(True, index=df.index)
    for col, val in filters.items():
        if col in df.columns:
            mask &= df[col] == val
    return df[mask]


def _resolve_value(key: str, df: pd.DataFrame, all_results: dict = None) -> float:
    """Resolve a value either from prior KPI results or compute inline."""
    # Check if it references a previously computed KPI
    if all_results and key in all_results:
        return all_results[key]

    # Inline computations for ratio denominators
    inline_map = {
        "total_revenue": lambda d: d[~d["is_cancellation"]]["Revenue"].sum(),
        "unique_customers": lambda d: d["Customer ID"].nunique() if "Customer ID" in d.columns else 1,
        "total_orders": lambda d: d[~d["is_cancellation"]]["Invoice"].nunique(),
        "total_invoice_count": lambda d: d["Invoice"].nunique(),
        "cancellation_count": lambda d: d[d["is_cancellation"]]["Invoice"].nunique(),
        "total_quantity": lambda d: d[~d["is_cancellation"]]["Quantity"].sum(),
    }

    if key in inline_map:
        return inline_map[key](df)

    # Fallback: try as column sum
    if key in df.columns:
        return df[key].sum()

    return 0.0


def _compute_custom(custom_id: str, period_df: pd.DataFrame, full_df: pd.DataFrame) -> float:
    """Compute custom KPIs that don't fit standard patterns."""
    if custom_id == "new_customers":
        if "Customer ID" not in period_df.columns:
            return 0
        period_customers = set(period_df["Customer ID"].dropna().unique())
        # Get customers who appeared before this period
        if "InvoiceDate" in period_df.columns and len(period_df) > 0:
            period_start = period_df["InvoiceDate"].min()
            prior = full_df[full_df["InvoiceDate"] < period_start]
            prior_customers = set(prior["Customer ID"].dropna().unique())
            return len(period_customers - prior_customers)
        return len(period_customers)

    return 0.0



