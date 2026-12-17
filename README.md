# Document Intelligence

## Evidence-Driven Procurement Evaluation

An AI-powered platform that converts technical specifications, BOQs, vendor quotations, purchase orders, and invoices into structured, review-ready procurement evidence.

## Project demo

▶ **[Watch the complete 49-second project demonstration](./Document_Intelligence_Project_Demo.mp4)**

The video presents the website, runs both analysis workflows, reviews the structured web results, and shows the downloaded one-page reports.

[Download the MP4 directly](https://raw.githubusercontent.com/oneeka510-cmd/document-intelligence-procurement/main/Document_Intelligence_Project_Demo.mp4)

## Public prototype access

This project is presented as a controlled evaluation prototype. The public hosted version is limited to the bundled fictional sample documents. Arbitrary document uploads are intentionally not enabled in the hosted environment because each analysis uses third-party AI inference quota and because unreviewed business documents should not be transmitted through a public demonstration service.

The source code includes the complete document-upload workflow. Custom uploads are disabled only in the public demo and can be enabled in a controlled private deployment. This keeps the public demonstration reproducible, protects API usage, and avoids collecting external documents.
## Deploy the protected prototype

The included Render blueprint deploys the application in controlled public-demo mode. Only the bundled fictional samples are accepted, while custom uploads are blocked in both the interface and API.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/oneeka510-cmd/document-intelligence-procurement)

Render will request `GROQ_API_KEY` as a private environment secret during setup. Deployment details are available in the [deployment guide](docs/DEPLOYMENT.md).
## Submission package

The repository contains a complete, working assignment submission.

| Requirement | Evidence |
|---|---|
| Working application or prototype | FastAPI service with a professional browser interface and two functional workflows |
| Application demonstration | [Watch the recorded demonstration](Document_Intelligence_Project_Demo.mp4) |
| Source code or repository | Complete backend, frontend, workflow, report, and test source in this repository |
| Technical architecture | [Read the technical architecture](docs/ARCHITECTURE.md) |
| Deployment instructions | [Read the deployment guide](docs/DEPLOYMENT.md) |
| Sample outputs | [Review the sample inputs and outputs](docs/SAMPLE_OUTPUTS.md) |
| Supporting documentation | [Open the consolidated submission package](docs/SUBMISSION_PACKAGE.md) |
![One-page techno-commercial evaluation](frontend/sample-report-preview.png)

## Business value

Industrial procurement teams often compare complex project documents manually. Important differences can be spread across specification tables, BOQ spreadsheets, quotation pages, commercial exclusions, and payment documents. This increases review effort and the risk of missed scope, quantity, pricing, and compliance issues.

This prototype demonstrates how AI can accelerate that workflow without replacing procurement, finance, or engineering judgement.

| Business need | Platform capability |
|---|---|
| Compare vendor offers consistently | Side-by-side technical, commercial, and BOQ evaluation |
| Identify missing or conflicting scope | Explicit discrepancy and omission detection |
| Understand evaluated cost | Highlights exclusions, installation, delivery, warranty, and commercial premiums |
| Prepare vendor follow-ups | Generates vendor-specific clarification questions |
| Improve auditability | Interactive evidence drill-down with source filenames, pages or sheets, excerpts, and comparison rationale |
| Reduce payment-control risk | Detects PO and invoice quantity, price, and total mismatches |
| Communicate findings quickly | Produces a professional one-page PDF report |

## Workflow 1: Techno-commercial evaluation

The user uploads a technical-requirements PDF, BOQ spreadsheet, and two vendor quotation PDFs. The platform then:

1. extracts requirements, line items, prices, specifications, and commercial terms;
2. validates AI output with strict Pydantic schemas;
3. compares required and offered technical specifications;
4. reconciles BOQ quantities and units;
5. compares totals, delivery, warranty, installation scope, and exclusions;
6. identifies discrepancies, risks, and cost-optimisation opportunities;
7. generates questions addressed to the relevant vendor;
8. produces a one-page report with a provisional evidence-based recommendation.

The recommendation explains the tradeoff between technical completeness and commercial premium. It remains advisory and requires human review before award.

## Workflow 2: PO and invoice control

The cross-functional workflow compares a purchase order with a supplier invoice and flags:

- vendor or reference mismatches;
- missing line items;
- quantity and unit-price differences;
- line-total discrepancies;
- subtotal, tax, and grand-total differences.

The result supports procurement and finance review. It never approves or rejects payment automatically.

## How the intelligence works

```text
PDF / XLSX / CSV documents
        |
        +--> Page-aware text and spreadsheet extraction
        +--> LangChain + Groq structured LLM extraction
        +--> Pydantic validation and normalisation
        +--> Deterministic comparison and Decimal arithmetic
        +--> Grounded AI management narrative
        +--> Web results + one-page PDF report
```

- GPT-OSS extracts document meaning into validated structures.
- Qwen creates a concise narrative using only validated findings.
- Python owns discrepancy status, arithmetic, vendor-gap scoring, and report layout.
- Missing information remains missing and is never silently treated as compliant.
- Source references remain attached to important findings.

## Demonstrated outcome

The bundled fictional scenario detects missing filtration specifications, a conveyor quantity deviation, an omitted filtration package, commercial-scope differences, and PO and invoice mismatches. It explains which offer is more complete, highlights the cost tradeoff, and prepares follow-up questions for each vendor.

## Responsible-use boundaries

- Decision support only, not an automated procurement award.
- Findings require procurement or engineering review.
- Uploaded files are processed in memory and are not persisted.
- Sample organisations, specifications, vendors, and financial values are fictional.
- Scanned documents require a future OCR extension.

## Future extensions

- OCR for scanned drawings and quotations;
- multi-vendor evaluation;
- configurable scoring and approval workflows;
- ERP or procurement-suite integration;
- historical price benchmarking;
- role-based access and persistent audit history.