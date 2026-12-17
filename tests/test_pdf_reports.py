from pathlib import Path

import pymupdf

from app.comparison import compare_boq, compare_commercial, compare_technical
from app.extractors import extract_boq, extract_pdf
from app.fallback import fallback_quotation, fallback_requirements
from app.pdf_reports import build_project_pdf
from app.reports import fallback_project_narrative, finalise_project_narrative


SAMPLES = Path(__file__).resolve().parents[1] / "sample_documents"


def _pdf(name: str):
    path = SAMPLES / name
    return extract_pdf(path.read_bytes(), path.name)


def test_management_report_is_one_page_portrait_with_decision_sections():
    requirements = fallback_requirements(_pdf("Asterion_Technical_Requirements.pdf"))
    vendor_1 = fallback_quotation(_pdf("Meridian_Quotation.pdf"))
    vendor_2 = fallback_quotation(_pdf("NovaProcess_Quotation.pdf"))
    boq_path = SAMPLES / "Asterion_BOQ.xlsx"
    boq_items = extract_boq(boq_path.read_bytes(), boq_path.name)
    technical = compare_technical(requirements, vendor_1, vendor_2)
    commercial = compare_commercial(vendor_1, vendor_2)
    boq = compare_boq(boq_items, vendor_1, vendor_2)
    narrative = finalise_project_narrative(
        fallback_project_narrative(technical, commercial, boq),
        [*technical, *commercial, *boq],
        vendor_1,
        vendor_2,
    )
    payload = build_project_pdf(
        ["requirements.pdf", "boq.xlsx", "vendor_1.pdf", "vendor_2.pdf"],
        requirements.project_name,
        vendor_1,
        vendor_2,
        technical,
        commercial,
        boq,
        narrative,
    )

    document = pymupdf.open(stream=payload, filetype="pdf")
    assert len(document) == 1
    page = document[0]
    assert page.rect.height > page.rect.width
    text = page.get_text()
    for heading in (
        "MANAGEMENT CONCLUSION",
        "VENDOR COMPARISON",
        "NEEDS ATTENTION",
        "COST OPTIMISATION",
        "PRIORITY VENDOR QUESTIONS",
        "DECISION CONDITION",
    ):
        assert heading in text
    assert "Meridian" in text
    assert "NovaProcess" in text
    assert "Page 1 of 1" in text
    assert "..." not in text
    assert "\u2026" not in text

    compact_payload = build_project_pdf(
        ["requirements.pdf", "boq.xlsx", "vendor_1.pdf", "vendor_2.pdf"],
        requirements.project_name,
        vendor_1,
        vendor_2,
        technical,
        commercial,
        boq,
        narrative.model_copy(
            update={"critical_findings": narrative.critical_findings[:2]}
        ),
    )
    compact_document = pymupdf.open(stream=compact_payload, filetype="pdf")
    assert len(compact_document) == 1
    cost_heading = next(
        word for word in compact_document[0].get_text("words") if word[4] == "COST"
    )
    assert cost_heading[1] < 540
