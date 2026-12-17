"""Professional fixed-format PDF reports built with ReportLab."""

from __future__ import annotations

import io
from datetime import date
from html import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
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
    """Render the fixed-format techno-commercial evaluation report."""
    vendor_names = f"{vendor_1.vendor_name or 'Vendor 1'} vs {vendor_2.vendor_name or 'Vendor 2'}"
    buffer = io.BytesIO()
    title = "Techno-Commercial Evaluation Report"
    doc = _document(buffer, title, vendor_names)
    issues = [item for item in [*technical, *boq] if item.status != "Compliant"]
    deviations = [item for item in boq if item.status == "Deviation"]
    left_width = (CONTENT_W - 5 * mm) * 0.64
    right_width = CONTENT_W - 5 * mm - left_width
    exceptions = [item for item in [*technical, *boq] if item.status != "Compliant"][:6]
    question_rows = [
        Paragraph(f"<b>{number}.</b> {_text(_clip(question, 190))}", SMALL)
        for number, question in enumerate(narrative.vendor_clarification_questions[:5], 1)
    ] or [Paragraph("No clarification questions were generated.", SMALL)]
    right_column = [
        _compact_notes("Key risks", narrative.key_risks, right_width, 2),
        Spacer(1, 2 * mm),
        _compact_notes("Potential cost optimisation", narrative.cost_optimisation_opportunities, right_width, 1),
        Spacer(1, 2 * mm),
        Paragraph("PRIORITY VENDOR QUESTIONS", SUBSECTION),
        *question_rows,
        Spacer(1, 2 * mm),
        Paragraph("EVALUATION CONCLUSION", SUBSECTION),
        Paragraph(_text(narrative.evaluation_conclusion), SMALL),
    ]
    left_column = [
        Paragraph("DISCREPANCIES AND TECHNICAL SPECIFICATIONS", SUBSECTION),
        Paragraph("Top exceptions only. Complete source-linked matrices remain available in the web results and API.", MUTED_SMALL),
        Spacer(1, 1.5 * mm),
        _exception_summary_table(exceptions, left_width),
        Spacer(1, 3 * mm),
        Paragraph("COMMERCIAL COMPARISON", SUBSECTION),
        _commercial_summary_table(commercial, left_width),
    ]
    story = [
        Spacer(1, 3 * mm),
        Paragraph(title, TITLE),
        Paragraph(f"{_text(project_name or 'Industrial procurement package review')} | <b>{_text(vendor_names)}</b>", BODY),
        Spacer(1, 3 * mm),
        Table(
            [[
                _metric("Documents reviewed", len(filenames), "good"),
                _metric("Requirements checked", len(technical), "good"),
                _metric("Review items", len(issues), "alert" if issues else "good"),
                _metric("BOQ deviations", len(deviations), "risk" if deviations else "good"),
            ]],
            colWidths=[CONTENT_W / 4] * 4,
            style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]),
        ),
        Spacer(1, 3 * mm),
        Table(
            [[Paragraph(_text(_clip(narrative.executive_summary, 300)), BODY)]],
            colWidths=[CONTENT_W],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), PANEL),
                ("LINEBEFORE", (0, 0), (0, -1), 3, TEAL),
                ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]),
        ),
        Spacer(1, 3 * mm),
        Table(
            [[left_column, "", right_column]],
            colWidths=[left_width, 5 * mm, right_width],
            hAlign="LEFT",
            style=TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]),
        ),
        Spacer(1, 2 * mm),
        Paragraph(
            "<b>Documents:</b> " + " | ".join(_text(name) for name in filenames),
            MUTED_SMALL,
        ),
    ]
    doc.build(story, canvasmaker=doc._report_canvas)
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
