"""
Generates Excel (.xlsx) and PDF reports from the processed DataFrame.
"""

import os
from datetime import datetime

import pandas as pd
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph,
    Spacer, HRFlowable,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT


# ------------------------------------------------------------------ #
# Colour helpers                                                       #
# ------------------------------------------------------------------ #

def _score_fill(score: int) -> PatternFill:
    if score >= 80:
        return PatternFill("solid", fgColor="D1FAE5")  # green
    if score >= 50:
        return PatternFill("solid", fgColor="FEF9C3")  # yellow
    return PatternFill("solid", fgColor="FEE2E2")      # red


HEADER_FILL  = PatternFill("solid", fgColor="1E293B")
HEADER_FONT  = Font(color="FFFFFF", bold=True, size=10)
ALT_ROW_FILL = PatternFill("solid", fgColor="F8FAFC")
BORDER       = Border(
    bottom=Side(style="thin", color="E2E8F0"),
    top=Side(style="thin", color="E2E8F0"),
)


# ------------------------------------------------------------------ #
# Excel                                                                #
# ------------------------------------------------------------------ #

EXPORT_COLS = [
    ("rank",          "#",              5),
    ("name",          "Business Name",  30),
    ("email",         "Email",          28),
    ("phone",         "Phone",          18),
    ("website",       "Website",        30),
    ("address",       "Address",        35),
    ("postcode",      "Postcode",       12),
    ("opening_hours", "Opening Hours",  22),
    ("lead_score",    "Score",          8),
]


def generate_excel(df: pd.DataFrame, stats: dict, filepath: str) -> str:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    wb = openpyxl.Workbook()

    # ── Sheet 1: Leads ──────────────────────────────────────────────
    ws = wb.active
    ws.title = "Leads"

    headers = [col[1] for col in EXPORT_COLS]
    col_widths = [col[2] for col in EXPORT_COLS]

    # Header row
    for c, (header, width) in enumerate(zip(headers, col_widths), start=1):
        cell = ws.cell(row=1, column=c, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[get_column_letter(c)].width = width

    ws.row_dimensions[1].height = 20
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(EXPORT_COLS))}1"

    # Data rows
    for r, (_, row) in enumerate(df.iterrows(), start=2):
        score = int(row.get("lead_score", 0))
        fill  = _score_fill(score)

        for c, (col_key, _, _) in enumerate(EXPORT_COLS, start=1):
            val = row.get(col_key, "")
            cell = ws.cell(row=r, column=c, value=val)
            cell.border = BORDER
            cell.alignment = Alignment(vertical="center")

            # Alternate row shading; score-colour the score cell
            if col_key == "lead_score":
                cell.fill = fill
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.font = Font(bold=True)
            elif r % 2 == 0:
                cell.fill = ALT_ROW_FILL

            # Clickable website link
            if col_key == "website" and val and val.startswith("http"):
                cell.hyperlink = val
                cell.font = Font(color="2563EB", underline="single")

            # Clickable email link
            if col_key == "email" and val:
                cell.hyperlink = f"mailto:{val}"
                cell.font = Font(color="059669", underline="single")

    # ── Sheet 2: Summary ────────────────────────────────────────────
    ws2 = wb.create_sheet("Summary")
    ws2.column_dimensions["A"].width = 25
    ws2.column_dimensions["B"].width = 18

    ws2["A1"] = "Lead Summary Report"
    ws2["A1"].font = Font(size=16, bold=True, color="1E293B")
    ws2["A2"] = f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}"
    ws2["A2"].font = Font(color="64748B")

    summary_rows = [
        ("Total businesses found",  stats.get("total", 0)),
        ("With email address",      stats.get("with_email", 0)),
        ("With phone number",       stats.get("with_phone", 0)),
        ("With website",            stats.get("with_website", 0)),
        ("Contactable (any method)", stats.get("contactable", 0)),
        ("Email discovery rate",    f"{stats.get('email_rate_pct', 0)}%"),
        ("Average lead score",      stats.get("avg_score", 0)),
    ]

    for i, (label, value) in enumerate(summary_rows, start=4):
        ws2.cell(row=i, column=1, value=label).font = Font(color="374151")
        val_cell = ws2.cell(row=i, column=2, value=value)
        val_cell.font = Font(bold=True, color="1E293B")
        val_cell.alignment = Alignment(horizontal="center")

    # Score distribution chart
    score_bins = {"0–49": 0, "50–79": 0, "80–100": 0}
    for s in df["lead_score"]:
        if s >= 80:
            score_bins["80–100"] += 1
        elif s >= 50:
            score_bins["50–79"] += 1
        else:
            score_bins["0–49"] += 1

    for i, (label, count) in enumerate(score_bins.items(), start=12):
        ws2.cell(row=i, column=1, value=label)
        ws2.cell(row=i, column=2, value=count)

    chart = BarChart()
    chart.type = "col"
    chart.title = "Score Distribution"
    chart.y_axis.title = "Count"
    chart.x_axis.title = "Score Band"
    chart.shape = 4
    data = Reference(ws2, min_col=2, min_row=12, max_row=14)
    cats = Reference(ws2, min_col=1, min_row=12, max_row=14)
    chart.add_data(data)
    chart.set_categories(cats)
    chart.width = 15
    chart.height = 10
    ws2.add_chart(chart, "D4")

    wb.save(filepath)
    return filepath


