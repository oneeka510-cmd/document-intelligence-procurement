"""Transparent deterministic fallback for the bundled text-based demo documents.

This is intentionally narrow. It keeps the prototype demonstrable when an inference
provider is unavailable, but it does not pretend to replace general LLM extraction.
"""

from __future__ import annotations

import re
from decimal import Decimal

from app.extractors import ExtractedDocument
from app.models import (
    Evidence,
    PurchaseDocument,
    PurchaseLine,
    Quotation,
    QuotationItem,
    Specification,
    TechnicalRequirement,
    TechnicalRequirements,
)


def _lines(document: ExtractedDocument) -> list[str]:
    return [line.strip() for page in document.pages for line in page.text.splitlines() if line.strip()]


def _evidence(document: ExtractedDocument, excerpt: str | None = None) -> Evidence:
    return Evidence(
        source_filename=document.filename,
        page=1,
        sheet=None,
        excerpt=excerpt,
    )


def _after(lines: list[str], prefix: str) -> str | None:
    prefix_lower = prefix.casefold()
    for line in lines:
        if line.casefold().startswith(prefix_lower):
            return line.split(":", 1)[1].strip() if ":" in line else None
    return None


def _money(lines: list[str], *prefixes: str) -> Decimal | None:
    for prefix in prefixes:
        value = _after(lines, prefix)
        if value:
            match = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?", value)
            if match:
                return Decimal(match.group(0).replace(",", ""))
    return None


def _section(lines: list[str], start: str, end: str) -> list[str]:
    try:
        start_index = lines.index(start) + 1
        end_index = lines.index(end, start_index)
    except ValueError as error:
        raise ValueError(f"Deterministic fallback could not locate section {start!r}") from error
    return lines[start_index:end_index]


def _table_rows(section: list[str]) -> list[list[str]]:
    headers = ["Item", "Description / specification", "Description", "Qty", "Unit", "Unit price", "Total"]
    while section and section[0] in headers:
        section = section[1:]
    if len(section) % 6:
        raise ValueError("Deterministic fallback found an unexpected six-column table layout")
    return [section[index : index + 6] for index in range(0, len(section), 6)]


def _specifications(description: str, document: ExtractedDocument) -> list[Specification]:
    patterns = [
        ("Nominal throughput", r"throughput\s+([\d.]+)\s*([^;]+)"),
        ("Motor power", r"motor\s+([\d.]+)\s*([^;]+)"),
        ("Filtration efficiency", r"filtration efficiency\s+([\d.]+)\s*(%)"),
        ("Filter area", r"filter area\s+([\d.]+)\s*([^;]+)"),
    ]
    output: list[Specification] = []
    for name, pattern in patterns:
        match = re.search(pattern, description, re.IGNORECASE)
        if match:
            output.append(
                Specification(
                    name=name,
                    value=match.group(1),
                    unit=match.group(2).strip(),
                    evidence=_evidence(document, description),
                )
            )
    if "magnetic and eddy-current" in description.casefold():
        output.append(
            Specification(
                name="Separation method",
                value="Magnetic and eddy-current",
                unit=None,
                evidence=_evidence(document, description),
            )
        )
    return output


