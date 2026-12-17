from pathlib import Path

from app.comparison import compare_boq, compare_commercial, compare_technical
from app.fallback import fallback_purchase_document, fallback_quotation, fallback_requirements
from app.extractors import extract_boq, extract_pdf
from app.models import ProjectReportNarrative
from app.reports import fallback_project_narrative, finalise_project_narrative


SAMPLES = Path(__file__).resolve().parents[1] / "sample_documents"


def document(name: str):
    path = SAMPLES / name
    return extract_pdf(path.read_bytes(), path.name)


def test_fallback_parses_bundled_project_documents():
    requirements = fallback_requirements(document("Asterion_Technical_Requirements.pdf"))
    meridian = fallback_quotation(document("Meridian_Quotation.pdf"))
    nova = fallback_quotation(document("NovaProcess_Quotation.pdf"))

    assert len(requirements.requirements) == 5
    assert len(meridian.items) == 4
    assert len(nova.items) == 5
    assert meridian.installation_commissioning_included is False
    assert nova.installation_commissioning_included is True


def test_fallback_parses_bundled_po_and_invoice():
    po = fallback_purchase_document(document("Asterion_Purchase_Order.pdf"), "purchase_order")
    invoice = fallback_purchase_document(document("Asterion_Supplier_Invoice.pdf"), "invoice")

    assert po.po_number == "PO-ACM-26017"
    assert invoice.invoice_number == "INV-NPE-9081"
    assert po.lines[1].quantity != invoice.lines[1].quantity
    assert po.lines[1].unit_price != invoice.lines[1].unit_price


def test_report_questions_name_vendor_and_conclusion_ends_at_sentence():
    requirements = fallback_requirements(document("Asterion_Technical_Requirements.pdf"))
    vendor_1 = fallback_quotation(document("Meridian_Quotation.pdf"))
    vendor_2 = fallback_quotation(document("NovaProcess_Quotation.pdf"))
    boq_path = SAMPLES / "Asterion_BOQ.xlsx"
    boq_items = extract_boq(boq_path.read_bytes(), boq_path.name)
    findings = [
        *compare_technical(requirements, vendor_1, vendor_2),
        *compare_commercial(vendor_1, vendor_2),
        *compare_boq(boq_items, vendor_1, vendor_2),
    ]
    narrative = ProjectReportNarrative(
        executive_summary="Summary.",
        key_risks=[],
        cost_optimisation_opportunities=[],
        vendor_clarification_questions=[
            "Please clarify filtration efficiency.",
            "Please clarify delivery timeline.",
            "Vendor 2 - Please confirm the warranty coverage.",
        ],
        evaluation_conclusion="Review is required before award. Extra copy is removed.",
    )

    result = finalise_project_narrative(
        narrative, findings, vendor_1, vendor_2
    )

    assert result.vendor_clarification_questions[0].startswith(
        "Meridian Industrial Systems:"
    )
    assert result.vendor_clarification_questions[1].startswith("Both vendors:")
    assert result.vendor_clarification_questions[2].startswith(
        "NovaProcess Engineering:"
    )
    assert result.executive_summary.startswith(
        "Based on current evidence, NovaProcess Engineering should be considered"
    )
    assert result.evaluation_conclusion == "Review is required before award."
    assert result.critical_findings
    assert result.structured_cost_opportunities
    assert result.decision_conditions
    assert any(
        question.startswith("Both vendors:")
        for question in result.vendor_clarification_questions
    )


def test_fallback_narrative_populates_management_report_sections():
    requirements = fallback_requirements(document("Asterion_Technical_Requirements.pdf"))
    vendor_1 = fallback_quotation(document("Meridian_Quotation.pdf"))
    vendor_2 = fallback_quotation(document("NovaProcess_Quotation.pdf"))
    boq_path = SAMPLES / "Asterion_BOQ.xlsx"
    boq_items = extract_boq(boq_path.read_bytes(), boq_path.name)
    technical = compare_technical(requirements, vendor_1, vendor_2)
    commercial = compare_commercial(vendor_1, vendor_2)
    boq = compare_boq(boq_items, vendor_1, vendor_2)

    result = finalise_project_narrative(
        fallback_project_narrative(technical, commercial, boq),
        [*technical, *commercial, *boq],
        vendor_1,
        vendor_2,
    )

    assert 1 <= len(result.critical_findings) <= 4
    assert 1 <= len(result.structured_cost_opportunities) <= 2
    assert result.decision_conditions
    assert any("NovaProcess Engineering:" in question for question in result.vendor_clarification_questions)
