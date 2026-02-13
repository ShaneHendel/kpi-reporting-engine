"""
Export engine — generates PDF and PPTX reports from KPI results.
"""

import io
import tempfile
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np

from .kpi_engine import format_value
from .commentary import generate_executive_summary, generate_category_commentary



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
def generate_pdf_report(kpi_results: pd.DataFrame, config: dict,
                        title: str = "Monthly Business Review") -> bytes:
    """
    Generate a professional PDF report using ReportLab.
    Returns PDF bytes.
    """
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        PageBreak, HRFlowable
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=letter,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    styles.add(ParagraphStyle(
        "ReportTitle", parent=styles["Title"],
        fontSize=28, leading=34, textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        "ReportSubtitle", parent=styles["Normal"],
        fontSize=12, textColor=colors.HexColor("#64748b"),
        spaceAfter=24,
    ))
    styles.add(ParagraphStyle(
        "SectionHeader", parent=styles["Heading2"],
        fontSize=16, textColor=colors.HexColor("#0f172a"),
        spaceBefore=18, spaceAfter=10,
        borderColor=colors.HexColor("#e2e8f0"),
        borderWidth=1, borderPadding=4,
    ))
    styles.add(ParagraphStyle(
        "Commentary", parent=styles["Normal"],
        fontSize=10, leading=14, textColor=colors.HexColor("#334155"),
        spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        "FooterText", parent=styles["Normal"],
        fontSize=8, textColor=colors.HexColor("#94a3b8"),
    ))

    story = []

    # --- Title Page ---
    story.append(Spacer(1, 2 * inch))
    story.append(Paragraph(title, styles["ReportTitle"]))

    latest = kpi_results["period"].max()
    latest_display = _format_display_date(latest)
    story.append(Paragraph(
        f"Period: {latest_display} | Generated: {datetime.now().strftime('%m/%d/%Y')}",
        styles["ReportSubtitle"]
    ))

    story.append(Spacer(1, 0.5 * inch))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#0f172a")))
    story.append(Spacer(1, 0.3 * inch))

    # Executive summary
    summary = generate_executive_summary(kpi_results, config)
    story.append(Paragraph("Executive Summary", styles["SectionHeader"]))
    for para in summary.split("\n\n"):
        story.append(Paragraph(para, styles["Commentary"]))

    story.append(PageBreak())

    # --- KPI Tables by Category ---
    categories = kpi_results["category"].unique()
    latest_df = kpi_results[kpi_results["period"] == latest]

    for cat in categories:
        cat_df = latest_df[latest_df["category"] == cat]
        if cat_df.empty:
            continue

        story.append(Paragraph(f"{cat} KPIs", styles["SectionHeader"]))

        # Commentary
        commentary = generate_category_commentary(kpi_results, cat, config)
        for line in commentary.split("\n\n"):
            story.append(Paragraph(line, styles["Commentary"]))

        story.append(Spacer(1, 10))

        # Table
        header = ["KPI", "Value", "Target", "vs Prior", "Status"]
        table_data = [header]

        for _, row in cat_df.iterrows():
            formatted_val = format_value(row["value"], row["format"], row.get("decimals"))
            formatted_target = format_value(row["target"], row["format"], row.get("decimals")) if row.get("target") else "—"

            delta_pct = row.get("delta_pct", 0)
            if delta_pct and not pd.isna(delta_pct):
                delta_str = f"{'▲' if delta_pct > 0 else '▼'} {abs(delta_pct) * 100:.1f}%"
            else:
                delta_str = "—"

            status = row.get("target_status", "")
            status_str = "✓ Met" if status == "met" else "✗ Missed" if status == "missed" else "—"

            table_data.append([row["kpi_name"], formatted_val, formatted_target, delta_str, status_str])

        table = Table(table_data, colWidths=[2.2 * inch, 1.3 * inch, 1.3 * inch, 1.1 * inch, 1.0 * inch])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("FONTSIZE", (0, 1), (-1, -1), 9),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("ALIGN", (0, 0), (0, -1), "LEFT"),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ]))

        story.append(table)
        story.append(Spacer(1, 20))

    # Footer
    story.append(Spacer(1, 0.5 * inch))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    story.append(Paragraph(
        f"Generated by Automated KPI Reporting Engine | Shane Hendel | {datetime.now().strftime('%m/%d/%Y %H:%M')}",
        styles["FooterText"]
    ))

    doc.build(story)
    return buffer.getvalue()


