"""Professional fixed-format PDF reports built with ReportLab."""

from __future__ import annotations

import io
import re
from datetime import date
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    LongTable,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.models import (
    ComparisonFinding,
    POInvoiceFinding,
    ProjectReportNarrative,
    PurchaseDocument,
    Quotation,
)


PAGE = landscape(A4)
MARGIN = 15 * mm
HEADER = 24 * mm
FOOTER = 15 * mm
CONTENT_W = PAGE[0] - 2 * MARGIN

NAVY = colors.HexColor("#12324A")
TEAL = colors.HexColor("#087C74")
INK = colors.HexColor("#23313D")
MUTED = colors.HexColor("#667580")
LINE = colors.HexColor("#D8E1E6")
PANEL = colors.HexColor("#F2F6F7")
WHITE = colors.white
AMBER = colors.HexColor("#C17B12")
AMBER_BG = colors.HexColor("#FFF5DF")
RED = colors.HexColor("#B23A35")
RED_BG = colors.HexColor("#FCEBE9")
GREEN = colors.HexColor("#237A57")
GREEN_BG = colors.HexColor("#EAF6F0")

PROJECT_NAVY = colors.HexColor("#123A56")
PROJECT_BLUE_GREY = colors.HexColor("#8FA7B8")
PROJECT_TEXT = colors.HexColor("#202A31")
PROJECT_GREY = colors.HexColor("#60707B")
PROJECT_LINE = colors.HexColor("#D8DEE2")
PROJECT_PALE = colors.HexColor("#F2F5F6")
PROJECT_PALE_BLUE = colors.HexColor("#EEF3F6")
PROJECT_RED = colors.HexColor("#A33B32")
PROJECT_RED_PALE = colors.HexColor("#F8ECEA")
PROJECT_AMBER = colors.HexColor("#936B24")
PROJECT_AMBER_PALE = colors.HexColor("#FAF3E5")


def _register_project_fonts() -> tuple[str, str]:
    regular = Path(r"C:\Windows\Fonts\arial.ttf")
    bold = Path(r"C:\Windows\Fonts\arialbd.ttf")
    if regular.exists() and bold.exists():
        if "ProjectReport" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ProjectReport", str(regular)))
            pdfmetrics.registerFont(TTFont("ProjectReport-Bold", str(bold)))
        return "ProjectReport", "ProjectReport-Bold"
    return "Helvetica", "Helvetica-Bold"


PROJECT_FONT, PROJECT_FONT_BOLD = _register_project_fonts()


BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=8.8, leading=12, textColor=INK)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=7.2, leading=9.5)
MUTED_SMALL = ParagraphStyle("muted", parent=SMALL, textColor=MUTED)
TITLE = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=21, leading=25, textColor=NAVY)
SECTION = ParagraphStyle(
    "section", fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=NAVY, spaceAfter=5
)
SUBSECTION = ParagraphStyle(
    "subsection", fontName="Helvetica-Bold", fontSize=9, leading=11, textColor=TEAL
)
CELL = ParagraphStyle("cell", parent=SMALL, wordWrap="CJK")
CELL_HEAD = ParagraphStyle(
    "cell-head", parent=SMALL, fontName="Helvetica-Bold", textColor=WHITE
)
RIGHT = ParagraphStyle("right", parent=SMALL, alignment=TA_RIGHT)


def _text(value: object | None) -> str:
    if value is None or value == "":
        return "Not specified"
    clean = str(value).replace("\u2026", "...")
    for character in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"):
        clean = clean.replace(character, "-")
    return escape(clean)


def _clip(value: object | None, limit: int) -> str:
    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    clipped = text[:limit]
    sentence_end = clipped.rfind(". ")
    if sentence_end >= limit // 2:
        return clipped[: sentence_end + 1]
    return clipped[: limit - 3].rsplit(" ", 1)[0].rstrip() + "..."


def _source(finding: ComparisonFinding | POInvoiceFinding) -> str:
    labels: list[str] = []
    for evidence in finding.evidence:
        location = f"p. {evidence.page}" if evidence.page else evidence.sheet
        label = evidence.source_filename + (f" ({location})" if location else "")
        if label not in labels:
            labels.append(label)
    return "; ".join(labels) or "No source reference"


