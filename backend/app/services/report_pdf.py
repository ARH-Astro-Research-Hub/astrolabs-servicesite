from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

from app.models.report import ReportResponse

pdfmetrics.registerFont(
    TTFont("AstraText", str(Path(reportlab.__file__).parent / "fonts/Vera.ttf"))
)
SECTIONS = {
    "chart_overview": "Chart overview",
    "planetary_themes": "Planetary themes",
    "dasha_themes": "Dasha timeline",
    "ashtakavarga_themes": "Ashtakavarga",
}


def natal_pdf(label: str, document: ReportResponse) -> bytes:
    stream = BytesIO()
    doc = SimpleDocTemplate(
        stream,
        pagesize=A4,
        title="ASTRA · Natal overview",
        author="ASTRA",
        topMargin=72,
        bottomMargin=58,
    )
    title = ParagraphStyle(
        "Title", fontName="Times-Roman", fontSize=36, leading=41, spaceAfter=8
    )
    body = ParagraphStyle(
        "Body",
        fontName="AstraText",
        fontSize=10,
        leading=16,
        textColor=HexColor("#292733"),
    )
    heading = ParagraphStyle(
        "Section",
        fontName="Times-Roman",
        fontSize=20,
        leading=25,
        spaceBefore=19,
        spaceAfter=5,
        keepWithNext=True,
    )
    story = [
        Paragraph("Natal overview", title),
        Paragraph(escape(label) + " · AI report", body),
    ]
    evidence = {item.id: item for item in document.evidence}
    citations = document.section_evidence.model_dump()
    for field, name in SECTIONS.items():
        story.append(Paragraph(name, heading))
        story.append(
            Paragraph(escape(getattr(document.report, field)).replace("\n", "<br/>"), body)
        )
        for evidence_id in citations[field]:
            item = evidence[evidence_id]
            story.append(
                Paragraph(f"<b>{escape(item.label)}</b> — {escape(item.detail)}", body)
            )

    def frame(canvas, document):
        width, height = A4
        canvas.setFillColor(HexColor("#5c4831"))
        canvas.setFont("Times-Roman", 12)
        canvas.drawString(72, height - 43, "A S T R A")
        canvas.setStrokeColor(HexColor("#ceba99"))
        canvas.line(72, height - 52, width - 72, height - 52)
        canvas.setFont("AstraText", 8)
        canvas.drawRightString(width - 72, 35, str(document.page))

    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return stream.getvalue()
