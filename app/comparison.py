"""Deterministic matching, arithmetic, and comparison rules."""

from __future__ import annotations

import re
from decimal import Decimal
from difflib import SequenceMatcher
from typing import Iterable

from app.models import (
    BOQItem,
    ComparisonFinding,
    Evidence,
    POInvoiceFinding,
    PurchaseDocument,
    PurchaseLine,
    Quotation,
    QuotationItem,
    TechnicalRequirement,
    TechnicalRequirements,
)


def _normalise(value: object | None) -> str | None:
    if value is None:
        return None
    return " ".join(str(value).casefold().split())


def _display(value: object | None) -> str | None:
    return None if value is None else str(value)


def _quantity_display(quantity: Decimal | None, unit: str | None) -> str:
    if quantity is None:
        return f"Quantity not specified ({unit})" if unit else "Quantity not specified"
    quantity_text = format(quantity.normalize(), "f")
    unit_text = (unit or "").strip()
    if unit_text.casefold() in {"unit", "set"} and quantity != Decimal("1"):
        unit_text += "s"
    return f"{quantity_text} {unit_text}".strip()


def _similarity(left: str, right: str) -> float:
    left_norm = _normalise(left) or ""
    right_norm = _normalise(right) or ""
    if left_norm in right_norm or right_norm in left_norm:
        return 1.0
    left_tokens = set(re.findall(r"[a-z0-9]+", left_norm))
    right_tokens = set(re.findall(r"[a-z0-9]+", right_norm))
    token_score = len(left_tokens & right_tokens) / max(1, len(left_tokens | right_tokens))
    return max(SequenceMatcher(None, left_norm, right_norm).ratio(), token_score)


def _best_match(description: str, items: Iterable) -> object | None:
    candidates = [(item, _similarity(description, item.description)) for item in items]
    if not candidates:
        return None
    item, score = max(candidates, key=lambda candidate: candidate[1])
    return item if score >= 0.48 else None


def _evidence(*values: object | None) -> list[Evidence]:
    output: list[Evidence] = []
    for value in values:
        item_evidence = getattr(value, "evidence", None)
        if isinstance(item_evidence, Evidence):
            output.append(item_evidence)
    return output


def _offered_requirement(
    requirement: TechnicalRequirement, quotation: Quotation
) -> tuple[str | None, QuotationItem | None]:
    search_text = requirement.applies_to or requirement.requirement
    item = _best_match(search_text, quotation.items)
    if item is None:
        return None, None
    if not item.specifications:
        return None, item
    specification = max(
        item.specifications,
        key=lambda candidate: _similarity(requirement.requirement, candidate.name),
    )
    if _similarity(requirement.requirement, specification.name) < 0.30:
        return None, item
    value = specification.value
    if value is not None and specification.unit:
        value = f"{value} {specification.unit}"
    return value, item


def compare_technical(
    requirements: TechnicalRequirements, vendor_1: Quotation, vendor_2: Quotation
) -> list[ComparisonFinding]:
    findings: list[ComparisonFinding] = []
    for requirement in requirements.requirements:
        value_1, item_1 = _offered_requirement(requirement, vendor_1)
        value_2, item_2 = _offered_requirement(requirement, vendor_2)
        required = requirement.required_value
        if required is not None and requirement.unit:
            required = f"{required} {requirement.unit}"
        values = [value_1, value_2]
        if not any(values):
            status = "Not specified"
            explanation = "Neither quotation clearly states this requirement."
        elif not all(values):
            status = "Not specified"
            explanation = "At least one quotation does not clearly state the requested parameter."
        elif required and all(_normalise(value) == _normalise(required) for value in values):
            status = "Compliant"
            explanation = "Both stated values exactly match the extracted requirement."
        elif required:
            status = "Needs review"
            explanation = "Stated values differ from the requirement or use wording needing human review."
        else:
            status = "Needs review"
            explanation = "No exact required value was stated; the offered values are shown for review."
        findings.append(
            ComparisonFinding(
                category="Technical",
                field_or_item=requirement.requirement,
                expected_value=required,
                vendor_1_value=value_1,
                vendor_2_value=value_2,
                status=status,
                explanation=explanation,
                evidence=[requirement.evidence, *_evidence(item_1, item_2)],
            )
        )
    return findings


