# 📊 Automated KPI Reporting Engine

A Streamlit application that ingests raw retail transaction data, computes KPIs dynamically via a configurable reference table, and generates polished Monthly Business Review deliverables — interactive charts, auto-generated commentary, and exportable PDF/PPT reports.

## Business Context

Operations and analytics teams waste 10–20+ hours per month manually gathering KPIs, building slide decks, and formatting reports. This project automates the entire pipeline:

1. **Ingest** raw transactional data (CSV/Excel)
2. **Compute** KPIs dynamically from a configurable reference table — add, remove, or modify KPIs without code changes
3. **Visualize** trends, comparisons, and breakdowns in an interactive dashboard
4. **Generate** commentary templates with AI-ready insights
5. **Export** polished PDF and PPT reports for executive review

The ref-table-driven approach means the same engine works for any operational dataset — swap the config, not the code.

## Architecture

```
┌────────────────┐     ┌───────────────────┐     ┌──────────────────┐
│  Raw Data      │────▶│  KPI Config       │────▶│  KPI Computation │
│  (CSV/Excel)   │     │  (ref table YAML) │     │  Engine          │
└────────────────┘     └───────────────────┘     └────────┬─────────┘
                                                          │
                       ┌───────────────────┐              │
                       │  Streamlit App    │◀─────────────┘
                       │  • Dashboard      │
                       │  • MBR Generator  │──▶ PDF / PPT
                       │  • KPI Explorer   │
                       │  • Config Editor  │
                       └───────────────────┘
```

## Project Structure

```
kpi-reporting-engine/
├── app.py                        # Main Streamlit dashboard
├── pages/
│   ├── 1_KPI_Dashboard.py        # Interactive KPI visualizations
│   ├── 2_Monthly_Business_Review.py  # MBR generator with exports
│   ├── 3_KPI_Explorer.py         # Deep-dive into individual KPIs
│   └── 4_Config_Editor.py        # Edit KPI reference table live
├── config/
│   └── kpi_config.yaml           # KPI reference table (the heart of the engine)
├── utils/
│   ├── data_loader.py            # Data ingestion & validation
│   ├── kpi_engine.py             # KPI computation from ref table
│   ├── commentary.py             # Auto-generated insight templates
│   └── export.py                 # PDF and PPT generation
├── data/
│   └── (place Kaggle CSV here)
├── requirements.txt
└── README.md
```

## Quick Start

```bash
pip install -r requirements.txt



streamlit run app.py
```

## KPI Reference Table

The engine is driven by `config/kpi_config.yaml`. Each KPI is defined declaratively:

```yaml
- id: revenue
  name: Total Revenue
  category: Financial
  calculation: sum
  column: Revenue
  format: currency
  target: 750000
  direction: higher_is_better
  commentary_template: "Revenue was {value}, {delta_pct} vs prior period."
```

Add new KPIs by adding entries to the YAML — no code changes needed.

## Dataset

Uses the [Online Retail II](https://www.kaggle.com/datasets/tunguz/online-retail-ii) dataset from UCI ML Repository.

| Column | Description |
|--------|-------------|
| Invoice | 6-digit invoice number (C prefix = cancellation) |
| StockCode | 5-digit product code |
| Description | Product name |
| Quantity | Units per transaction |
| InvoiceDate | Transaction timestamp |
| Price | Unit price in GBP |
| Customer ID | 5-digit customer identifier |
| Country | Customer country |

## Features

- **Configurable KPI engine** — YAML-driven, no code changes for new metrics
- **Interactive dashboard** — Plotly charts with drill-down by country, product, time
- **MBR generator** — One-click monthly business review with charts and commentary
- **PDF export** — Professional report with ReportLab
- **PPT export** — Slide deck via PptxGenJS
- **Synthetic data fallback** — Works without Kaggle data for demos
- **Commentary engine** — Template-based insights with delta calculations

## Tech Stack

- **App**: Streamlit
- **Data**: pandas, numpy
- **Visualization**: Plotly
- **Export**: ReportLab (PDF), python-pptx (PPT)
- **Config**: PyYAML

## Author

Shane Hendel — [LinkedIn](https://www.linkedin.com/in/shanehendel)