def generate_pptx_report(kpi_results: pd.DataFrame, config: dict,
                         title: str = "Monthly Business Review") -> bytes:
    """
    Generate a PPTX slide deck from KPI results using python-pptx.
    Returns PPTX bytes.
    """
    from pptx import Presentation
    from pptx.util import Inches, Pt, Emu
    from pptx.enum.text import PP_ALIGN
    from pptx.dml.color import RGBColor

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    DARK = RGBColor(0x0f, 0x17, 0x2a)
    WHITE = RGBColor(0xff, 0xff, 0xff)
    MUTED = RGBColor(0x64, 0x74, 0x8b)
    ACCENT = RGBColor(0x24, 0x5e, 0x8a)
    BG_LIGHT = RGBColor(0xf8, 0xfa, 0xfc)
    GREEN = RGBColor(0x10, 0xb9, 0x81)
    RED = RGBColor(0xef, 0x44, 0x44)

    blank_layout = prs.slide_layouts[6]  # blank

    latest = kpi_results["period"].max()
    latest_display = _format_display_date(latest)
    latest_df = kpi_results[kpi_results["period"] == latest]

    # --- Slide 1: Title ---
    slide = prs.slides.add_slide(blank_layout)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = DARK

    tf = slide.shapes.add_textbox(Inches(1), Inches(2.2), Inches(11), Inches(1.5)).text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(44)
    p.font.color.rgb = WHITE
    p.font.bold = True

    tf2 = slide.shapes.add_textbox(Inches(1), Inches(3.8), Inches(8), Inches(0.6)).text_frame
    p2 = tf2.paragraphs[0]
    p2.text = f"Period: {latest_display}  |  Generated: {datetime.now().strftime('%m/%d/%Y')}"
    p2.font.size = Pt(16)
    p2.font.color.rgb = MUTED

    # Footer
    tf3 = slide.shapes.add_textbox(Inches(1), Inches(6.5), Inches(8), Inches(0.4)).text_frame
    p3 = tf3.paragraphs[0]
    p3.text = "Automated KPI Reporting Engine · Shane Hendel"
    p3.font.size = Pt(11)
    p3.font.color.rgb = MUTED

    # --- Slide 2: Executive Summary ---
    slide2 = prs.slides.add_slide(blank_layout)
    slide2.background.fill.solid()
    slide2.background.fill.fore_color.rgb = WHITE

    tf = slide2.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11), Inches(0.8)).text_frame
    p = tf.paragraphs[0]
    p.text = "Executive Summary"
    p.font.size = Pt(32)
    p.font.color.rgb = DARK
    p.font.bold = True

    summary = generate_executive_summary(kpi_results, config)
    tf_body = slide2.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(11), Inches(4)).text_frame
    tf_body.word_wrap = True
    for i, para in enumerate(summary.split("\n\n")):
        if i == 0:
            p = tf_body.paragraphs[0]
        else:
            p = tf_body.add_paragraph()
        p.text = para
        p.font.size = Pt(14)
        p.font.color.rgb = RGBColor(0x33, 0x41, 0x55)
        p.space_after = Pt(12)

    # --- Slide 3+: KPI Cards per Category ---
    categories = latest_df["category"].unique()

    for cat in categories:
        cat_df = latest_df[latest_df["category"] == cat]
        if cat_df.empty:
            continue

        slide_cat = prs.slides.add_slide(blank_layout)
        slide_cat.background.fill.solid()
        slide_cat.background.fill.fore_color.rgb = BG_LIGHT

        # Category title
        tf = slide_cat.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(8), Inches(0.7)).text_frame
        p = tf.paragraphs[0]
        p.text = f"{cat} KPIs"
        p.font.size = Pt(28)
        p.font.color.rgb = DARK
        p.font.bold = True

        # KPI cards in grid
        cols = min(4, len(cat_df))
        card_w = 2.8
        card_h = 1.6
        start_x = 0.8
        start_y = 1.4
        gap = 0.2

        for idx, (_, row) in enumerate(cat_df.iterrows()):
            col_idx = idx % cols
            row_idx = idx // cols
            x = start_x + col_idx * (card_w + gap)
            y = start_y + row_idx * (card_h + gap)

            # Card background
            shape = slide_cat.shapes.add_shape(
                1, Inches(x), Inches(y), Inches(card_w), Inches(card_h)  # 1 = rectangle
            )
            shape.fill.solid()
            shape.fill.fore_color.rgb = WHITE
            shape.line.color.rgb = RGBColor(0xe2, 0xe8, 0xf0)
            shape.line.width = Pt(1)

            # KPI name
            tf_name = slide_cat.shapes.add_textbox(
                Inches(x + 0.15), Inches(y + 0.12), Inches(card_w - 0.3), Inches(0.35)
            ).text_frame
            p = tf_name.paragraphs[0]
            p.text = row["kpi_name"]
            p.font.size = Pt(10)
            p.font.color.rgb = MUTED

            # KPI value
            tf_val = slide_cat.shapes.add_textbox(
                Inches(x + 0.15), Inches(y + 0.45), Inches(card_w - 0.3), Inches(0.6)
            ).text_frame
            p = tf_val.paragraphs[0]
            p.text = format_value(row["value"], row["format"], row.get("decimals"))
            p.font.size = Pt(26)
            p.font.color.rgb = DARK
            p.font.bold = True

            # Delta
            delta_pct = row.get("delta_pct", 0)
            if delta_pct and not pd.isna(delta_pct):
                tf_delta = slide_cat.shapes.add_textbox(
                    Inches(x + 0.15), Inches(y + 1.1), Inches(card_w - 0.3), Inches(0.3)
                ).text_frame
                p = tf_delta.paragraphs[0]
                arrow = "▲" if delta_pct > 0 else "▼"
                p.text = f"{arrow} {abs(delta_pct) * 100:.1f}% vs prior"
                p.font.size = Pt(9)
                p.font.color.rgb = GREEN if delta_pct > 0 else RED

    # Save to bytes
    buffer = io.BytesIO()
    prs.save(buffer)
    return buffer.getvalue()
