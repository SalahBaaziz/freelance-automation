# reporter.py
import os
import pandas as pd
from datetime import datetime
from pathlib import Path
import logging

from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)

log = logging.getLogger(__name__)

DARK   = "1a1a2e"
LIGHT  = "457b9d"
BG     = "f5f7fa"


def _apply_header_style(ws, row, cols):
    fill = PatternFill("solid", fgColor=DARK)
    font = Font(bold=True, color="FFFFFF", size=10)
    for col_idx in range(1, len(cols) + 1):
        cell = ws.cell(row=row, column=col_idx)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _score_colour(score):
    if score >= 80: return "d4edda"
    if score >= 50: return "fff3cd"
    return "f8d7da"


def generate_excel(df, stats, output_path, business_type, location):
    wb = Workbook()
    ws = wb.active
    ws.title = "Leads"

    display_cols = ["rank", "name", "phone", "email", "website",
                    "address", "opening_hours", "lead_score", "contactable"]
    display_cols = [c for c in display_cols if c in df.columns]
    headers = [c.replace("_", " ").title() for c in display_cols]

    _apply_header_style(ws, 1, headers)
    for col_idx, header in enumerate(headers, 1):
        ws.cell(row=1, column=col_idx, value=header)

    for row_idx, (_, row) in enumerate(df[display_cols].iterrows(), 2):
        score = int(row.get("lead_score", 0)) if "lead_score" in display_cols else 0
        fill = PatternFill("solid", fgColor=_score_colour(score))
        for col_idx, val in enumerate(row, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.fill = fill
            cell.alignment = Alignment(wrap_text=False, vertical="center")
            if display_cols[col_idx - 1] == "website" and str(val).startswith("http"):
                cell.hyperlink = str(val)
                cell.font = Font(color="0563C1", underline="single")

    for col_idx, col_name in enumerate(display_cols, 1):
        max_len = max(
            len(str(headers[col_idx - 1])),
            df[col_name].astype(str).str.len().max() if col_name in df.columns else 0
        )
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 3, 40)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(display_cols))}1"
    ws.row_dimensions[1].height = 30

    ws2 = wb.create_sheet("Summary")
    ws2.sheet_view.showGridLines = False
    ws2["A1"] = f"Lead Report — {business_type.title()} in {location}"
    ws2["A1"].font = Font(bold=True, size=14, color="FFFFFF")
    ws2["A1"].fill = PatternFill("solid", fgColor=DARK)
    ws2["A1"].alignment = Alignment(horizontal="center")
    ws2.merge_cells("A1:D1")
    ws2.row_dimensions[1].height = 35
    ws2["A2"] = f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}"
    ws2["A2"].font = Font(italic=True, color="888888", size=9)
    ws2.merge_cells("A2:D2")

    stat_rows = [
        ("Total leads found",  stats.get("total_leads", 0)),
        ("Contactable leads",  stats.get("contactable", 0)),
        ("Have email",         stats.get("with_email", 0)),
        ("Have phone",         stats.get("with_phone", 0)),
        ("Have website",       stats.get("with_website", 0)),
        ("Avg lead score",     f"{stats.get('avg_score', 0)}/100"),
        ("Best lead",          stats.get("top_lead", "N/A")),
        ("Best lead score",    f"{stats.get('top_lead_score', 0)}/100"),
    ]
    for i, (label, value) in enumerate(stat_rows, 4):
        ws2.cell(row=i, column=1, value=label).font = Font(bold=True, size=10)
        ws2.cell(row=i, column=2, value=value).font = Font(size=10)
        ws2.cell(row=i, column=1).fill = PatternFill("solid", fgColor=BG)
        ws2.cell(row=i, column=2).fill = PatternFill("solid", fgColor=BG)
    ws2.column_dimensions["A"].width = 25
    ws2.column_dimensions["B"].width = 20

    score_bins = pd.cut(df["lead_score"], bins=[0, 25, 50, 75, 100],
                        labels=["0-25", "26-50", "51-75", "76-100"])
    bin_counts = score_bins.value_counts().sort_index()
    chart_start = 14
    ws2.cell(row=chart_start, column=1, value="Score Range")
    ws2.cell(row=chart_start, column=2, value="Count")
    for i, (label, count) in enumerate(bin_counts.items(), 1):
        ws2.cell(row=chart_start + i, column=1, value=str(label))
        ws2.cell(row=chart_start + i, column=2, value=int(count))
    chart = BarChart()
    chart.type = "col"
    chart.title = "Lead Score Distribution"
    chart.y_axis.title = "Number of Leads"
    chart.x_axis.title = "Score Range"
    chart.add_data(Reference(ws2, min_col=2, min_row=chart_start,
                             max_row=chart_start + len(bin_counts)), titles_from_data=True)
    chart.set_categories(Reference(ws2, min_col=1, min_row=chart_start + 1,
                                   max_row=chart_start + len(bin_counts)))
    chart.shape = 4
    chart.width = 12
    chart.height = 8
    ws2.add_chart(chart, "D4")

    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
    wb.save(output_path)
    log.info(f"Excel saved: {output_path}")


