# Sample Inputs and Outputs

All sample organisations, vendors, specifications, and financial values are fictional.

## Demonstration video

[Watch the complete project demonstration](../Document_Intelligence_Project_Demo.mp4)

The video shows the website, both workflows, structured browser results, and both downloaded reports.

## Workflow 1 outputs

- [AI-backed techno-commercial evaluation](../output/pdf/ai_techno_commercial_evaluation.pdf)
- [Deterministic sample evaluation](../output/pdf/sample_techno_commercial_evaluation.pdf)
- [Report preview](../frontend/sample-report-preview.png)

The sample evaluation demonstrates:

- side-by-side technical specification comparison;
- missing specification detection;
- BOQ quantity and scope discrepancies;
- commercial and delivery differences;
- cost-optimisation opportunities;
- vendor-specific clarification questions;
- an evidence-based provisional conclusion.

## Workflow 2 output

- [PO and invoice control report](../output/pdf/sample_po_invoice_control.pdf)

The control report demonstrates quantity, unit-price, subtotal, tax, and grand-total reconciliation with explicit mismatch findings.

## Bundled input documents

| Document | Purpose |
|---|---|
| `Asterion_Technical_Requirements.pdf` | Required technical parameters |
| `Asterion_BOQ.xlsx` | Required project quantities and units |
| `Meridian_Quotation.pdf` | Vendor quotation 1 |
| `NovaProcess_Quotation.pdf` | Vendor quotation 2 |
| `Asterion_Purchase_Order.pdf` | Purchase-order evidence |
| `Asterion_Supplier_Invoice.pdf` | Supplier-invoice evidence |

The inputs are available in [`sample_documents/`](../sample_documents/).
