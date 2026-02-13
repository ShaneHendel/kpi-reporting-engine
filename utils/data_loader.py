"""
Data ingestion, validation, and synthetic data generation.
Handles Online Retail II dataset (CSV/Excel) with fallback to synthetic data.
"""

import pandas as pd
import numpy as np
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"

# Online Retail II column mappings (handle both versions)
COLUMN_MAP = {
    "InvoiceNo": "Invoice",
    "InvoiceDate": "InvoiceDate",
    "StockCode": "StockCode",
    "Description": "Description",
    "Quantity": "Quantity",
    "UnitPrice": "Price",
    "Price": "Price",
    "CustomerID": "Customer ID",
    "Customer ID": "Customer ID",
    "Country": "Country",
}


def load_retail_data(filepath: str = None) -> pd.DataFrame:
    """
    Load and clean Online Retail II data.
    Accepts CSV or Excel. Normalizes column names.
    """
    if filepath is None:
        # Auto-detect files in data/
        for pattern in ["*.csv", "*.xlsx", "*.xls"]:
            files = list(DATA_DIR.glob(pattern))
            if files:
                filepath = str(files[0])
                break

    if filepath is None:
        raise FileNotFoundError("No data file found in data/ directory.")

    fp = Path(filepath)
    print(f"Loading {fp.name}...")

    if fp.suffix in [".xlsx", ".xls"]:
        df = pd.read_excel(filepath, engine="openpyxl")
    else:
        # Try common encodings
        for enc in ["utf-8", "latin-1", "cp1252"]:
            try:
                df = pd.read_csv(filepath, encoding=enc)
                break
            except (UnicodeDecodeError, pd.errors.ParserError):
                continue

    # Normalize columns
    rename = {}
    for old, new in COLUMN_MAP.items():
        if old in df.columns and old != new:
            rename[old] = new
    df = df.rename(columns=rename)

    # Validate required columns
    required = ["Invoice", "Quantity", "Price", "InvoiceDate"]
    available = [c for c in required if c in df.columns]
    if len(available) < 3:
        raise ValueError(
            f"Dataset missing key columns. Found: {list(df.columns)[:10]}... "
            f"Expected: {required}"
        )

    # Parse dates
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    df = df.dropna(subset=["InvoiceDate"])

    # Clean
    df["Invoice"] = df["Invoice"].astype(str).str.strip()
    df["is_cancellation"] = df["Invoice"].str.startswith("C")
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce").fillna(0)
    df["Price"] = pd.to_numeric(df["Price"], errors="coerce").fillna(0)
    df["Revenue"] = df["Quantity"] * df["Price"]

    # Derived time columns
    df["Year"] = df["InvoiceDate"].dt.year
    df["Month"] = df["InvoiceDate"].dt.month
    df["YearMonth"] = df["InvoiceDate"].dt.to_period("M")
    df["MonthLabel"] = df["InvoiceDate"].dt.strftime("%Y-%m")
    df["DayOfWeek"] = df["InvoiceDate"].dt.day_name()
    df["Hour"] = df["InvoiceDate"].dt.hour

    # Order-level total
    order_totals = (
        df[~df["is_cancellation"]]
        .groupby("Invoice")["Revenue"]
        .sum()
        .reset_index()
        .rename(columns={"Revenue": "OrderTotal"})
    )
    df = df.merge(order_totals, on="Invoice", how="left")

    # Customer ID cleanup
    if "Customer ID" in df.columns:
        df["Customer ID"] = df["Customer ID"].astype(str).replace("nan", None)

    print(f"Loaded {len(df):,} rows | {df['Invoice'].nunique():,} invoices | "
          f"{df['InvoiceDate'].min().date()} to {df['InvoiceDate'].max().date()}")

    return df


def generate_synthetic_data(n_rows: int = 200_000) -> pd.DataFrame:
    """Generate synthetic retail data matching Online Retail II schema."""
    rng = np.random.default_rng(42)

    countries = (
        ["United Kingdom"] * 80 + ["Germany"] * 4 + ["France"] * 4
        + ["Spain"] * 2 + ["Netherlands"] * 2 + ["Belgium"] * 1
        + ["Switzerland"] * 1 + ["Portugal"] * 1 + ["Italy"] * 1
        + ["Sweden"] * 1 + ["Norway"] * 1 + ["Australia"] * 1 + ["Japan"] * 1
    )

    categories = [
        ("HOME DECOR", 1.50, 35.00),
        ("KITCHENWARE", 0.80, 15.00),
        ("GIFTS", 0.50, 25.00),
        ("STATIONERY", 0.30, 8.00),
        ("SEASONAL", 1.00, 20.00),
        ("GARDEN", 2.00, 30.00),
        ("TOYS", 0.75, 12.00),
        ("LIGHTING", 3.00, 45.00),
    ]

    n_customers = 4500
    n_products = 3800
    n_invoices = n_rows // 5

    # Generate dates across 2 years with seasonality
    base = pd.Timestamp("2009-12-01")
    days = rng.integers(0, 730, size=n_invoices)
    hours = rng.normal(12, 3, size=n_invoices).clip(8, 20).astype(int)
    invoice_dates = [base + pd.Timedelta(days=int(d), hours=int(h)) for d, h in zip(days, hours)]

    # Build invoices
    rows = []
    cancel_rate = 0.02
    for i in range(n_invoices):
        is_cancel = rng.random() < cancel_rate
        inv_num = f"C{550000 + i}" if is_cancel else str(550000 + i)
        n_items = rng.integers(1, 12)
        customer = str(12000 + rng.integers(0, n_customers))
        country = rng.choice(countries)

        for _ in range(n_items):
            cat_name, price_lo, price_hi = categories[rng.integers(0, len(categories))]
            stock = f"{rng.integers(10000, 99999)}"
            desc = f"{cat_name} ITEM {stock}"
            qty = rng.integers(1, 25) * (-1 if is_cancel else 1)
            price = round(rng.uniform(price_lo, price_hi), 2)

            rows.append({
                "Invoice": inv_num,
                "StockCode": stock,
                "Description": desc,
                "Quantity": qty,
                "InvoiceDate": invoice_dates[i],
                "Price": price,
                "Customer ID": customer,
                "Country": country,
            })

    df = pd.DataFrame(rows)

    # Add derived columns
    df["is_cancellation"] = df["Invoice"].str.startswith("C")
    df["Revenue"] = df["Quantity"] * df["Price"]
    df["Year"] = df["InvoiceDate"].dt.year
    df["Month"] = df["InvoiceDate"].dt.month
    df["YearMonth"] = df["InvoiceDate"].dt.to_period("M")
    df["MonthLabel"] = df["InvoiceDate"].dt.strftime("%Y-%m")
    df["DayOfWeek"] = df["InvoiceDate"].dt.day_name()
    df["Hour"] = df["InvoiceDate"].dt.hour

    order_totals = (
        df[~df["is_cancellation"]]
        .groupby("Invoice")["Revenue"]
        .sum()
        .reset_index()
        .rename(columns={"Revenue": "OrderTotal"})
    )
    df = df.merge(order_totals, on="Invoice", how="left")

    print(f"Generated {len(df):,} synthetic rows | {df['Invoice'].nunique():,} invoices")
    return df


def load_data(filepath: str = None, use_synthetic: bool = False) -> pd.DataFrame:
    """Main entry: load real data or fall back to synthetic."""
    if use_synthetic:
        return generate_synthetic_data()
    try:
        return load_retail_data(filepath)
    except FileNotFoundError:
        print("No data file found — generating synthetic retail data for demo.")
        return generate_synthetic_data()