def fallback_quotation(document: ExtractedDocument) -> Quotation:
    lines = _lines(document)
    first = lines[0]
    match = re.match(r"(.+?)(?:\s+[^\w]\s+|:\s+)Quotation\s+(\S+)", first)
    if not match:
        raise ValueError("Deterministic fallback supports the bundled quotation layout only")
    section = _section(lines, "Offered equipment", "Commercial summary")
    items: list[QuotationItem] = []
    for item_number, description, quantity, unit, unit_price, total in _table_rows(section):
        items.append(
            QuotationItem(
                item_number=item_number,
                description=description.split(";", 1)[0],
                quantity=Decimal(quantity),
                unit=unit,
                unit_price=Decimal(unit_price.replace(",", "")),
                total_price=Decimal(total.replace(",", "")),
                specifications=_specifications(description, document),
                evidence=_evidence(document, description),
            )
        )
    installation_text = _after(lines, "Installation and commissioning")
    included = None
    if installation_text:
        included = "included" in installation_text.casefold()
    exclusion = _after(lines, "Exclusion") or _after(lines, "Exclusions")
    additional = _money(lines, "Additional charges", "Freight")
    return Quotation(
        vendor_name=match.group(1).strip(),
        quotation_number=match.group(2),
        quotation_date=_after(lines, "Date"),
        currency=_after(lines, "Currency"),
        items=items,
        base_quotation_amount=_money(lines, "Base quotation"),
        additional_charges=additional,
        tax_amount=_money(lines, "Tax"),
        grand_total=_money(lines, "Grand total"),
        delivery_timeline=_after(lines, "Delivery"),
        warranty=_after(lines, "Warranty"),
        installation_commissioning_included=included,
        installation_commissioning_charge=(Decimal("0") if included and installation_text and "no additional" in installation_text.casefold() else None),
        exclusions=[exclusion] if exclusion else [],
        evidence=[_evidence(document, first)],
    )


def _split_required_value(text: str) -> tuple[str, str | None]:
    match = re.match(r"([\d.]+)\s*(.*)", text)
    if match:
        return match.group(1), match.group(2).strip() or None
    return text, None


def fallback_requirements(document: ExtractedDocument) -> TechnicalRequirements:
    lines = _lines(document)
    section = _section(lines, "Key requirements", "Safety note")
    for header in ["Equipment", "Requirement", "Required value"]:
        if section and section[0] == header:
            section.pop(0)
    if len(section) % 3:
        raise ValueError("Deterministic fallback found an unexpected requirements table layout")
    requirements: list[TechnicalRequirement] = []
    for index in range(0, len(section), 3):
        equipment, requirement, raw_value = section[index : index + 3]
        value, unit = _split_required_value(raw_value)
        requirements.append(
            TechnicalRequirement(
                requirement=requirement,
                required_value=value,
                unit=unit,
                applies_to=equipment,
                evidence=_evidence(document, f"{equipment}: {requirement} = {raw_value}"),
            )
        )
    project_index = lines.index("Project")
    return TechnicalRequirements(project_name=lines[project_index + 1], requirements=requirements)


def fallback_purchase_document(
    document: ExtractedDocument, document_type: str
) -> PurchaseDocument:
    lines = _lines(document)
    first = lines[0]
    section = _section(lines, "Line items", "Totals")
    items: list[PurchaseLine] = []
    for item_number, description, quantity, unit, unit_price, total in _table_rows(section):
        items.append(
            PurchaseLine(
                item_number=item_number,
                description=description,
                quantity=Decimal(quantity),
                unit=unit,
                unit_price=Decimal(unit_price.replace(",", "")),
                line_total=Decimal(total.replace(",", "")),
                evidence=_evidence(document, description),
            )
        )
    invoice_match = re.search(r"Invoice\s+(\S+)", first)
    if document_type == "purchase_order":
        vendor = lines[lines.index("Supplier") + 1]
        po_number = next((line for line in lines if line.startswith("PO-")), None)
    else:
        vendor = re.split(r"(?:\s+[^\w]\s+|:\s+)Invoice", first)[0].strip()
        po_number = _after(lines, "Purchase order")
    return PurchaseDocument(
        document_type=document_type,
        vendor_name=vendor,
        po_number=po_number,
        invoice_number=invoice_match.group(1) if invoice_match else None,
        currency=_after(lines, "Currency"),
        lines=items,
        subtotal=_money(lines, "Subtotal"),
        tax_amount=_money(lines, "Tax"),
        grand_total=_money(lines, "Grand total"),
        evidence=[_evidence(document, first)],
    )
