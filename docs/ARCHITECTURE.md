# Technical Architecture

## System objective

Document Intelligence is a lean AI-assisted procurement platform. It converts heterogeneous project and transaction documents into validated evidence, deterministic comparisons, management insights, and concise downloadable reports.

The application implements two workflows:

1. Techno-commercial evaluation of requirements, BOQ data, and two vendor quotations.
2. Purchase-order and supplier-invoice reconciliation.

## Architecture overview

```mermaid
flowchart LR
    A[HTML, CSS and JavaScript interface] --> B[FastAPI application]
    B --> C[PDF and spreadsheet extraction]
    C --> D[LangChain provider adapter]
    D --> E[Structured AI extraction]
    E --> F[Pydantic validation]
    F --> G[Deterministic comparison engine]
    G --> H[Grounded management narrative]
    G --> I[Fixed-format report renderer]
    H --> A
    I --> A
```

## Component responsibilities

| Component | Responsibility |
|---|---|
| `frontend/` | Responsive interface, file selection, workflow execution, result tables, and PDF downloads |
| `main.py` | HTTP routes, upload validation, static frontend delivery, and health status |
| `app/extractors.py` | Page-aware PDF text extraction and structured spreadsheet reading |
| `app/llm.py` | LangChain integration, provider selection, structured-output prompting, and retry handling |
| `app/models.py` | Pydantic schemas for documents, evidence, comparisons, and API responses |
| `app/comparison.py` | Deterministic technical, commercial, BOQ, PO, and invoice comparison rules |
| `app/service.py` | End-to-end workflow orchestration |
| `app/reports.py` | Conservative management narrative and report content preparation |
| `app/pdf_reports.py` | One-page professional PDF generation |

## Workflow 1: Techno-commercial evaluation

1. The user supplies a technical-requirements PDF, BOQ spreadsheet, and two quotations.
2. Text and spreadsheet rows are extracted with page or sheet markers.
3. The configured AI provider maps the source material into strict document schemas.
4. Pydantic validates types, required structures, and evidence references.
5. Python compares technical requirements, BOQ quantities, commercial values, delivery, warranty, exclusions, and scope.
6. The narrative model receives only validated findings and prepares concise management insights.
7. The API returns web-ready comparison data and a downloadable one-page PDF.

## Workflow 2: PO and invoice control

1. The user supplies a purchase order and supplier invoice.
2. Structured fields and line items are extracted and validated.
3. Deterministic rules compare references, vendor identity, descriptions, quantities, prices, taxes, and totals.
4. Each check is classified as Match, Mismatch, or Needs review.
5. The API returns structured web results and a one-page control report.

## AI and deterministic responsibility boundary

AI is used for document interpretation and concise narrative generation. Python remains responsible for arithmetic, status assignment, comparison rules, evidence preservation, and report layout. This separation reduces hallucination risk and keeps financial calculations reproducible.

When AI inference is unavailable, the bundled fictional text layouts can use a visible deterministic fallback. Missing document values remain missing and are never silently treated as compliant.

## API surface

| Endpoint | Purpose |
|---|---|
| `GET /health` | Service and provider status |
| `POST /project-intelligence` | Four-document techno-commercial evaluation |
| `POST /po-invoice-check` | Purchase-order and invoice reconciliation |
| `GET /` | Professional web interface |

## Data and security boundaries

- Uploaded documents are processed in memory and are not intentionally persisted.
- Individual uploads are limited to 15 MB.
- Provider credentials are loaded from environment variables and are not returned by the API.
- The repository contains only fictional organisations, vendors, documents, and financial values.
- Recommendations remain advisory and require human review.

## Current prototype limitations

- OCR for image-only scanned documents is outside the lean prototype scope.
- The application has no authentication or multi-tenant storage layer.
- Provider availability and free-tier rate limits can affect AI-backed extraction.
- The prototype compares two vendor quotations per project evaluation.