class _NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, report_title: str, subtitle: str, **kwargs):
        super().__init__(*args, **kwargs)
        self.report_title = report_title
        self.subtitle = subtitle
        self._saved_states: list[dict] = []

    def showPage(self):
        self._saved_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_states)
        for state in self._saved_states:
            self.__dict__.update(state)
            self._decorate(total)
            super().showPage()
        super().save()

    def _decorate(self, total: int):
        width, height = self._pagesize
        self.saveState()
        self.setFillColor(NAVY)
        self.rect(0, height - 19 * mm, width, 19 * mm, stroke=0, fill=1)
        self.setFillColor(WHITE)
        self.setFont("Helvetica-Bold", 12)
        self.drawString(MARGIN, height - 10.5 * mm, self.report_title)
        self.setFillColor(colors.HexColor("#CDE4E2"))
        self.setFont("Helvetica", 7.5)
        self.drawRightString(width - MARGIN, height - 10.5 * mm, self.subtitle[:105])
        self.setStrokeColor(LINE)
        self.line(MARGIN, 11 * mm, width - MARGIN, 11 * mm)
        self.setFillColor(MUTED)
        self.setFont("Helvetica", 7)
        self.drawString(MARGIN, 6.5 * mm, f"Generated {date.today().strftime('%d %b %Y')} | AI-assisted, human review required")
        self.drawRightString(width - MARGIN, 6.5 * mm, f"Page {self._pageNumber} of {total}")
        self.restoreState()


def _canvas_factory(report_title: str, subtitle: str):
    def factory(*args, **kwargs):
        return _NumberedCanvas(*args, report_title=report_title, subtitle=subtitle, **kwargs)

    return factory


def _document(buffer: io.BytesIO, title: str, subtitle: str) -> BaseDocTemplate:
    doc = BaseDocTemplate(
        buffer,
        pagesize=PAGE,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=HEADER,
        bottomMargin=FOOTER,
        title=title,
        author="Project Intelligence",
    )
    frame = Frame(
        doc.leftMargin,
        doc.bottomMargin,
        doc.width,
        doc.height,
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
        id="report-body",
    )
    doc.addPageTemplates([PageTemplate(id="report", frames=[frame])])
    doc._report_canvas = _canvas_factory(title, subtitle)
    return doc


def _section(title: str) -> list:
    return [Spacer(1, 3.5 * mm), Paragraph(_text(title).upper(), SECTION)]


def _metric(label: str, value: object, tone: str = "default") -> Table:
    accent, background = {
        "good": (GREEN, GREEN_BG),
        "alert": (AMBER, AMBER_BG),
        "risk": (RED, RED_BG),
    }.get(tone, (TEAL, PANEL))
    table = Table(
        [[Paragraph(_text(label).upper(), MUTED_SMALL)], [Paragraph(f"<b>{_text(value)}</b>", SECTION)]],
        colWidths=[43 * mm],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), background),
                ("LINEABOVE", (0, 0), (-1, 0), 2.5, accent),
                ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _status_colors(status: str):
    if status in {"Compliant", "Match"}:
        return GREEN_BG, GREEN
    if status in {"Deviation", "Mismatch"}:
        return RED_BG, RED
    return AMBER_BG, AMBER


def _comparison_table(findings: list[ComparisonFinding]) -> LongTable:
    headers = ["FIELD / ITEM", "REQUIRED", "VENDOR 1", "VENDOR 2", "STATUS", "SOURCE"]
    rows = [[Paragraph(label, CELL_HEAD) for label in headers]]
    for item in findings:
        rows.append(
            [
                Paragraph(_text(item.field_or_item), CELL),
                Paragraph(_text(item.expected_value), CELL),
                Paragraph(_text(item.vendor_1_value), CELL),
                Paragraph(_text(item.vendor_2_value), CELL),
                Paragraph(f"<b>{_text(item.status)}</b><br/><font color='#667580'>{_text(item.explanation)}</font>", CELL),
                Paragraph(_text(_source(item)), MUTED_SMALL),
            ]
        )
    widths = [45 * mm, 34 * mm, 39 * mm, 39 * mm, 45 * mm, CONTENT_W - 202 * mm]
    table = LongTable(rows, colWidths=widths, repeatRows=1, splitByRow=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F8FAFB")]),
    ]
    for index, item in enumerate(findings, start=1):
        background, foreground = _status_colors(item.status)
        style.extend(
            [
                ("BACKGROUND", (4, index), (4, index), background),
                ("TEXTCOLOR", (4, index), (4, index), foreground),
            ]
        )
    table.setStyle(TableStyle(style))
    return table


