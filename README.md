# Document Intelligence

## Evidence-Driven Procurement Evaluation

An AI-powered platform that converts technical specifications, BOQs, vendor quotations, purchase orders, and invoices into structured, review-ready procurement evidence.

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
| Improve auditability | Preserves source filename and page or sheet evidence |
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
        +--> Web results + one-page ReportLab PDF
```

- GPT-OSS extracts document meaning into validated structures.
- Qwen creates a concise narrative using only validated findings.
- Python owns discrepancy status, arithmetic, vendor-gap scoring, and report layout.
- Missing information remains missing and is never silently treated as compliant.
- Source references remain attached to important findings.

## Demonstrated outcome

The bundled fictional scenario detects missing filtration specifications, a conveyor quantity deviation, an omitted filtration package, commercial-scope differences, and PO and invoice mismatches. It explains which offer is more complete, highlights the cost tradeoff, and prepares follow-up questions for each vendor.

## Technology

FastAPI, LangChain, Groq, Pydantic, PyMuPDF, pandas, openpyxl, ReportLab, HTML, CSS, JavaScript, and pytest.

## Run locally

Python 3.11 to 3.13 is recommended.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create `.env` from `.env.example`:

```dotenv
GROQ_API_KEY=gsk_your_key
GROQ_MODEL_ID=openai/gpt-oss-20b
GROQ_NARRATIVE_MODEL_ID=qwen/qwen3.8-27b
ALLOW_DETERMINISTIC_FALLBACK=true
```

Start the application:

```powershell
.\.venv\Scripts\uvicorn.exe main:app --reload
```

- Application: `http://127.0.0.1:8000`
- API documentation: `http://127.0.0.1:8000/docs`

Select **Load fictional samples** to run both workflows immediately.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite covers extraction helpers, BOQ reconciliation, Decimal arithmetic, vendor-scoped questions, evidence normalisation, PO and invoice matching, static assets, and API health.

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