def generate_pdf(df, stats, output_path, business_type, location):
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("T", parent=styles["Title"],
        fontSize=20, textColor=colors.HexColor(f"#{DARK}"), alignment=TA_CENTER, spaceAfter=4)
    sub_s = ParagraphStyle("S", parent=styles["Normal"],
        fontSize=10, textColor=colors.HexColor(f"#{LIGHT}"), alignment=TA_CENTER, spaceAfter=16)
    h1_s = ParagraphStyle("H1", parent=styles["Heading1"],
        fontSize=13, textColor=colors.HexColor(f"#{DARK}"), spaceBefore=14, spaceAfter=6)
    footer_s = ParagraphStyle("F", parent=styles["Normal"],
        fontSize=8, textColor=colors.grey, alignment=TA_CENTER)
    th_s = ParagraphStyle("TH", parent=styles["Normal"],
        fontSize=8, textColor=colors.white, alignment=TA_CENTER)

    story = []
    date_str = datetime.now().strftime("%d %B %Y")

    story.append(Paragraph("Lead Generation Report", title_s))
    story.append(Paragraph(f"{business_type.title()} · {location} · {date_str}", sub_s))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor(f"#{DARK}")))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Summary", h1_s))
    stat_table_data = [
        [Paragraph(k, th_s) for k in ["Total Leads", "Contactable", "Have Email",
                                        "Have Phone", "Have Website", "Avg Score"]],
        [
            str(stats.get("total_leads", 0)),
            str(stats.get("contactable", 0)),
            str(stats.get("with_email", 0)),
            str(stats.get("with_phone", 0)),
            str(stats.get("with_website", 0)),
            f"{stats.get('avg_score', 0)}/100",
        ]
    ]
    stat_t = Table(stat_table_data, colWidths=[2.7*cm]*6)
    stat_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0), colors.HexColor(f"#{DARK}")),
        ("TEXTCOLOR",     (0,0), (-1,0), colors.white),
        ("FONTNAME",      (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",      (0,0), (-1,-1), 9),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [colors.HexColor(f"#{BG}"), colors.white]),
        ("ALIGN",         (0,0), (-1,-1), "CENTER"),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("GRID",          (0,0), (-1,-1), 0.4, colors.HexColor("#cccccc")),
        ("TOPPADDING",    (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
        ("FONTNAME",      (0,1), (-1,-1), "Helvetica-Bold"),
        ("FONTSIZE",      (0,1), (-1,-1), 14),
        ("TEXTCOLOR",     (0,1), (-1,-1), colors.HexColor(f"#{DARK}")),
    ]))
    story.append(stat_t)
    story.append(Spacer(1, 16))

    story.append(Paragraph("Top Leads (sorted by lead score)", h1_s))
    available = [c for c in ["rank", "name", "phone", "email", "website", "lead_score"] if c in df.columns]
    top_df = df.head(20)[available].copy()
    col_labels = {"rank": "#", "name": "Business Name", "phone": "Phone",
                  "email": "Email", "website": "Website", "lead_score": "Score"}
    top_df.columns = [col_labels.get(c, c) for c in available]

    th2 = ParagraphStyle("th2", parent=styles["Normal"],
        fontSize=7.5, textColor=colors.white, alignment=TA_CENTER)
    lead_headers = [Paragraph(c, th2) for c in top_df.columns]
    lead_rows = [lead_headers]
    for _, row in top_df.iterrows():
        lead_rows.append([str(v) if v else "—" for v in row])

    col_ws = [0.8*cm, 4.5*cm, 3*cm, 4*cm, 3.5*cm, 1.5*cm][:len(available)]
    leads_t = Table(lead_rows, colWidths=col_ws, repeatRows=1)
    lead_styles = [
        ("BACKGROUND",    (0,0), (-1,0), colors.HexColor(f"#{DARK}")),
        ("FONTNAME",      (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",      (0,0), (-1,-1), 7.5),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [colors.HexColor(f"#{BG}"), colors.white]),
        ("GRID",          (0,0), (-1,-1), 0.3, colors.HexColor("#dddddd")),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING",   (0,0), (-1,-1), 4),
        ("RIGHTPADDING",  (0,0), (-1,-1), 4),
        ("TOPPADDING",    (0,0), (-1,-1), 3),
        ("BOTTOMPADDING", (0,0), (-1,-1), 3),
    ]
    if "Score" in top_df.columns:
        score_col_idx = list(top_df.columns).index("Score")
        for i, (_, row) in enumerate(top_df.iterrows(), 1):
            score = int(row["Score"])
            bg = (colors.HexColor("#d4edda") if score >= 80 else
                  colors.HexColor("#fff3cd") if score >= 50 else
                  colors.HexColor("#f8d7da"))
            lead_styles.append(("BACKGROUND", (score_col_idx, i), (score_col_idx, i), bg))
    leads_t.setStyle(TableStyle(lead_styles))
    story.append(leads_t)
    story.append(Spacer(1, 14))

    story.append(Paragraph(
        "<b>Score legend:</b>  "
        "<font color='green'>■</font> 80–100 = phone + email + website  |  "
        "<font color='orange'>■</font> 50–79 = phone or email  |  "
        "<font color='red'>■</font> 0–49 = limited contact info",
        ParagraphStyle("legend", parent=styles["Normal"],
                       fontSize=8, textColor=colors.grey, spaceAfter=12)))

    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor(f"#{DARK}")))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        f"<i>Report generated automatically · {date_str} · "
        f"Data sourced from OpenStreetMap contributors (ODbL licence)</i>",
        footer_s))

    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
    doc = SimpleDocTemplate(output_path, pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
    doc.build(story)
    log.info(f"PDF saved: {output_path}")
