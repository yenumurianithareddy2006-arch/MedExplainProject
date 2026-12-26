from __future__ import annotations

import io
import json
import logging
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models import Report
from app.services.safety import DISCLAIMER_EN, DISCLAIMER_TE

logger = logging.getLogger(__name__)

_TELUGU_FONT_REGISTERED = False
_TELUGU_FONT_NAME = "Helvetica"


def _ensure_telugu_font() -> str:
    global _TELUGU_FONT_REGISTERED, _TELUGU_FONT_NAME
    if _TELUGU_FONT_REGISTERED:
        return _TELUGU_FONT_NAME

    candidates = [
        Path(__file__).resolve().parent.parent / "assets" / "NotoSansTelugu-Regular.ttf",
        Path(r"C:\Windows\Fonts\Nirmala.ttf"),
        Path(r"C:\Windows\Fonts\NirmalaS.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf"),
        Path("/usr/share/fonts/noto/NotoSansTelugu-Regular.ttf"),
    ]
    for path in candidates:
        if path.exists():
            try:
                pdfmetrics.registerFont(TTFont("MedExplainIndic", str(path)))
                _TELUGU_FONT_NAME = "MedExplainIndic"
                _TELUGU_FONT_REGISTERED = True
                logger.info("Registered Telugu-capable PDF font: %s", path)
                return _TELUGU_FONT_NAME
            except Exception as exc:
                logger.warning("Could not register font %s: %s", path, exc)

    _TELUGU_FONT_REGISTERED = True
    return _TELUGU_FONT_NAME


def _safe_xml(text: str | None) -> str:
    if not text:
        return ""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )


def _status_color(status: str) -> colors.Color:
    s = (status or "").lower()
    if s == "normal":
        return colors.HexColor("#0f766e")  # teal-700
    if s == "high":
        return colors.HexColor("#b91c1c")  # red-700
    if s == "low":
        return colors.HexColor("#b45309")  # amber-700
    return colors.HexColor("#475569")      # slate-600


