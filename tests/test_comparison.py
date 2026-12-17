from decimal import Decimal

from app.comparison import compare_boq, compare_po_invoice, validate_line_arithmetic
from app.models import BOQItem, Evidence, PurchaseDocument, PurchaseLine, Quotation, QuotationItem


def evidence(filename: str) -> Evidence:
    return Evidence(source_filename=filename, page=1, sheet=None, excerpt="test")


def quotation(filename: str, items: list[QuotationItem]) -> Quotation:
    return Quotation(
        vendor_name=filename,
        quotation_number=None,
        quotation_date=None,
        currency="INR",
        items=items,
        base_quotation_amount=None,
        additional_charges=None,
        tax_amount=None,
        grand_total=None,
        delivery_timeline=None,
        warranty=None,
        installation_commissioning_included=None,
        installation_commissioning_charge=None,
        exclusions=[],
        evidence=[evidence(filename)],
    )


def quote_item(description: str, quantity: str, unit: str, filename: str) -> QuotationItem:
    return QuotationItem(
        item_number=None,
        description=description,
        quantity=Decimal(quantity),
        unit=unit,
        unit_price=None,
        total_price=None,
        specifications=[],
        evidence=evidence(filename),
    )


def test_boq_flags_missing_and_quantity_mismatch():
    boq = [
        BOQItem(
            item_number="1",
            description="Feed conveyor system",
            quantity=Decimal("2"),
            unit="unit",
            required_specification=None,
            evidence=evidence("boq.xlsx"),
        )
    ]
    first = quotation("first.pdf", [quote_item("Feed conveyor system", "1", "unit", "first.pdf")])
    second = quotation("second.pdf", [])

    finding = compare_boq(boq, first, second)[0]

    assert finding.status == "Deviation"
    assert finding.expected_value == "2 units"
    assert finding.vendor_1_value == "1 unit"
    assert "quantity differs" in finding.explanation
    assert "omits" in finding.explanation


def purchase_document(document_type: str, quantity: str, unit_price: str) -> PurchaseDocument:
    line_total = Decimal(quantity) * Decimal(unit_price)
    return PurchaseDocument(
        document_type=document_type,
        vendor_name="NovaProcess Engineering",
        po_number="PO-1",
        invoice_number="INV-1" if document_type == "invoice" else None,
        currency="INR",
        lines=[
            PurchaseLine(
                item_number="1",
                description="Feed conveyor system",
                quantity=Decimal(quantity),
                unit="unit",
                unit_price=Decimal(unit_price),
                line_total=line_total,
                evidence=evidence(f"{document_type}.pdf"),
            )
        ],
        subtotal=line_total,
        tax_amount=Decimal("0"),
        grand_total=line_total,
        evidence=[evidence(f"{document_type}.pdf")],
    )


def test_po_invoice_flags_quantity_and_price():
    po = purchase_document("purchase_order", "2", "750000")
    invoice = purchase_document("invoice", "1", "800000")

    findings = compare_po_invoice(po, invoice)
    mismatches = [finding.field_or_item for finding in findings if finding.status == "Mismatch"]

    assert any("quantity" in field for field in mismatches)
    assert any("unit price" in field for field in mismatches)


def test_decimal_arithmetic_is_exact():
    document = purchase_document("purchase_order", "2", "750000")
    assert validate_line_arithmetic(document.lines, Decimal("1500000")) is True

