"""End-to-end orchestration for both assignment workflows."""

from __future__ import annotations

import base64

from app.comparison import (
    compare_boq,
    compare_commercial,
    compare_po_invoice,
    compare_technical,
)
from app.extractors import extract_boq, extract_pdf
from app.config import deterministic_fallback_enabled
from app.fallback import (
    fallback_purchase_document,
    fallback_quotation,
    fallback_requirements,
)
from app.llm import (
    extract_purchase_document,
    extract_project_documents,
    generate_project_narrative,
)
from app.models import POInvoiceAnalysis, ProjectAnalysis, TechnicalRequirements
from app.pdf_reports import build_po_invoice_pdf, build_project_pdf
from app.reports import (
    fallback_project_narrative,
    finalise_project_narrative,
    po_invoice_report,
    project_report,
)


def analyze_project(
    technical_pdf: bytes,
    technical_filename: str,
    boq_data: bytes,
    boq_filename: str,
    vendor_1_pdf: bytes,
    vendor_1_filename: str,
    vendor_2_pdf: bytes,
    vendor_2_filename: str,
) -> ProjectAnalysis:
    technical_document = extract_pdf(technical_pdf, technical_filename)
    vendor_1_document = extract_pdf(vendor_1_pdf, vendor_1_filename)
    vendor_2_document = extract_pdf(vendor_2_pdf, vendor_2_filename)
    warnings: list[str] = []
    try:
        extracted = extract_project_documents(
            technical_document, vendor_1_document, vendor_2_document
        )
        requirements = TechnicalRequirements(
            project_name=extracted.project_name,
            requirements=extracted.technical_requirements,
        )
        vendor_1 = extracted.vendor_1
        vendor_2 = extracted.vendor_2
    except RuntimeError as error:
        if not deterministic_fallback_enabled():
            raise
        requirements = fallback_requirements(technical_document)
        vendor_1 = fallback_quotation(vendor_1_document)
        vendor_2 = fallback_quotation(vendor_2_document)
        warnings.append(
            "The AI extraction service was temporarily unavailable after automatic retries. "
            "The validated sample parser completed this demonstration instead."
        )
    boq_items = extract_boq(boq_data, boq_filename)

    technical = compare_technical(requirements, vendor_1, vendor_2)
    commercial = compare_commercial(vendor_1, vendor_2)
    boq = compare_boq(boq_items, vendor_1, vendor_2)
    try:
        narrative = generate_project_narrative(
            requirements.project_name,
            vendor_1,
            vendor_2,
            technical,
            commercial,
            boq,
        )
    except RuntimeError as error:
        narrative = fallback_project_narrative(technical, commercial, boq)
        warnings.append(
            "AI report narrative was temporarily unavailable after automatic retries. "
            "Validated findings were used to create a conservative fallback narrative."
        )
    narrative = finalise_project_narrative(
        narrative,
        [*technical, *commercial, *boq],
        vendor_1,
        vendor_2,
    )
    report = project_report(
        [technical_filename, boq_filename, vendor_1_filename, vendor_2_filename],
        vendor_1,
        vendor_2,
        technical,
        commercial,
        boq,
        narrative,
    )
    report_pdf = build_project_pdf(
        [technical_filename, boq_filename, vendor_1_filename, vendor_2_filename],
        requirements.project_name,
        vendor_1,
        vendor_2,
        technical,
        commercial,
        boq,
        narrative,
    )
    return ProjectAnalysis(
        extraction_warnings=warnings,
        requirements=requirements,
        boq_items=boq_items,
        vendor_1=vendor_1,
        vendor_2=vendor_2,
        technical_comparison=technical,
        commercial_comparison=commercial,
        boq_findings=boq,
        ai_narrative=narrative,
        report_markdown=report,
        report_pdf_base64=base64.b64encode(report_pdf).decode("ascii"),
    )


def analyze_po_invoice(
    po_pdf: bytes,
    po_filename: str,
    invoice_pdf: bytes,
    invoice_filename: str,
) -> POInvoiceAnalysis:
    po_document = extract_pdf(po_pdf, po_filename)
    invoice_document = extract_pdf(invoice_pdf, invoice_filename)
    warnings: list[str] = []
    try:
        purchase_order = extract_purchase_document(po_document, "purchase_order")
        invoice = extract_purchase_document(invoice_document, "invoice")
    except RuntimeError as error:
        if not deterministic_fallback_enabled():
            raise
        purchase_order = fallback_purchase_document(po_document, "purchase_order")
        invoice = fallback_purchase_document(invoice_document, "invoice")
        warnings.append(
            "The AI extraction service was temporarily unavailable after automatic retries. "
            "The validated sample parser completed this demonstration instead."
        )
    findings = compare_po_invoice(purchase_order, invoice)
    report = po_invoice_report(
        po_filename, invoice_filename, purchase_order, invoice, findings
    )
    report_pdf = build_po_invoice_pdf(
        po_filename, invoice_filename, purchase_order, invoice, findings
    )
    return POInvoiceAnalysis(
        extraction_warnings=warnings,
        purchase_order=purchase_order,
        invoice=invoice,
        findings=findings,
        report_markdown=report,
        report_pdf_base64=base64.b64encode(report_pdf).decode("ascii"),
    )

