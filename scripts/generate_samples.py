"""Generate the fictional assignment documents with intentional differences."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "sample_documents"
NOTICE = (
    "DEMONSTRATION ONLY. All organisations, vendors, documents, specifications, "
    "and financial values are fictional and created for prototype evaluation."
)


def _pdf(path: Path, title: str, sections: list[tuple[str, object]]) -> None:
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 4 * mm)]
    story.append(Paragraph(NOTICE, styles["Italic"]))
    story.append(Spacer(1, 5 * mm))
    for heading, content in sections:
        story.append(Paragraph(heading, styles["Heading2"]))
        if isinstance(content, list):
            table = Table(content, repeatRows=1, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE6F1")),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(table)
        else:
            for line in str(content).split("\n"):
                story.append(Paragraph(line, styles["BodyText"]))
        story.append(Spacer(1, 4 * mm))
    SimpleDocTemplate(
        str(path), pagesize=A4, rightMargin=14 * mm, leftMargin=14 * mm,
        topMargin=14 * mm, bottomMargin=14 * mm,
    ).build(story)


def generate() -> None:
    OUTPUT.mkdir(exist_ok=True)
    _pdf(
        OUTPUT / "Asterion_Technical_Requirements.pdf",
        "Asterion Circular Materials Pvt. Ltd.: Technical Requirements",
        [
            ("Project", "Lithium-Ion Battery Recycling Facility: Equipment Package Procurement"),
            (
                "Key requirements",
                [
                    ["Equipment", "Requirement", "Required value"],
                    ["Battery shredder", "Nominal throughput", "1.5 t/h"],
                    ["Battery shredder", "Motor power", "110 kW"],
                    ["Dust collection unit", "Filtration efficiency", "99%"],
                    ["Material separator", "Separation method", "Magnetic and eddy-current"],
                    ["Filtration package", "Filter area", "80 m²"],
                ],
            ),
            ("Safety note", "For document-intelligence demonstration only; not process-engineering advice."),
        ],
    )

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Equipment BOQ"
    sheet.append(["Item No", "Equipment Description", "Required Quantity", "Unit", "Required Specification"])
    rows = [
        ["1", "Battery shredder", 1, "set", "1.5 t/h; 110 kW"],
        ["2", "Feed conveyor system", 2, "unit", "Variable speed"],
        ["3", "Dust collection unit", 1, "set", "99% filtration efficiency"],
        ["4", "Material separation equipment", 1, "set", "Magnetic and eddy-current"],
        ["5", "Filtration package", 1, "set", "80 m² filter area"],
    ]
    for row in rows:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DCE6F1")
    sheet.append([])
    sheet.append([NOTICE])
    sheet.column_dimensions["B"].width = 34
    sheet.column_dimensions["E"].width = 34
    workbook.save(OUTPUT / "Asterion_BOQ.xlsx")

    _pdf(
        OUTPUT / "Meridian_Quotation.pdf",
        "Meridian Industrial Systems: Quotation MIS-Q-1042",
        [
            ("Quotation details", "Date: 10 December 2026\nCurrency: INR"),
            (
                "Offered equipment",
                [
                    ["Item", "Description / specification", "Qty", "Unit", "Unit price", "Total"],
                    ["1", "Battery shredder; throughput 1.5 t/h; motor 110 kW", "1", "set", "5,000,000", "5,000,000"],
                    ["2", "Feed conveyor system; variable speed", "1", "unit", "1,200,000", "1,200,000"],
                    ["3", "Dust collection unit; filtration efficiency not stated", "1", "set", "2,000,000", "2,000,000"],
                    ["4", "Material separator; magnetic and eddy-current", "1", "set", "2,300,000", "2,300,000"],
                ],
            ),
            (
                "Commercial summary",
                "Base quotation: INR 10,500,000\nFreight: INR 200,000\nTax (18%): INR 1,926,000\nGrand total: INR 12,626,000",
            ),
            (
                "Terms",
                "Delivery: 12 weeks from order\nWarranty: 12 months from dispatch\nInstallation and commissioning: excluded\nExclusion: filtration package is not included.",
            ),
        ],
    )

    _pdf(
        OUTPUT / "NovaProcess_Quotation.pdf",
        "NovaProcess Engineering: Quotation NPE-778",
        [
            ("Quotation details", "Date: 11 December 2026\nCurrency: INR"),
            (
                "Offered equipment",
                [
                    ["Item", "Description / specification", "Qty", "Unit", "Unit price", "Total"],
                    ["1", "Battery shredder; throughput 1.5 t/h; motor 110 kW", "1", "set", "5,300,000", "5,300,000"],
                    ["2", "Feed conveyor system; variable speed", "2", "unit", "750,000", "1,500,000"],
                    ["3", "Dust collection unit; filtration efficiency 99%", "1", "set", "2,200,000", "2,200,000"],
                    ["4", "Material separator; magnetic and eddy-current", "1", "set", "2,400,000", "2,400,000"],
                    ["5", "Filtration package; filter area 80 m²", "1", "set", "1,100,000", "1,100,000"],
                ],
            ),
            (
                "Commercial summary",
                "Base quotation: INR 12,500,000\nAdditional charges: INR 0\nTax (18%): INR 2,250,000\nGrand total: INR 14,750,000",
            ),
            (
                "Terms",
                "Delivery: 16 weeks from order\nWarranty: 24 months from commissioning\nInstallation and commissioning: included at no additional charge\nExclusions: civil works and electrical cabling outside package boundary.",
            ),
        ],
    )

    _pdf(
        OUTPUT / "Asterion_Purchase_Order.pdf",
        "Asterion Circular Materials Pvt. Ltd.: Purchase Order PO-ACM-26017",
        [
            ("Supplier", "NovaProcess Engineering\nCurrency: INR"),
            (
                "Line items",
                [
                    ["Item", "Description", "Qty", "Unit", "Unit price", "Total"],
                    ["1", "Battery shredder", "1", "set", "5,000,000", "5,000,000"],
                    ["2", "Feed conveyor system", "2", "unit", "750,000", "1,500,000"],
                ],
            ),
            ("Totals", "Subtotal: INR 6,500,000\nTax (18%): INR 1,170,000\nGrand total: INR 7,670,000"),
        ],
    )

    _pdf(
        OUTPUT / "Asterion_Supplier_Invoice.pdf",
        "NovaProcess Engineering: Invoice INV-NPE-9081",
        [
            ("Reference", "Purchase order: PO-ACM-26017\nCurrency: INR"),
            (
                "Line items",
                [
                    ["Item", "Description", "Qty", "Unit", "Unit price", "Total"],
                    ["1", "Battery shredder", "1", "set", "5,000,000", "5,000,000"],
                    ["2", "Feed conveyor system", "1", "unit", "800,000", "800,000"],
                ],
            ),
            ("Totals", "Subtotal: INR 5,800,000\nTax (18%): INR 1,044,000\nGrand total: INR 6,844,000"),
        ],
    )
    print(f"Generated sample documents in {OUTPUT}")


if __name__ == "__main__":
    generate()
