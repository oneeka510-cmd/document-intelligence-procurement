"""Build deterministic sample PDFs for local visual review."""

from pathlib import Path

from app.comparison import compare_boq, compare_commercial, compare_po_invoice, compare_technical
from app.extractors import extract_boq, extract_pdf
from app.fallback import fallback_purchase_document, fallback_quotation, fallback_requirements
from app.pdf_reports import build_po_invoice_pdf, build_project_pdf
from app.reports import fallback_project_narrative, finalise_project_narrative


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "sample_documents"
OUTPUT = ROOT / "output" / "pdf"


def _pdf(name: str):
    path = SAMPLES / name
    return extract_pdf(path.read_bytes(), path.name)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    requirements = fallback_requirements(_pdf("Asterion_Technical_Requirements.pdf"))
    vendor_1 = fallback_quotation(_pdf("Meridian_Quotation.pdf"))
    vendor_2 = fallback_quotation(_pdf("NovaProcess_Quotation.pdf"))
    boq_path = SAMPLES / "Asterion_BOQ.xlsx"
    boq_items = extract_boq(boq_path.read_bytes(), boq_path.name)
    technical = compare_technical(requirements, vendor_1, vendor_2)
    commercial = compare_commercial(vendor_1, vendor_2)
    boq = compare_boq(boq_items, vendor_1, vendor_2)
    narrative = fallback_project_narrative(technical, commercial, boq)
    narrative = finalise_project_narrative(
        narrative, [*technical, *commercial, *boq], vendor_1, vendor_2
    )
    project_pdf = build_project_pdf(
        [
            "Asterion_Technical_Requirements.pdf",
            "Asterion_BOQ.xlsx",
            "Meridian_Quotation.pdf",
            "NovaProcess_Quotation.pdf",
        ],
        requirements.project_name,
        vendor_1,
        vendor_2,
        technical,
        commercial,
        boq,
        narrative,
    )
    (OUTPUT / "sample_techno_commercial_evaluation.pdf").write_bytes(project_pdf)

    purchase_order = fallback_purchase_document(
        _pdf("Asterion_Purchase_Order.pdf"), "purchase_order"
    )
    invoice = fallback_purchase_document(
        _pdf("Asterion_Supplier_Invoice.pdf"), "invoice"
    )
    invoice_pdf = build_po_invoice_pdf(
        "Asterion_Purchase_Order.pdf",
        "Asterion_Supplier_Invoice.pdf",
        purchase_order,
        invoice,
        compare_po_invoice(purchase_order, invoice),
    )
    (OUTPUT / "sample_po_invoice_control.pdf").write_bytes(invoice_pdf)


if __name__ == "__main__":
    main()