def compare_commercial(vendor_1: Quotation, vendor_2: Quotation) -> list[ComparisonFinding]:
    fields = [
        ("Base quotation amount", "base_quotation_amount"),
        ("Additional charges", "additional_charges"),
        ("Tax amount", "tax_amount"),
        ("Grand total", "grand_total"),
        ("Delivery timeline", "delivery_timeline"),
        ("Warranty", "warranty"),
        ("Installation/commissioning included", "installation_commissioning_included"),
        ("Installation/commissioning charge", "installation_commissioning_charge"),
        ("Exclusions", "exclusions"),
    ]
    findings: list[ComparisonFinding] = []
    for label, attribute in fields:
        left = getattr(vendor_1, attribute)
        right = getattr(vendor_2, attribute)
        if isinstance(left, list):
            left = "; ".join(left) or None
        if isinstance(right, list):
            right = "; ".join(right) or None
        if left is None and right is None:
            status = "Not specified"
            explanation = "Neither quotation states this commercial field."
        else:
            status = "Needs review"
            explanation = "Commercial values are presented without choosing a preferred vendor."
        findings.append(
            ComparisonFinding(
                category="Commercial",
                field_or_item=label,
                expected_value=None,
                vendor_1_value=_display(left),
                vendor_2_value=_display(right),
                status=status,
                explanation=explanation,
                evidence=vendor_1.evidence[:1] + vendor_2.evidence[:1],
            )
        )
    return findings


def _boq_vendor_value(boq_item: BOQItem, quotation: Quotation) -> tuple[str | None, QuotationItem | None]:
    match = _best_match(boq_item.description, quotation.items)
    if match is None:
        return None, None
    value = _quantity_display(match.quantity, match.unit)
    return value, match


def compare_boq(
    boq_items: list[BOQItem], vendor_1: Quotation, vendor_2: Quotation
) -> list[ComparisonFinding]:
    findings: list[ComparisonFinding] = []
    for boq_item in boq_items:
        value_1, item_1 = _boq_vendor_value(boq_item, vendor_1)
        value_2, item_2 = _boq_vendor_value(boq_item, vendor_2)
        expected = _quantity_display(boq_item.quantity, boq_item.unit)
        problems: list[str] = []
        for label, item in (("Vendor 1", item_1), ("Vendor 2", item_2)):
            if item is None:
                problems.append(f"{label} omits the BOQ item")
                continue
            if boq_item.quantity is not None and item.quantity != boq_item.quantity:
                problems.append(f"{label} quantity differs")
            if boq_item.unit and _normalise(item.unit) != _normalise(boq_item.unit):
                problems.append(f"{label} unit differs")
        findings.append(
            ComparisonFinding(
                category="BOQ",
                field_or_item=boq_item.description,
                expected_value=expected,
                vendor_1_value=value_1,
                vendor_2_value=value_2,
                status="Deviation" if problems else "Compliant",
                explanation="; ".join(problems) if problems else "Both quotations match the BOQ quantity and unit.",
                evidence=[boq_item.evidence, *_evidence(item_1, item_2)],
            )
        )
    return findings


def _match_status(left: object | None, right: object | None) -> tuple[str, str]:
    if left is None or right is None:
        return "Not specified", "The value is missing from one or both documents."
    if _normalise(left) == _normalise(right):
        return "Match", "Values match exactly after normalising case and whitespace."
    return "Mismatch", "Values differ and require human review."


def compare_po_invoice(po: PurchaseDocument, invoice: PurchaseDocument) -> list[POInvoiceFinding]:
    findings: list[POInvoiceFinding] = []
    for label, attribute in [
        ("Vendor name", "vendor_name"),
        ("PO number", "po_number"),
        ("Currency", "currency"),
        ("Subtotal", "subtotal"),
        ("Tax amount", "tax_amount"),
        ("Grand total", "grand_total"),
    ]:
        left = getattr(po, attribute)
        right = getattr(invoice, attribute)
        status, explanation = _match_status(left, right)
        findings.append(
            POInvoiceFinding(
                field_or_item=label,
                po_value=_display(left),
                invoice_value=_display(right),
                status=status,
                explanation=explanation,
                evidence=po.evidence[:1] + invoice.evidence[:1],
            )
        )
    for po_line in po.lines:
        invoice_line = _best_match(po_line.description, invoice.lines)
        if invoice_line is None:
            findings.append(
                POInvoiceFinding(
                    field_or_item=po_line.description,
                    po_value="Present",
                    invoice_value=None,
                    status="Mismatch",
                    explanation="The PO line was not found on the invoice.",
                    evidence=[po_line.evidence],
                )
            )
            continue
        for field_label, attribute in [
            ("quantity", "quantity"),
            ("unit price", "unit_price"),
            ("line total", "line_total"),
        ]:
            left = getattr(po_line, attribute)
            right = getattr(invoice_line, attribute)
            status, explanation = _match_status(left, right)
            findings.append(
                POInvoiceFinding(
                    field_or_item=f"{po_line.description}: {field_label}",
                    po_value=_display(left),
                    invoice_value=_display(right),
                    status=status,
                    explanation=explanation,
                    evidence=[po_line.evidence, invoice_line.evidence],
                )
            )
    return findings


def validate_line_arithmetic(lines: Iterable, stated_total: Decimal | None) -> bool | None:
    """Exact Decimal arithmetic helper used by tests and future UI warnings."""
    totals = [line.line_total for line in lines]
    if stated_total is None or not totals or any(value is None for value in totals):
        return None
    return sum(totals, Decimal("0")) == stated_total