def generate_report_pdf(report: Report, lang: str = "en") -> bytes:
    """Generate a clean patient-friendly summary PDF in 'en', 'te', or 'bilingual'."""
    buffer = io.BytesIO()
    use_indic = lang in ("te", "bilingual")
    body_font = _ensure_telugu_font() if use_indic else "Helvetica"
    bold_font = body_font if use_indic else "Helvetica-Bold"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"MedExplain Summary - {report.title}",
    )

    base_styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MedTitle",
        parent=base_styles["Heading1"],
        fontName=bold_font,
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f766e"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "MedSub",
        parent=base_styles["Normal"],
        fontName=body_font,
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceAfter=8,
    )
    section_style = ParagraphStyle(
        "MedSection",
        parent=base_styles["Heading2"],
        fontName=bold_font,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "MedBody",
        parent=base_styles["Normal"],
        fontName=body_font,
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#334155"),
    )
    small_style = ParagraphStyle(
        "MedSmall",
        parent=base_styles["Normal"],
        fontName=body_font,
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#334155"),
    )
    disclaimer_style = ParagraphStyle(
        "MedDisclaimer",
        parent=base_styles["Normal"],
        fontName=body_font,
        fontSize=8.3,
        leading=11.5,
        textColor=colors.HexColor("#7c2d12"),
    )

    story: list[Any] = []

    # Header
    heading = "MedExplain — Patient-Friendly Report Summary"
    if lang == "te":
        heading = "MedExplain — సులభమైన వైద్య రిపోర్ట్ సారాంశం"
    elif lang == "bilingual":
        heading = "MedExplain — Report Summary / వైద్య రిపోర్ట్ సారాంశం"

    story.append(Paragraph(_safe_xml(heading), title_style))
    meta_parts = [
        f"Report: {report.title}",
        f"Type: {report.report_type}",
        f"Date: {report.report_date or 'N/A'}",
    ]
    if report.lab_name:
        meta_parts.append(f"Lab: {report.lab_name}")
    story.append(Paragraph(_safe_xml("  |  ".join(meta_parts)), subtitle_style))

    # Disclaimer banner box
    disc_text = DISCLAIMER_EN
    if lang == "te":
        disc_text = DISCLAIMER_TE
    elif lang == "bilingual":
        disc_text = f"{DISCLAIMER_EN}<br/>{DISCLAIMER_TE}"

    disc_table = Table([[Paragraph(disc_text, disclaimer_style)]], colWidths=[178 * mm])
    disc_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff7ed")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#fdba74")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(disc_table)
    story.append(Spacer(1, 8))

    # Plain-language Summary
    sec_summary = "Plain-Language Summary"
    if lang == "te":
        sec_summary = "సులభమైన సారాంశం"
    elif lang == "bilingual":
        sec_summary = "Plain-Language Summary / సులభమైన సారాంశం"
    story.append(Paragraph(_safe_xml(sec_summary), section_style))

    if lang == "en":
        story.append(
            Paragraph(
                _safe_xml(report.summary_simple_en or report.summary_detailed_en or "Generate explanations in the app to populate this summary."),
                body_style,
            )
        )
    elif lang == "te":
        story.append(
            Paragraph(
                _safe_xml(report.summary_simple_te or report.summary_detailed_te or report.summary_simple_en or "వివరణ కోసం యాప్‌లో Telugu Explanation జనరేట్ చేయండి."),
                body_style,
            )
        )
    else:
        story.append(Paragraph("<b>English:</b> " + _safe_xml(report.summary_simple_en or "—"), body_style))
        story.append(Spacer(1, 4))
        story.append(Paragraph("<b>తెలుగు:</b> " + _safe_xml(report.summary_simple_te or "—"), body_style))

    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1")))

    # Extracted Parameters Table
    sec_params = "Extracted Lab Values"
    if lang == "te":
        sec_params = "పరీక్షా విలువలు"
    elif lang == "bilingual":
        sec_params = "Extracted Lab Values / పరీక్షా విలువలు"
    story.append(Paragraph(_safe_xml(sec_params), section_style))

    header_row = ["Test", "Result", "Reference Range", "Status", "Plain-Language Explanation"]
    table_data: list[list[Any]] = [
        [Paragraph(f"<b>{h}</b>", small_style) for h in header_row]
    ]

    for p in report.parameters:
        if lang == "en":
            exp = p.explanation_simple_en or p.explanation_detailed_en or "Ask your doctor for context."
        elif lang == "te":
            exp = p.explanation_simple_te or p.explanation_detailed_te or p.explanation_simple_en or "డాక్టర్‌ను అడగండి."
        else:
            exp_en = p.explanation_simple_en or ""
            exp_te = p.explanation_simple_te or ""
            exp = f"{exp_en}\n{exp_te}".strip()

        status_label = (p.status or "unclear").upper()
        status_para = Paragraph(
            f"<font color='{_status_color(p.status).hexval()}'><b>{status_label}</b></font>",
            small_style,
        )
        table_data.append(
            [
                Paragraph(_safe_xml(p.test_name), small_style),
                Paragraph(_safe_xml(f"{p.result_text} {p.unit}".strip()), small_style),
                Paragraph(_safe_xml(p.reference_range_text or "—"), small_style),
                status_para,
                Paragraph(_safe_xml(exp), small_style),
            ]
        )

    if len(table_data) == 1:
        table_data.append([Paragraph("No numeric lab parameters extracted.", small_style), "", "", "", ""])

    param_table = Table(
        table_data,
        colWidths=[32 * mm, 24 * mm, 26 * mm, 18 * mm, 78 * mm],
        repeatRows=1,
    )
    param_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ]
        )
    )
    story.append(param_table)
    story.append(Spacer(1, 8))

    # Questions to Ask Your Doctor
    try:
        questions = json.loads(report.doctor_questions_json or "[]")
    except Exception:
        questions = []
    if not questions:
        questions = [
            "What do the values outside the printed reference range mean for my overall health?",
            "Should any of these tests be repeated at a future visit?",
            "Are there general nutrition or lifestyle topics we should discuss based on this report?",
        ]

    sec_q = "Suggested Questions to Discuss With Your Doctor"
    if lang == "te":
        sec_q = "మీ డాక్టర్‌ను అడగవలసిన ప్రశ్నలు"
    elif lang == "bilingual":
        sec_q = "Questions to Ask Your Doctor / డాక్టర్‌ను అడగవలసిన ప్రశ్నలు"
    story.append(Paragraph(_safe_xml(sec_q), section_style))

    for q in questions:
        story.append(Paragraph(_safe_xml(f"• {q}"), body_style))
        story.append(Spacer(1, 2))

    if use_indic and body_font == "Helvetica":
        story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                "Note: Install NotoSansTelugu-Regular.ttf in backend/app/assets/ for full Telugu glyph rendering inside PDF exports.",
                small_style,
            )
        )

    doc.build(story)
    return buffer.getvalue()
