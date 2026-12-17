"""FastAPI service for analyzing a public image or document with GPT."""

import hashlib
import hmac
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

load_dotenv()

from matcher import analyze_document_with_gpt, is_configured
from app.config import DEMO_NOTICE, configured_ai_provider, public_demo_mode
from app.llm import is_ai_configured, is_groq_configured, is_huggingface_configured
from app.models import POInvoiceAnalysis, ProjectAnalysis
from app.service import analyze_po_invoice, analyze_project


PROJECT_ROOT = Path(__file__).resolve().parent


CONDITION_PROMPT_EXAMPLE = """Check whether this document meets ALL of these conditions: (1) it is a bunker delivery note [look for words like bunker analysis, bunker fuel, and use your own reasoning - not only these exact words]; (2) date of commencement/starting is 29 Nov 2020 [+-24 hours is okay][date can be written in different languages such as Mei for May so check in different languages] (3) The quantity/BDN figure is 35 [only slight rounding off is acceptable]"""


app = FastAPI(
    title="Document and Image Analysis API",
    description=(
        "Document consistency plus fictional procurement comparison workflows. "
        + DEMO_NOTICE
    ),
    version="2.0.0",
)


class AnalyzeDocumentRequest(BaseModel):
    url: str = Field(
        ...,
        description="Publicly accessible URL of the image or document to analyze.",
        examples=[
            "https://example.com/Records/BunkerReceipt/BunkerReceipt-84pdf"
        ],
    )
    prompt: str = Field(
        ...,
        min_length=1,
        description=(
            "Instructions for GPT describing what to find, match, extract, or "
            "verify in the supplied image/document."
        ),
        examples=[CONDITION_PROMPT_EXAMPLE],
    )


class AnalyzeDocumentResponse(BaseModel):
    path: str = Field(description="URL path beginning with the Records segment.")
    verdict: bool = Field(
        description=(
            "True when the requested condition is satisfied or verification "
            "passes; otherwise false."
        )
    )
    unmatched: str = Field(
        default="",
        description="Reasons for conditions that were not matched, separated by ';'. Empty string when verdict is true.",
    )


def _records_path(url: str) -> str:
    """Return the decoded URL path beginning at its Records segment."""
    path = unquote(urlparse(url).path).lstrip("/")
    segments = path.split("/")
    try:
        records_index = segments.index("Records")
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail="The URL path must contain a 'Records' segment.",
        ) from error
    return "/".join(segments[records_index:])


@app.post("/analyze-document", response_model=AnalyzeDocumentResponse)
def analyze_document(request: AnalyzeDocumentRequest) -> AnalyzeDocumentResponse:
    """Analyze an image or document using the caller's custom prompt.

    The example prompt in the request schema demonstrates how to list multiple
    required document conditions. Replace those conditions for each document
    type or workflow. The verdict is true only when all requested conditions
    are visibly satisfied.
    """
    if not is_configured():
        raise HTTPException(
            status_code=500,
            detail="OPENAI_API_KEY is not configured on the server.",
        )

    try:
        path = _records_path(request.url)
        verdict, unmatched_reasons = analyze_document_with_gpt(request.url, request.prompt)
        return AnalyzeDocumentResponse(
            path=path,
            verdict=verdict,
            unmatched="; ".join(unmatched_reasons),
        )
    except HTTPException:
        # Already the right status code/message (e.g. 422 from _records_path) -
        # re-raise as-is instead of letting it fall into the generic 500 below.
        raise
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(
            status_code=500, detail=f"Could not process document: {error}"
        ) from error


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "ai_provider": configured_ai_provider(),
        "groq_configured": is_groq_configured(),
        "huggingface_configured": is_huggingface_configured(),
        "openai_configured": is_configured(),
        "public_demo_mode": public_demo_mode(),
    }


async def _read_upload(
    upload: UploadFile,
    allowed_extensions: set[str],
    public_sample_name: str,
) -> tuple[bytes, str]:
    filename = upload.filename or "uploaded-file"
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in allowed_extensions:
        allowed = ", ".join(sorted(allowed_extensions))
        raise HTTPException(status_code=422, detail=f"{filename}: expected one of {allowed}")
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=422, detail=f"{filename} is empty")
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"{filename} exceeds the 15 MB demo limit")
    if public_demo_mode():
        sample_path = PROJECT_ROOT / "sample_documents" / public_sample_name
        expected_data = sample_path.read_bytes()
        supplied_digest = hashlib.sha256(data).digest()
        expected_digest = hashlib.sha256(expected_data).digest()
        if filename != public_sample_name or not hmac.compare_digest(
            supplied_digest, expected_digest
        ):
            raise HTTPException(
                status_code=403,
                detail=(
                    "The public prototype accepts only its bundled fictional "
                    "sample documents. Custom uploads are disabled."
                ),
            )
    return data, filename


@app.post("/project-intelligence", response_model=ProjectAnalysis)
async def project_intelligence(
    technical_requirements: UploadFile = File(...),
    boq: UploadFile = File(...),
    vendor_quotation_1: UploadFile = File(...),
    vendor_quotation_2: UploadFile = File(...),
) -> ProjectAnalysis:
    """Extract and compare technical requirements, BOQ, and two quotations."""
    if not is_ai_configured():
        raise HTTPException(status_code=500, detail="No AI provider key is configured")
    technical_data, technical_name = await _read_upload(
        technical_requirements, {".pdf"}, "Asterion_Technical_Requirements.pdf"
    )
    boq_data, boq_name = await _read_upload(
        boq, {".xlsx", ".csv"}, "Asterion_BOQ.xlsx"
    )
    vendor_1_data, vendor_1_name = await _read_upload(
        vendor_quotation_1, {".pdf"}, "Meridian_Quotation.pdf"
    )
    vendor_2_data, vendor_2_name = await _read_upload(
        vendor_quotation_2, {".pdf"}, "NovaProcess_Quotation.pdf"
    )
    try:
        return await run_in_threadpool(
            analyze_project,
            technical_data,
            technical_name,
            boq_data,
            boq_name,
            vendor_1_data,
            vendor_1_name,
            vendor_2_data,
            vendor_2_name,
        )
    except (ValueError, RuntimeError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/po-invoice-check", response_model=POInvoiceAnalysis)
async def po_invoice_check(
    purchase_order: UploadFile = File(...),
    supplier_invoice: UploadFile = File(...),
) -> POInvoiceAnalysis:
    """Extract a purchase order and invoice and flag deterministic mismatches."""
    if not is_ai_configured():
        raise HTTPException(status_code=500, detail="No AI provider key is configured")
    po_data, po_name = await _read_upload(
        purchase_order, {".pdf"}, "Asterion_Purchase_Order.pdf"
    )
    invoice_data, invoice_name = await _read_upload(
        supplier_invoice, {".pdf"}, "Asterion_Supplier_Invoice.pdf"
    )
    try:
        return await run_in_threadpool(
            analyze_po_invoice, po_data, po_name, invoice_data, invoice_name
        )
    except (ValueError, RuntimeError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


app.mount(
    "/static",
    StaticFiles(directory=PROJECT_ROOT / "frontend"),
    name="frontend-assets",
)
app.mount(
    "/samples",
    StaticFiles(directory=PROJECT_ROOT / "sample_documents"),
    name="sample-documents",
)


@app.get("/", include_in_schema=False)
def frontend() -> FileResponse:
    """Serve the professional HTML/CSS/JavaScript application."""
    return FileResponse(PROJECT_ROOT / "frontend" / "index.html")
