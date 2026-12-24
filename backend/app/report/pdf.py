"""Builds the downloadable PDF report. Chart pictures are sent by the browser, so the PDF matches the screen."""
import base64
import binascii
import io
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..agents.wording import fmt

FONT_CANDIDATES = [("/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
                   ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                   ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf")]
INDIGO = colors.HexColor("#4f46e5")
LINE = colors.HexColor("#e2e8f0")


def fonts() -> tuple[str, str]:
    """A system font with wide character support if there is one, else the built-in Helvetica."""
    for regular, bold in FONT_CANDIDATES:
        if Path(regular).exists() and Path(bold).exists():
            pdfmetrics.registerFont(TTFont("DPSans", regular))
            pdfmetrics.registerFont(TTFont("DPSans-Bold", bold))
            return "DPSans", "DPSans-Bold"
    return "Helvetica", "Helvetica-Bold"


def picture(data_url: str, width: float):
    """Decode a 'data:image/png;base64,...' string, or None if it is not a valid PNG."""
    prefix = "data:image/png;base64,"
    if not data_url.startswith(prefix):
        return None
    try:
        raw = base64.b64decode(data_url[len(prefix):], validate=True)
        w, h = ImageReader(io.BytesIO(raw)).getSize()
    except (binascii.Error, OSError, ValueError):
        return None
    height = width * h / w
    if height > 120 * mm:
        width, height = width * 120 * mm / height, 120 * mm
    return Image(io.BytesIO(raw), width=width, height=height)


def table(rows: list[list], width: float, font: str, bold: str, style) -> Table:
    cells = [[Paragraph(escape(fmt(v) if not isinstance(v, str) else v), style) for v in row] for row in rows]
    t = Table(cells, colWidths=[width / len(rows[0])] * len(rows[0]), repeatRows=1)
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def build(session: dict, messages: list[dict], images: dict[str, str]) -> bytes:
    font, bold = fonts()
    base = getSampleStyleSheet()
    body = base["BodyText"]
    body.fontName, body.fontSize, body.leading = font, 10, 15
    small = body.clone("small", fontSize=8, leading=11)
    muted = body.clone("muted", textColor=colors.HexColor("#64748b"), fontSize=9)
    title = base["Title"].clone("t", fontName=bold, fontSize=20, alignment=0, textColor=colors.HexColor("#0f172a"))
    h2 = base["Heading2"].clone("h2", fontName=bold, fontSize=13, textColor=INDIGO, spaceBefore=12)
    h3 = base["Heading3"].clone("h3", fontName=bold, fontSize=11)
    h2.keepWithNext = 1  # never leave a section heading alone at the foot of a page

    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=f"DataPilot report: {session['name']}", author="DataPilot")
    width = A4[0] - 36 * mm
    P = lambda text, style=body: Paragraph(escape(str(text)), style)  # noqa: E731  (user text is never markup)
    profile, overview = session["profile"], session["overview"]
    story = [P("DataPilot analysis report", title),
             P(f"{session['name']} · {datetime.now():%d %B %Y, %H:%M}", muted),
             P("Summary", h2), P(overview["text"]),
             P("Data at a glance", h2),
             table([["Measure", "Value"], *[[k["label"], k["value"]] for k in session["kpis"]],
                    ["Data quality score", f"{profile['quality']['score']} / 100"],
                    ["Missing values", profile["missing_cells"]], ["Duplicate rows", profile["duplicate_rows"]]],
                   width, font, bold, body),
             P("Columns", h2),
             table([["Column", "Type", "Missing", "Unique"],
                    *[[c["name"], c["kind"], c["missing"], c["unique"]] for c in profile["columns"][:40]]],
                   width, font, bold, small),
             P("Insights", h2)]

    charts = {c["result_id"]: c for c in overview["charts"]}
    for item in overview["insights"]:
        block = [P(item["title"], h3), P(item["text"])]
        chart = charts.get(item["result_id"])
        image = chart and picture(images.get(chart["id"], ""), width)
        if image:
            block += [Spacer(1, 4), image]
        story += [KeepTogether(block), Spacer(1, 8)]

    asked = [(q, a) for q, a in zip(messages, messages[1:]) if q["role"] == "user" and a["role"] == "assistant"]
    if asked:
        story.append(P("Questions asked", h2))
        for q, a in asked:
            story += [KeepTogether([P(q["content"], h3), P(a["content"])]), Spacer(1, 6)]
    if overview.get("notes"):
        story += [P("Notes", h2), *[P(f"• {n}", muted) for n in overview["notes"]]]
    story += [Spacer(1, 10), P("All figures were computed with pandas from the uploaded file.", muted)]
    doc.build(story)
    return out.getvalue()
