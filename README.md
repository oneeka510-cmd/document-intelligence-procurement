# Industrial Project Intelligence Assistant

A personal AI engineering portfolio project for procurement and document intelligence. It
demonstrates grounded LLM extraction, deterministic business-rule validation, structured
reporting, and a professional web interface while preserving the original
`POST /analyze-document` endpoint.

> Demonstration only. All organisations, vendors, documents, specifications, and financial
> values are fictional and created for prototype evaluation.

## Workflows

### Project Intelligence

Upload a technical-requirements PDF, BOQ XLSX/CSV, and two vendor quotation PDFs. The app:

- extracts validated quotation and requirement data through LangChain and Groq;
- reads BOQ rows locally with deterministic Python;
- compares technical requirements, commercial terms, quantities, and units;
- keeps missing values missing and marks ambiguous values for review;
- includes source filename and page/sheet evidence;
- uses the configured LLM to generate a bounded executive summary, key risks, potential
  cost optimisation opportunities, and vendor clarification questions;
- generates a one-page, fixed-format PDF report without selecting a winning vendor.

### PO & Invoice Checker

Upload a purchase order PDF and supplier invoice PDF. The app compares vendor, reference,
line descriptions, quantities, unit prices, subtotals, taxes, and totals. It flags results
for human review and never approves or rejects payment.

## Architecture

```text
Uploaded PDF/XLSX/CSV
        |
        +--> PyMuPDF / pandas extraction with page and sheet markers
        |
        +--> LangChain ChatGroq structured extraction
        |
        +--> Pydantic validation
        |
        +--> Decimal-based Python comparisons and validated findings
        |
        +--> Grounded LLM management narrative
        |
        +--> HTML/CSS/JavaScript UI + one-page ReportLab PDF
```

The model extracts document meaning and writes management commentary only from validated
findings. Python performs matching, status assignment, arithmetic, and fixed PDF rendering.
No LangGraph, vector database, agent framework, authentication layer, or external database
is used.

## Setup

Python 3.11 to 3.13 is recommended.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create `.env` in this repository or its parent assignment folder:

```dotenv
GROQ_API_KEY=gsk_your_key
GROQ_MODEL_ID=openai/gpt-oss-20b
GROQ_NARRATIVE_MODEL_ID=qwen/qwen3.8-27b
ALLOW_DETERMINISTIC_FALLBACK=true
```

Groq is the primary provider. GPT-OSS performs document extraction, while a separate Qwen
model handles the short report narrative so the calls do not share one model's token quota.
Hugging Face remains an optional secondary provider through `HF_TOKEN`. Provider keys are
never returned by the API or printed by the application.

For the bundled demo, `ALLOW_DETERMINISTIC_FALLBACK=true` keeps both workflows runnable
when provider availability blocks inference. The application attempts LangChain extraction
first and surfaces a visible warning when fallback is used.

## Run

Start the FastAPI server, which serves both the API and the frontend:

```powershell
.\.venv\Scripts\uvicorn.exe main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the API interface.
Open `http://127.0.0.1:8000` for the professional web application.

## API routes

| Route | Purpose |
|---|---|
| `GET /health` | Service and provider-configuration status |
| `POST /project-intelligence` | Four-file project and vendor comparison |
| `POST /po-invoice-check` | Two-file PO/invoice validation |
| `POST /analyze-document` | Preserved original public-URL/OpenAI consistency endpoint |

The original endpoint still requires `OPENAI_API_KEY`; the two assignment workflows prefer
Groq and can optionally use Hugging Face.

## Fictional sample documents

The `sample_documents/` folder contains:

- `Asterion_Technical_Requirements.pdf`
- `Asterion_BOQ.xlsx`
- `Meridian_Quotation.pdf`
- `NovaProcess_Quotation.pdf`
- `Asterion_Purchase_Order.pdf`
- `Asterion_Supplier_Invoice.pdf`

They intentionally include an omitted BOQ item, a quotation quantity mismatch, a missing
technical parameter, installation-scope differences, and PO/invoice quantity and price
mismatches. Regenerate them with:

```powershell
.\.venv\Scripts\python.exe scripts\generate_samples.py
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests cover spreadsheet extraction, deterministic BOQ reconciliation, PO/invoice mismatch
detection, exact Decimal arithmetic, and API health. Live model extraction depends on the
configured provider account and is not called by the unit tests.

Build the deterministic sample reports with:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_sample_reports
```

With a configured provider, build an AI-backed sample evaluation with:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_live_demo_report
```

## Reliability boundaries

- Missing document values remain `null`/not specified.
- Scanned PDFs without extractable text are rejected with a readable error; OCR is outside
  this lean prototype.
- File uploads are limited to 15 MB each.
- Documents are processed in memory and are not persisted.
- Semantic matching is deliberately conservative and ambiguous cases remain “Needs review.”
- This is procurement decision support, not chemical/process-engineering advice.

## Project structure

```text
app/config.py       environment and demonstration notice
app/extractors.py   page-aware PDF and BOQ extraction
app/llm.py          LangChain provider selection and structured extraction
app/models.py       Pydantic document and result schemas
app/comparison.py   deterministic comparison and arithmetic
app/reports.py      report narrative and Markdown compatibility output
app/pdf_reports.py  fixed-format ReportLab PDF generation
app/service.py      workflow orchestration
main.py             FastAPI routes (including original endpoint)
frontend/           responsive HTML, CSS and JavaScript interface
scripts/            fictional sample-data generator
tests/              deterministic test suite
```