def _insight_table(title: str, items, empty_text: str, width: float = CONTENT_W) -> Table:
    rows = [[Paragraph(_text(title).upper(), CELL_HEAD)]]
    if items:
        for item in items:
            rows.append(
                [
                    Paragraph(
                        f"<b>{_text(item.title)}</b><br/>{_text(item.detail)}"
                        + (f"<br/><font color='#667580'>Linked finding: {_text(item.related_finding)}</font>" if item.related_finding else ""),
                        BODY,
                    )
                ]
            )
    else:
        rows.append([Paragraph(_text(empty_text), BODY)])
    table = Table(rows, colWidths=[width])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, PANEL]),
                ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                ("LINEBELOW", (0, 1), (-1, -2), 0.4, LINE),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def _commercial_summary_table(findings: list[ComparisonFinding], width: float) -> Table:
    preferred = {
        "Grand total",
        "Delivery timeline",
        "Warranty",
        "Installation/commissioning included",
        "Exclusions",
    }
    selected = [item for item in findings if item.field_or_item in preferred]
    rows = [[Paragraph(label, CELL_HEAD) for label in ["COMMERCIAL TERM", "VENDOR 1", "VENDOR 2"]]]
    for item in selected:
        rows.append([
            Paragraph(_text(item.field_or_item), CELL),
            Paragraph(_text(item.vendor_1_value), CELL),
            Paragraph(_text(item.vendor_2_value), CELL),
        ])
    table = Table(
        rows,
        colWidths=[width * 0.32, width * 0.34, width * 0.34],
        repeatRows=1,
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F8FAFB")]),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _exception_summary_table(findings: list[ComparisonFinding], width: float) -> Table:
    rows = [[Paragraph(label, CELL_HEAD) for label in ["REVIEW ITEM", "REQUIRED", "VENDOR 1", "VENDOR 2", "STATUS"]]]
    for item in findings:
        rows.append([
            Paragraph(_text(item.field_or_item), CELL),
            Paragraph(_text(item.expected_value), CELL),
            Paragraph(_text(item.vendor_1_value), CELL),
            Paragraph(_text(item.vendor_2_value), CELL),
            Paragraph(f"<b>{_text(item.status)}</b>", CELL),
        ])
    table = Table(
        rows,
        colWidths=[width * 0.24, width * 0.19, width * 0.19, width * 0.19, width * 0.19],
        repeatRows=1,
    )
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F8FAFB")]),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for index, item in enumerate(findings, 1):
        background, foreground = _status_colors(item.status)
        style += [("BACKGROUND", (4, index), (4, index), background), ("TEXTCOLOR", (4, index), (4, index), foreground)]
    table.setStyle(TableStyle(style))
    return table


def _compact_notes(title: str, items, width: float, limit: int) -> Table:
    rows = [[Paragraph(_text(title).upper(), CELL_HEAD)]]
    for item in list(items)[:limit]:
        rows.append([Paragraph(f"<b>{_text(_clip(item.title, 55))}</b> - {_text(_clip(item.detail, 145))}", SMALL)])
    if len(rows) == 1:
        rows.append([Paragraph("None identified from the validated findings.", SMALL)])
    table = Table(rows, colWidths=[width])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, PANEL]),
        ("BOX", (0, 0), (-1, -1), 0.4, LINE),
        ("LINEBELOW", (0, 1), (-1, -2), 0.4, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _project_clean(value: object | None) -> str:
    clean = str(value or "Not specified").strip()
    for character in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"):
        clean = clean.replace(character, "-")
    clean = clean.replace("\u2026", ".")
    return re.sub(r"\.{2,}", ".", clean)


def _project_text(c, value, x, y, size=8, color=PROJECT_TEXT, bold=False):
    c.setFont(PROJECT_FONT_BOLD if bold else PROJECT_FONT, size)
    c.setFillColor(color)
    c.drawString(x, y, _project_clean(value))


def _project_right(c, value, x, y, size=8, color=PROJECT_TEXT, bold=False):
    c.setFont(PROJECT_FONT_BOLD if bold else PROJECT_FONT, size)
    c.setFillColor(color)
    c.drawRightString(x, y, _project_clean(value))


def _project_lines(value, size, width, bold=False, limit=None):
    font_name = PROJECT_FONT_BOLD if bold else PROJECT_FONT
    words = _project_clean(value).split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if not current or pdfmetrics.stringWidth(candidate, font_name, size) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or ["Not specified"]


def _project_wrapped(c, value, x, y, width, size=8, leading=10, color=PROJECT_TEXT, bold=False, limit=None):
    for line in _project_lines(value, size, width, bold, limit):
        _project_text(c, line, x, y, size, color, bold)
        y -= leading
    return y


def _project_fit_line(c, value, x, y, width, size=8, min_size=4.5, color=PROJECT_TEXT, bold=False):
    font_name = PROJECT_FONT_BOLD if bold else PROJECT_FONT
    clean = _project_clean(value)
    fitted = size
    while fitted > min_size and pdfmetrics.stringWidth(clean, font_name, fitted) > width:
        fitted = max(min_size, fitted - 0.2)
    _project_text(c, clean, x, y, fitted, color, bold)


def _project_fit_wrapped(
    c, value, x, y, width, max_lines, size=8, min_size=4.5,
    leading_ratio=1.24, color=PROJECT_TEXT, bold=False
):
    fitted = size
    lines = _project_lines(value, fitted, width, bold)
    while len(lines) > max_lines and fitted > min_size:
        fitted = max(min_size, fitted - 0.2)
        lines = _project_lines(value, fitted, width, bold)
    leading = fitted * leading_ratio
    for line in lines:
        _project_text(c, line, x, y, fitted, color, bold)
        y -= leading
    return y


def _project_box(c, x, y, width, height, fill=colors.white, stroke=None, line_width=0.6):
    c.setFillColor(fill)
    c.setStrokeColor(stroke or fill)
    c.setLineWidth(line_width)
    c.rect(x, y, width, height, fill=1, stroke=1 if stroke else 0)


def _project_rule(c, x1, y, x2, color=PROJECT_LINE, line_width=0.7):
    c.setStrokeColor(color)
    c.setLineWidth(line_width)
    c.line(x1, y, x2, y)


def _project_money(value, currency: str | None) -> str:
    if value is None:
        return "Not specified"
    amount = float(value)
    prefix = currency or "INR"
    if abs(amount) >= 1_000_000:
        return f"{prefix} {amount / 1_000_000:.2f}M"
    if abs(amount) >= 1_000:
        return f"{prefix} {amount / 1_000:.1f}K"
    return f"{prefix} {amount:,.0f}"


def _project_value(findings: list[ComparisonFinding], field: str, vendor_number: int) -> str:
    for finding in findings:
        if finding.field_or_item == field:
            value = finding.vendor_1_value if vendor_number == 1 else finding.vendor_2_value
            return _project_clean(value)
    return "Not specified"


def _project_coverage(findings: list[ComparisonFinding], vendor_number: int) -> str:
    evidenced = 0
    for finding in findings:
        value = finding.vendor_1_value if vendor_number == 1 else finding.vendor_2_value
        if value and str(value).strip().casefold() not in {"not specified", "none", "n/a"}:
            evidenced += 1
    return f"{evidenced} of {len(findings)} evidenced"


def _project_boq_deviations(findings: list[ComparisonFinding], vendor_number: int) -> str:
    count = 0
    for finding in findings:
        value = finding.vendor_1_value if vendor_number == 1 else finding.vendor_2_value
        if not value or str(value).strip().casefold() in {"not specified", "none", "n/a"}:
            count += 1
        elif finding.status == "Deviation":
            explanation = finding.explanation.casefold()
            named_vendors = {
                number for number in (1, 2) if f"vendor {number}" in explanation
            }
            if not named_vendors or vendor_number in named_vendors:
                count += 1
    return str(count)


def _project_source_for_related(related: str, findings: list[ComparisonFinding]) -> str:
    related_key = _project_clean(related).casefold()
    for finding in findings:
        if finding.field_or_item.casefold() == related_key or related_key in finding.field_or_item.casefold():
            return _source(finding)
    return "Validated comparison matrix"


def _project_position(vendor_1: Quotation, vendor_2: Quotation, technical: list[ComparisonFinding]) -> str:
    counts = []
    for vendor_number in (1, 2):
        count = sum(
            1
            for finding in technical
            if (
                (finding.vendor_1_value if vendor_number == 1 else finding.vendor_2_value)
                and str(finding.vendor_1_value if vendor_number == 1 else finding.vendor_2_value).strip().casefold()
                not in {"not specified", "none", "n/a"}
            )
        )
        counts.append(count)
    if counts[0] == counts[1]:
        return "Both require follow-up"
    vendor = vendor_1 if counts[0] > counts[1] else vendor_2
    return f"{vendor.vendor_name or 'Vendor'} for clarification"


def _project_price_difference(vendor_1: Quotation, vendor_2: Quotation) -> str:
    if vendor_1.grand_total is None or vendor_2.grand_total is None:
        return "Not quantifiable"
    first = float(vendor_1.grand_total)
    second = float(vendor_2.grand_total)
    difference = abs(first - second)
    lower = min(first, second)
    percentage = difference / lower * 100 if lower else 0
    currency = vendor_1.currency or vendor_2.currency or "INR"
    return f"{_project_money(difference, currency)} ({percentage:.1f}%)"


def _project_questions(questions: list[str]) -> list[str]:
    selected: list[str] = []
    prefixes: set[str] = set()
    for question in questions:
        prefix = question.split(":", 1)[0].strip().casefold()
        if prefix not in prefixes:
            selected.append(question)
            prefixes.add(prefix)
        if len(selected) == 3:
            return selected
    for question in questions:
        if question not in selected:
            selected.append(question)
        if len(selected) == 3:
            break
    return selected


def _project_question_vendor(value: str) -> str:
    clean = _project_clean(value)
    if clean.casefold() == "both vendors":
        return "BOTH VENDORS"
    return clean.split()[0].upper()


def build_project_pdf(
    filenames: list[str],
    project_name: str | None,
    vendor_1: Quotation,
    vendor_2: Quotation,
    technical: list[ComparisonFinding],
    commercial: list[ComparisonFinding],
    boq: list[ComparisonFinding],
    narrative: ProjectReportNarrative,
) -> bytes:
    """Render a one-page A4 portrait management evaluation."""
    width, height = A4
    left, right = 40, width - 40
    content_width = right - left
    vendor_1_name = vendor_1.vendor_name or "Vendor 1"
    vendor_2_name = vendor_2.vendor_name or "Vendor 2"
    all_findings = [*technical, *commercial, *boq]
    issues = [item for item in [*technical, *boq] if item.status != "Compliant"]
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    c.setTitle("Techno-Commercial Evaluation Report")
    c.setAuthor("Document Intelligence")
    _project_box(c, 0, 0, width, height, colors.white)

    _project_text(c, "Techno-Commercial Evaluation Report", left, height - 52, 17, PROJECT_NAVY, True)
    subtitle = f"{project_name or 'Industrial procurement package review'} | {vendor_1_name} vs {vendor_2_name}"
    _project_fit_line(c, subtitle, left, height - 70, content_width, 8, 5.5, PROJECT_GREY)
    _project_right(c, "MANAGEMENT SUMMARY / REV 01", right, height - 52, 6.5, PROJECT_GREY, True)
    _project_box(c, left, height - 89, content_width, 5, PROJECT_NAVY)
    _project_box(c, left, height - 93, content_width, 1.7, PROJECT_BLUE_GREY)

    _project_box(c, left, 672, content_width, 61, PROJECT_PALE_BLUE)
    _project_box(c, left, 672, 4, 61, PROJECT_NAVY)
    _project_text(c, "MANAGEMENT CONCLUSION", left + 14, 715, 7.1, PROJECT_NAVY, True)
    _project_fit_wrapped(c, narrative.executive_summary, left + 14, 696, content_width - 28, 3, 8.2, 6.2, 1.24, PROJECT_TEXT, True)

    stats = [
        ("PROVISIONAL POSITION", _project_position(vendor_1, vendor_2, technical), PROJECT_NAVY, PROJECT_PALE),
        ("PRICE DIFFERENCE", _project_price_difference(vendor_1, vendor_2), PROJECT_NAVY, PROJECT_PALE),
        ("ITEMS REQUIRING REVIEW", str(len(issues)), PROJECT_RED if issues else PROJECT_NAVY, PROJECT_RED_PALE if issues else PROJECT_PALE),
    ]
    stat_gap = 6
    stat_width = (content_width - stat_gap * 2) / 3
    for index, (label, value, accent, fill) in enumerate(stats):
        x = left + index * (stat_width + stat_gap)
        _project_box(c, x, 614, stat_width, 43, fill, PROJECT_LINE)
        _project_box(c, x, 655, stat_width, 2, accent)
        _project_text(c, label, x + 8, 641, 5.8, PROJECT_GREY, True)
        _project_fit_wrapped(c, value, x + 8, 624, stat_width - 16, 2, 8.2, 5.5, 1.05, accent, True)

    _project_text(c, "VENDOR COMPARISON", left, 594, 7.1, PROJECT_GREY, True)
    table_top = 581
    row_height = 13
    header_height = 18
    columns = [content_width * 0.35, content_width * 0.325, content_width * 0.325]
    _project_box(c, left, table_top - header_height, content_width, header_height, PROJECT_NAVY)
    headers = ["EVALUATION AREA", vendor_1_name.upper(), vendor_2_name.upper()]
    cursor = left
    for label, column_width in zip(headers, columns):
        _project_fit_line(c, label, cursor + 7, table_top - 11, column_width - 14, 5.7, 4.2, colors.white, True)
        cursor += column_width
    comparison_rows = [
        ("Quoted total", _project_money(vendor_1.grand_total, vendor_1.currency), _project_money(vendor_2.grand_total, vendor_2.currency)),
        ("Technical coverage", _project_coverage(technical, 1), _project_coverage(technical, 2)),
        ("BOQ deviations", _project_boq_deviations(boq, 1), _project_boq_deviations(boq, 2)),
        ("Delivery", _project_value(commercial, "Delivery timeline", 1), _project_value(commercial, "Delivery timeline", 2)),
        ("Warranty", _project_value(commercial, "Warranty", 1), _project_value(commercial, "Warranty", 2)),
        ("Installation", "Included" if vendor_1.installation_commissioning_included else "Excluded" if vendor_1.installation_commissioning_included is False else "Not specified", "Included" if vendor_2.installation_commissioning_included else "Excluded" if vendor_2.installation_commissioning_included is False else "Not specified"),
        ("Key exclusions", "; ".join(vendor_1.exclusions) or "None stated", "; ".join(vendor_2.exclusions) or "None stated"),
    ]
    current_y = table_top - header_height
    for row_index, row in enumerate(comparison_rows):
        current_y -= row_height
        _project_box(c, left, current_y, content_width, row_height, colors.white if row_index % 2 == 0 else PROJECT_PALE, PROJECT_LINE, 0.35)
        cursor = left
        for cell_index, (value, column_width) in enumerate(zip(row, columns)):
            _project_fit_line(c, value, cursor + 7, current_y + 4.1, column_width - 14, 6.1, 4.2, PROJECT_GREY if cell_index == 0 else PROJECT_TEXT, cell_index == 0)
            cursor += column_width

    _project_text(c, "NEEDS ATTENTION", left, 454, 7.1, PROJECT_GREY, True)
    attention_top = 442
    source_width = 152
    _project_box(c, left, attention_top - 18, content_width, 18, PROJECT_NAVY)
    _project_text(c, "FINDING, BUSINESS IMPACT AND REQUIRED ACTION", left + 8, attention_top - 11, 5.7, colors.white, True)
    _project_text(c, "EVIDENCE SOURCE", right - source_width + 8, attention_top - 11, 5.7, colors.white, True)
    attention_y = attention_top - 18
    critical = narrative.critical_findings[:4]
    for item in critical:
        attention_y -= 36
        high = item.severity == "High"
        fill = PROJECT_RED_PALE if high else PROJECT_AMBER_PALE if item.severity == "Medium" else PROJECT_PALE
        tone = PROJECT_RED if high else PROJECT_AMBER if item.severity == "Medium" else PROJECT_GREY
        _project_box(c, left, attention_y, content_width, 36, fill)
        _project_text(c, item.severity.upper(), left + 8, attention_y + 24, 5.2, tone, True)
        finding_width = content_width - source_width - 57
        _project_fit_line(c, f"{_project_question_vendor(item.vendor)}: {item.finding}", left + 49, attention_y + 25, finding_width, 6.3, 4.4, PROJECT_TEXT, True)
        _project_fit_line(c, f"Impact: {item.business_impact}", left + 49, attention_y + 16.5, finding_width, 5.7, 4.2, PROJECT_GREY)
        _project_fit_line(c, f"Action: {item.required_action}", left + 49, attention_y + 8, finding_width, 5.7, 4.2, PROJECT_GREY)
        source = _project_source_for_related(item.related_finding, all_findings)
        _project_fit_wrapped(c, source, right - source_width + 8, attention_y + 22, source_width - 16, 4, 5.7, 4.2, 1.16, PROJECT_GREY)
        _project_rule(c, left, attention_y, right, colors.white, 0.8)
    displayed_rows = len(critical)
    if not critical:
        attention_y -= 36
        displayed_rows = 1
        _project_box(c, left, attention_y, content_width, 36, PROJECT_PALE)
        _project_text(c, "No material exceptions were identified in the validated comparison.", left + 10, attention_y + 14, 6.5, PROJECT_GREY)

    section_shift = (4 - displayed_rows) * 36
    cost_label_y = 260 + section_shift
    cost_panel_y = 197 + section_shift
    _project_text(c, "COST OPTIMISATION", left, cost_label_y, 7.1, PROJECT_GREY, True)
    _project_box(c, left, cost_panel_y, content_width, 50, PROJECT_PALE_BLUE)
    _project_box(c, left, cost_panel_y, 3, 50, PROJECT_NAVY)
    if narrative.structured_cost_opportunities:
        opportunity = narrative.structured_cost_opportunities[0]
        _project_fit_line(c, f"{opportunity.vendor}: {opportunity.title}", left + 13, 231 + section_shift, content_width - 26, 7.2, 5.2, PROJECT_NAVY, True)
        _project_fit_line(c, f"Why: {opportunity.rationale}", left + 13, 218 + section_shift, content_width - 26, 6.2, 4.3, PROJECT_GREY)
        _project_fit_wrapped(c, f"Action: {opportunity.recommended_action} | Impact: {opportunity.estimated_impact}", left + 13, 207 + section_shift, content_width - 26, 2, 6.2, 4.3, 1.16, PROJECT_TEXT)
    else:
        _project_text(c, "No defensible cost opportunity was supported by the validated findings.", left + 13, 220 + section_shift, 6.5, PROJECT_GREY)

    _project_text(c, "PRIORITY VENDOR QUESTIONS", left, 180 + section_shift, 7.1, PROJECT_GREY, True)
    questions = _project_questions(narrative.vendor_clarification_questions)
    question_y = 163 + section_shift
    for number, question in enumerate(questions, 1):
        vendor_label, separator, detail = question.partition(":")
        if not separator:
            vendor_label, detail = "Both vendors", question
        _project_text(c, f"{number:02d}", left, question_y, 6.2, PROJECT_NAVY, True)
        _project_text(c, _project_question_vendor(vendor_label), left + 22, question_y, 5.8, PROJECT_NAVY, True)
        _project_fit_wrapped(c, detail.strip(), left + 116, question_y, content_width - 116, 2, 6.3, 4.5, 1.16, PROJECT_TEXT)
        question_y -= 20
    if not questions:
        _project_text(c, "No clarification questions were generated.", left, question_y, 6.5, PROJECT_GREY)

    decision_shift = section_shift / 2
    decision_y = 58 + decision_shift
    _project_box(c, left, decision_y, content_width, 46, PROJECT_PALE)
    _project_box(c, left, decision_y, 4, 46, PROJECT_NAVY)
    _project_text(c, "DECISION CONDITION", left + 13, 86 + decision_shift, 7.1, PROJECT_NAVY, True)
    condition = narrative.decision_conditions[0] if narrative.decision_conditions else narrative.evaluation_conclusion
    _project_fit_wrapped(c, condition, left + 118, 86 + decision_shift, content_width - 131, 3, 6.7, 4.8, 1.2, PROJECT_TEXT, True)

    _project_rule(c, left, 34, right, colors.HexColor("#56636B"), 0.8)
    _project_text(c, f"Generated {date.today().strftime('%d %b %Y')} | AI-assisted, human review required", left, 20, 6.5, colors.HexColor("#3F4A50"))
    _project_right(c, f"{len(filenames)} source documents | Page 1 of 1", right, 20, 6.5, colors.HexColor("#3F4A50"))
    c.showPage()
    c.save()
    return buffer.getvalue()


def build_po_invoice_pdf(
    po_filename: str,
    invoice_filename: str,
    purchase_order: PurchaseDocument,
    invoice: PurchaseDocument,
    findings: list[POInvoiceFinding],
) -> bytes:
    """Render a fixed-format cross-functional PO and invoice control report."""
    buffer = io.BytesIO()
    title = "Purchase Order and Invoice Control Report"
    subtitle = f"{purchase_order.po_number or po_filename} | {invoice.invoice_number or invoice_filename}"
    doc = _document(buffer, title, subtitle)
    mismatches = sum(item.status == "Mismatch" for item in findings)
    report_findings = [item for item in findings if item.status == "Mismatch"] or findings[:8]
    rows = [[Paragraph(label, CELL_HEAD) for label in ["FIELD / ITEM", "PO VALUE", "INVOICE VALUE", "STATUS", "SOURCE"]]]
    for item in report_findings:
        rows.append([
            Paragraph(_text(item.field_or_item), CELL),
            Paragraph(_text(item.po_value), CELL),
            Paragraph(_text(item.invoice_value), CELL),
            Paragraph(f"<b>{_text(item.status)}</b><br/><font color='#667580'>{_text(item.explanation)}</font>", CELL),
            Paragraph(_text(_source(item)), MUTED_SMALL),
        ])
    table = LongTable(rows, colWidths=[55 * mm, 42 * mm, 42 * mm, 52 * mm, CONTENT_W - 191 * mm], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F8FAFB")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for index, item in enumerate(report_findings, 1):
        background, foreground = _status_colors(item.status)
        style += [("BACKGROUND", (3, index), (3, index), background), ("TEXTCOLOR", (3, index), (3, index), foreground)]
    table.setStyle(TableStyle(style))
    story = [
        Spacer(1, 8 * mm),
        Paragraph(title, TITLE),
        Spacer(1, 6 * mm),
        Table(
            [[_metric("Checks completed", len(findings), "good"), _metric("Mismatches", mismatches, "risk" if mismatches else "good"), _metric("PO number", purchase_order.po_number or "Not specified"), _metric("Invoice number", invoice.invoice_number or "Not specified")]],
            colWidths=[CONTENT_W / 4] * 4,
            style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]),
        ),
        Spacer(1, 7 * mm),
        Paragraph("DISCREPANCIES REQUIRING REVIEW", SECTION),
        table,
        Spacer(1, 5 * mm),
        KeepTogether([
            Paragraph("REVIEW NOTE", SECTION),
            Paragraph(
                f"The control identified <b>{mismatches} mismatch(es)</b>. All flagged values require human validation before payment processing.",
                BODY,
            ),
        ]),
    ]
    doc.build(story, canvasmaker=doc._report_canvas)
    return buffer.getvalue()