# ------------------------------------------------------------------ #
# PDF                                                                  #
# ------------------------------------------------------------------ #

def generate_pdf(df: pd.DataFrame, stats: dict, query: str, location: str, filepath: str) -> str:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "Title2", parent=styles["Heading1"],
        fontSize=20, textColor=colors.HexColor("#1E293B"),
        spaceAfter=4, alignment=TA_LEFT,
    )
    sub_style = ParagraphStyle(
        "Sub", parent=styles["Normal"],
        fontSize=10, textColor=colors.HexColor("#64748B"), spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "Section", parent=styles["Heading2"],
        fontSize=13, textColor=colors.HexColor("#1E293B"),
        spaceBefore=14, spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "Cell", parent=styles["Normal"],
        fontSize=7.5, leading=10, wordWrap="CJK",
    )

    story = []

    # Header
    story.append(Paragraph(f"{query.title()} Leads — {location}", title_style))
    story.append(Paragraph(
        f"Generated {datetime.now().strftime('%d %B %Y at %H:%M')} · Data source: OpenStreetMap + website scraping",
        sub_style,
    ))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0")))
    story.append(Spacer(1, 0.3 * cm))

    # Stats table
    story.append(Paragraph("Summary", section_style))

    stat_data = [
        ["Total Found", "With Email", "With Phone", "Email Rate", "Avg Score"],
        [
            str(stats.get("total", 0)),
            str(stats.get("with_email", 0)),
            str(stats.get("with_phone", 0)),
            f"{stats.get('email_rate_pct', 0)}%",
            str(stats.get("avg_score", 0)),
        ],
    ]

    stat_table = Table(stat_data, colWidths=[3.5 * cm] * 5)
    stat_table.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("TEXTCOLOR",   (0, 0), (-1, 0), colors.white),
        ("FONTSIZE",    (0, 0), (-1, 0), 9),
        ("FONTSIZE",    (0, 1), (-1, 1), 14),
        ("FONTNAME",    (0, 1), (-1, 1), "Helvetica-Bold"),
        ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, 1), [colors.HexColor("#F0FDF4")]),
        ("BOX",         (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("GRID",        (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ("TOPPADDING",  (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(stat_table)
    story.append(Spacer(1, 0.4 * cm))

    # Lead table (top 50)
    story.append(Paragraph("Lead List (top 50)", section_style))

    col_headers = ["#", "Name", "Email", "Phone", "Website", "Address", "Score"]
    col_widths_pdf = [0.8*cm, 4*cm, 5*cm, 3*cm, 4.5*cm, 5.5*cm, 1.5*cm]

    table_data = [col_headers]
    for _, row in df.head(50).iterrows():
        score = int(row.get("lead_score", 0))
        table_data.append([
            str(int(row.get("rank", ""))),
            Paragraph(str(row.get("name", ""))[:40], cell_style),
            Paragraph(str(row.get("email", ""))[:40], cell_style),
            str(row.get("phone", ""))[:18],
            Paragraph(str(row.get("website", ""))[:40], cell_style),
            Paragraph(str(row.get("address", ""))[:45], cell_style),
            str(score),
        ])

    lead_table = Table(table_data, colWidths=col_widths_pdf, repeatRows=1)

    ts = [
        ("BACKGROUND",   (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("TEXTCOLOR",    (0, 0), (-1, 0), colors.white),
        ("FONTNAME",     (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, 0), 8),
        ("ALIGN",        (0, 0), (-1, -1), "LEFT"),
        ("ALIGN",        (0, 0), (0, -1), "CENTER"),
        ("ALIGN",        (-1, 0), (-1, -1), "CENTER"),
        ("FONTSIZE",     (0, 1), (-1, -1), 7),
        ("VALIGN",       (0, 0), (-1, -1), "TOP"),
        ("GRID",         (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
        ("TOPPADDING",   (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]

    # Colour score column
    for i, (_, row) in enumerate(df.head(50).iterrows(), start=1):
        score = int(row.get("lead_score", 0))
        if score >= 80:
            bg = colors.HexColor("#D1FAE5")
        elif score >= 50:
            bg = colors.HexColor("#FEF9C3")
        else:
            bg = colors.HexColor("#FEE2E2")
        ts.append(("BACKGROUND", (-1, i), (-1, i), bg))

        # Highlight rows with email
        if row.get("email"):
            ts.append(("TEXTCOLOR", (2, i), (2, i), colors.HexColor("#059669")))

    lead_table.setStyle(TableStyle(ts))
    story.append(lead_table)

    # Footer
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#E2E8F0")))
    story.append(Paragraph(
        "Data sourced from OpenStreetMap (© contributors, ODbL) + public business websites. "
        "For personal/business use only.",
        ParagraphStyle("Footer", parent=styles["Normal"], fontSize=6.5,
                       textColor=colors.HexColor("#94A3B8"), alignment=TA_CENTER, spaceBefore=4),
    ))

    doc.build(story)
    return filepath
