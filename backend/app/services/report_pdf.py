from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Table,
    TableStyle,
)

from app.astro_core.longitude import SIGNS
from app.models.chart import ChartData
from app.models.report import ReportResponse

pdfmetrics.registerFont(
    TTFont("AstraText", str(Path(reportlab.__file__).parent / "fonts/Vera.ttf"))
)
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
INK = HexColor("#292733")
MUTED = HexColor("#7a6a55")
RULE = HexColor("#ceba99")

TITLE = ParagraphStyle("Title", fontName="Times-Roman", fontSize=36, leading=41, spaceAfter=8)
BODY = ParagraphStyle("Body", fontName="AstraText", fontSize=10, leading=16, textColor=INK)
EVIDENCE = ParagraphStyle(
    "Evidence", parent=BODY, fontSize=8, leading=12, textColor=MUTED, leftIndent=10
)
HEADING = ParagraphStyle(
    "Section",
    fontName="Times-Roman",
    fontSize=20,
    leading=25,
    spaceBefore=19,
    spaceAfter=5,
    keepWithNext=True,
)
SUBHEADING = ParagraphStyle(
    "Finding", parent=HEADING, fontSize=13, leading=17, spaceBefore=10, spaceAfter=3
)


def _text(value: str, style: ParagraphStyle = BODY) -> Paragraph:
    return Paragraph(escape(value).replace("\n", "<br/>"), style)


def _ashtakavarga(chart: ChartData) -> Table:
    """The calculated bindus, sign by sign from the ascendant's house."""
    rows = [["House", "Sign", *(name[:3] for name in PLANETS), "SAV"]]
    for number in range(1, 13):
        index = chart.houses[number].rashi_num - 1
        rows.append([
            str(number),
            SIGNS[index],
            *(str(chart.bav[name][index]) for name in PLANETS),
            str(chart.sav[index]),
        ])
    table = Table(rows, colWidths=[38, 72, *([32] * 7), 34], repeatRows=1)
    table.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "AstraText", 8),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
        ("LINEBELOW", (0, 0), (-1, 0), 1, RULE),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, RULE),
        ("BACKGROUND", (-1, 1), (-1, -1), HexColor("#f3ede2")),
    ]))
    return table


def natal_pdf(label: str, document: ReportResponse, chart: ChartData) -> bytes:
    stream = BytesIO()
    doc = SimpleDocTemplate(
        stream,
        pagesize=A4,
        title="ASTRA · Natal overview",
        author="ASTRA",
        topMargin=72,
        bottomMargin=58,
    )
    findings = document.report
    created = document.created_at
    story = [
        _text("Natal overview", TITLE),
        _text(f"{label} · AI report written {created.day} {created:%b %Y}"),
        _text(findings.headline, HEADING),
    ]
    proof = []

    def section(title: str, verdict: str, receipts: list[str]):
        story.extend([_text(title, SUBHEADING), _text(verdict)])
        proof.extend([
            _text(title, SUBHEADING),
            *(_text("• " + receipt, EVIDENCE) for receipt in dict.fromkeys(receipts)),
        ])

    core = findings.core_tension
    section(core.title, core.verdict, core.receipts)
    story.append(_text("Strengths", HEADING))
    for item in findings.strengths:
        section(item.title, item.verdict, item.receipts)
    story.append(_text("Blind spots", HEADING))
    for item in findings.blind_spots:
        section(item.title, item.verdict, item.receipts)
    story.append(_text("Your past checkpoints", HEADING))
    for past in findings.past_validations:
        section(f"{past.period}: {past.title}", past.verdict, past.receipts)
    now = findings.present_chapter
    story.append(_text("Right now", HEADING))
    section(now.title, now.verdict, now.receipts)
    story += [
        PageBreak(),
        _text("Astrological receipts", HEADING),
        _text("The chart facts behind each section, for readers who want them."),
        *proof,
        _text("Ashtakavarga", HEADING),
        _text(
            f"Bindus per sign, {chart.calculation_metadata.ayanamsa or 'sidereal'} ayanamsa, "
            "whole-sign houses. SAV is the sum of the seven planets."
        ),
        _ashtakavarga(chart),
    ]

    def frame(canvas, document):
        width, height = A4
        canvas.setFillColor(HexColor("#5c4831"))
        canvas.setFont("Times-Roman", 12)
        canvas.drawString(72, height - 43, "A S T R A")
        canvas.setStrokeColor(RULE)
        canvas.line(72, height - 52, width - 72, height - 52)
        canvas.setFont("AstraText", 8)
        canvas.drawRightString(width - 72, 35, str(document.page))

    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return stream.getvalue()
