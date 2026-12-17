"""LangChain structured extraction with Groq primary and HF secondary."""

from __future__ import annotations

import os
import json
import re
import time
from typing import TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from pydantic import BaseModel

from app.config import (
    configured_ai_provider,
    groq_api_key,
    groq_model,
    groq_narrative_model,
    huggingface_model,
    huggingface_token,
)
from app.extractors import ExtractedDocument
from app.models import (
    ComparisonFinding,
    ProjectDocumentExtraction,
    ProjectReportNarrative,
    PurchaseDocument,
    Quotation,
    TechnicalRequirements,
)


SchemaT = TypeVar("SchemaT", bound=BaseModel)


SYSTEM_INSTRUCTIONS = """You extract procurement data from supplied document text.
Never guess or infer a missing value. Use null for missing scalar values and [] for
missing lists. Preserve currencies, units, identifiers, and wording. Every important
value must carry evidence using the exact source filename and one-based page marker
provided in the text. Do not provide engineering advice or calculate unstated values.
All input documents are fictional demonstration material."""


def _normalise_dashes(value):
    """Keep generated copy compatible with the product's ASCII punctuation style."""
    if isinstance(value, str):
        for character in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"):
            value = value.replace(character, "-")
        return value
    if isinstance(value, list):
        return [_normalise_dashes(item) for item in value]
    if isinstance(value, dict):
        return {key: _normalise_dashes(item) for key, item in value.items()}
    return value


def _json_result(chat: BaseChatModel, messages: list) -> dict:
    response = chat.bind(response_format={"type": "json_object"}).invoke(messages)
    content = response.content
    if not isinstance(content, str):
        content = json.dumps(content)
    content = content.strip()
    if content.startswith("```"):
        content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    payload = json.loads(content)
    if isinstance(payload, list) and len(payload) == 1 and isinstance(payload[0], dict):
        payload = payload[0]
    if not isinstance(payload, dict):
        raise ValueError("AI provider returned JSON with a non-object root")
    return payload


def _json_result_with_rate_retry(chat: BaseChatModel, messages: list) -> dict:
    for attempt in range(4):
        try:
            return _json_result(chat, messages)
        except Exception as error:
            if attempt == 3:
                raise
            match = re.search(
                r"try again in ([0-9.]+)s", str(error), re.IGNORECASE
            )
            if match:
                time.sleep(min(float(match.group(1)) + 1.5, 30.0))
            elif millisecond_match := re.search(
                r"try again in ([0-9.]+)ms", str(error), re.IGNORECASE
            ):
                time.sleep(
                    min(float(millisecond_match.group(1)) / 1000 + 0.5, 30.0)
                )
            elif "validate json" in str(error).casefold() or "json_validate_failed" in str(
                error
            ).casefold():
                time.sleep(0.5)
            elif minute_match := re.search(
                r"try again in ([0-9.]+)m", str(error), re.IGNORECASE
            ):
                time.sleep(min(float(minute_match.group(1)) * 60 + 1.5, 30.0))
            elif any(
                marker in str(error).casefold()
                for marker in (
                    "rate limit",
                    "429",
                    "timeout",
                    "timed out",
                    "connection",
                    "service unavailable",
                    "internal server error",
                    "502",
                    "503",
                    "504",
                )
            ):
                time.sleep(min(2 ** attempt, 8))
            else:
                raise
    raise RuntimeError("JSON generation retry loop ended unexpectedly")


def _first_evidence(value):
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _normalise_project_payload(payload: dict) -> dict:
    project_name = payload.get("project_name")
    if isinstance(project_name, dict):
        payload["project_name"] = project_name.get("value")
    if "technical_requirements" not in payload and "requirements" in payload:
        payload["technical_requirements"] = payload.pop("requirements")
    for requirement in payload.get("technical_requirements") or []:
        requirement["evidence"] = _first_evidence(requirement.get("evidence"))
    for vendor_key in ("vendor_1", "vendor_2"):
        vendor = payload.get(vendor_key) or {}
        for field in (
            "base_quotation_amount",
            "additional_charges",
            "tax_amount",
            "grand_total",
            "installation_commissioning_charge",
        ):
            if isinstance(vendor.get(field), str):
                vendor[field] = vendor[field].replace(",", "")
        for item in vendor.get("items") or []:
            for field in ("quantity", "unit_price", "total_price"):
                if isinstance(item.get(field), str):
                    item[field] = item[field].replace(",", "")
            item["evidence"] = _first_evidence(item.get("evidence"))
            for specification in item.get("specifications") or []:
                specification["evidence"] = _first_evidence(
                    specification.get("evidence")
                )
    return payload


def _normalise_purchase_payload(payload: dict) -> dict:
    for field in ("subtotal", "tax_amount", "grand_total"):
        if isinstance(payload.get(field), str):
            payload[field] = payload[field].replace(",", "")
    for line in payload.get("lines") or []:
        for field in ("quantity", "unit_price", "line_total"):
            if isinstance(line.get(field), str):
                line[field] = line[field].replace(",", "")
        line["evidence"] = _first_evidence(line.get("evidence"))
    return payload


def is_huggingface_configured() -> bool:
    return bool(huggingface_token())


def is_groq_configured() -> bool:
    return bool(groq_api_key())


def is_ai_configured() -> bool:
    return configured_ai_provider() is not None


def _chat_model(
    max_tokens: int = 1600, groq_model_id: str | None = None
) -> tuple[BaseChatModel, str]:
    provider = configured_ai_provider()
    if provider == "groq":
        return (
            ChatGroq(
                model=groq_model_id or groq_model(),
                api_key=groq_api_key(),
                temperature=0,
                max_tokens=max_tokens,
                timeout=180,
                max_retries=1,
            ),
            "Groq",
        )

    token = huggingface_token()
    if token:
        os.environ.setdefault("HUGGINGFACEHUB_API_TOKEN", token)
        endpoint = HuggingFaceEndpoint(
            repo_id=huggingface_model(),
            provider="auto",
            task="text-generation",
            max_new_tokens=4096,
            do_sample=False,
            timeout=180,
            huggingfacehub_api_token=token,
        )
        return (
            ChatHuggingFace(llm=endpoint, temperature=0, max_tokens=4096),
            "Hugging Face",
        )

    raise RuntimeError(
        "No AI provider key is configured. Set GROQ_API_KEY, or optionally HF_TOKEN."
    )


def _extract(document: ExtractedDocument, schema: type[SchemaT], task: str) -> SchemaT:
    content = document.for_llm()
    if not content.strip():
        raise ValueError(f"No readable content found in {document.filename}")
    provider_name = "AI provider"
    try:
        chat, provider_name = _chat_model()
        structured_kwargs = {"method": "json_schema"}
        if provider_name == "Groq":
            structured_kwargs["strict"] = True
        structured = chat.with_structured_output(schema, **structured_kwargs)
        result = structured.invoke(
            [
                SystemMessage(content=SYSTEM_INSTRUCTIONS),
                HumanMessage(content=f"{task}\n\nDOCUMENT TEXT:\n{content}"),
            ]
        )
    except Exception as error:
        raise RuntimeError(
            f"{provider_name} extraction failed for {document.filename}: {error}"
        ) from error
    if isinstance(result, schema):
        return result
    return schema.model_validate(result)


def extract_quotation(document: ExtractedDocument) -> Quotation:
    return _extract(
        document,
        Quotation,
        "Extract the quotation header, every priced line, explicitly stated technical "
        "specifications, commercial totals, delivery, warranty, installation scope, and exclusions.",
    )


def extract_requirements(document: ExtractedDocument) -> TechnicalRequirements:
    return _extract(
        document,
        TechnicalRequirements,
        "Extract only explicit, vendor-comparable technical requirements. Keep each requirement "
        "small and identify the equipment or scope it applies to.",
    )


def extract_purchase_document(
    document: ExtractedDocument, document_type: str
) -> PurchaseDocument:
    content = document.for_llm()
    if not content.strip():
        raise ValueError(f"No readable content found in {document.filename}")
    provider_name = "AI provider"
    try:
        chat, provider_name = _chat_model(max_tokens=1600)
        schema = json.dumps(PurchaseDocument.model_json_schema())
        payload = _json_result_with_rate_retry(
            chat,
            [
                SystemMessage(content=SYSTEM_INSTRUCTIONS),
                HumanMessage(
                    content=(
                        f"Extract this {document_type.replace('_', ' ')} header, every line "
                        f"item, and all stated totals. Set document_type exactly to "
                        f"{document_type!r}. Return one JSON object matching this schema: "
                        f"{schema}\n\nDOCUMENT TEXT:\n{content}"
                    )
                ),
            ],
        )
        result = PurchaseDocument.model_validate(
            _normalise_purchase_payload(payload)
        )
    except Exception as error:
        raise RuntimeError(
            f"{provider_name} extraction failed for {document.filename}: {error}"
        ) from error
    if result.document_type != document_type:
        result = result.model_copy(update={"document_type": document_type})
    return result


def extract_project_documents(
    technical_document: ExtractedDocument,
    vendor_1_document: ExtractedDocument,
    vendor_2_document: ExtractedDocument,
) -> ProjectDocumentExtraction:
    """Extract the complete project set in one quota-efficient structured call."""
    documents = "\n\n".join(
        [
            "TECHNICAL REQUIREMENTS:\n" + technical_document.for_llm(),
            "VENDOR 1 QUOTATION:\n" + vendor_1_document.for_llm(),
            "VENDOR 2 QUOTATION:\n" + vendor_2_document.for_llm(),
        ]
    )
    provider_name = "AI provider"
    try:
        chat, provider_name = _chat_model(max_tokens=4200)
        schema = json.dumps(ProjectDocumentExtraction.model_json_schema())
        messages = [
            SystemMessage(content=SYSTEM_INSTRUCTIONS),
            HumanMessage(
                content=(
                    "Extract the technical requirements and both vendor quotations into "
                    "their matching fields. Keep vendor 1 and vendor 2 separate. Extract "
                    "every priced line, explicitly stated specification, commercial total, "
                    "delivery term, warranty, installation scope, and exclusion. For a "
                    "requirement such as 'Nominal throughput 1.5 t/h', set requirement to "
                    "'Nominal throughput', required_value to '1.5', unit to 't/h', and "
                    "applies_to to the equipment name. Return one JSON object matching this "
                    f"schema exactly: {schema}\n\n"
                    + documents
                )
            ),
        ]
        validation_error = None
        for validation_attempt in range(2):
            result = _json_result_with_rate_retry(chat, messages)
            try:
                return ProjectDocumentExtraction.model_validate(
                    _normalise_project_payload(result)
                )
            except Exception as error:
                validation_error = error
                if validation_attempt == 0:
                    time.sleep(0.75)
        raise validation_error or RuntimeError("Project extraction validation failed")
    except Exception as error:
        raise RuntimeError(f"{provider_name} project extraction failed: {error}") from error


def generate_project_narrative(
    project_name: str | None,
    vendor_1: Quotation,
    vendor_2: Quotation,
    technical: list[ComparisonFinding],
    commercial: list[ComparisonFinding],
    boq: list[ComparisonFinding],
) -> ProjectReportNarrative:
    """Generate bounded management commentary from already validated findings."""
    commercial_fields = {
        "Grand total",
        "Delivery timeline",
        "Warranty",
        "Installation/commissioning included",
        "Exclusions",
    }
    payload = {
        "project_name": project_name,
        "vendors": [vendor_1.vendor_name, vendor_2.vendor_name],
        "counts": {
            "technical_requirements": len(technical),
            "technical_review_items": sum(
                item.status != "Compliant" for item in technical
            ),
            "boq_items": len(boq),
            "boq_deviations": sum(item.status == "Deviation" for item in boq),
        },
        "technical_findings": [
            item.model_dump(mode="json", exclude={"evidence"}) for item in technical
            if item.status != "Compliant"
        ],
        "commercial_findings": [
            item.model_dump(mode="json", exclude={"evidence"}) for item in commercial
            if item.field_or_item in commercial_fields
        ],
        "boq_findings": [
            item.model_dump(mode="json", exclude={"evidence"}) for item in boq
            if item.status != "Compliant"
        ],
    }
    provider_name = "AI provider"
    try:
        chat, provider_name = _chat_model(
            max_tokens=1200, groq_model_id=groq_narrative_model()
        )
        schema = json.dumps(ProjectReportNarrative.model_json_schema())
        result = _json_result_with_rate_retry(
            chat,
            [
                SystemMessage(
                    content=(
                        "You are a cautious procurement analyst writing a concise "
                        "techno-commercial evaluation. Use only the supplied validated "
                        "findings. Never invent prices, savings, specifications, compliance, "
                        "or evidence. Cost opportunities must be framed as actions to verify, "
                        "not guaranteed savings. Do not select a winning vendor. Use plain "
                        "professional English and short sentences. Business impacts and actions "
                        "must remain grounded in the supplied finding."
                    )
                ),
                HumanMessage(
                    content=(
                        "Prepare the structured management narrative for this report. Every "
                        "risk and opportunity must name a supplied related finding where "
                        "possible. Ask specific questions that a buyer can send to vendors. "
                        "The executive summary must state which vendor should be considered "
                        "based on current evidence, or state that both are insufficient. "
                        "Start each question with Vendor 1, Vendor 2, or Both vendors. Keep the "
                        "evaluation conclusion to one complete sentence of no more than 30 words. "
                        "Return at most 2 key risks, 2 cost opportunities, 4 critical findings, "
                        "4 questions, and 2 decision conditions. For every critical finding, copy "
                        "related_finding exactly from a supplied field_or_item and provide a short "
                        "business impact and required action. Keep each finding under 14 words, "
                        "each business impact under 16 words, and each required action under 16 words. "
                        "Every sentence must be complete. Never use ellipses or truncate text. "
                        "For structured cost opportunities, "
                        "use 'Impact not yet quantifiable' unless the supplied values support an "
                        "exact calculation. Questions must be vendor-specific and actionable. "
                        f"Return one JSON object matching this schema exactly: {schema}\n\n"
                        + json.dumps(payload, ensure_ascii=True)
                    )
                ),
            ],
        )
    except Exception as error:
        raise RuntimeError(f"{provider_name} report narrative failed: {error}") from error
    try:
        narrative = ProjectReportNarrative.model_validate(_normalise_dashes(result))
    except Exception as error:
        raise RuntimeError(
            f"{provider_name} report narrative validation failed: {error}"
        ) from error
    return narrative.model_copy(
        update={
            "key_risks": narrative.key_risks[:4],
            "cost_optimisation_opportunities": narrative.cost_optimisation_opportunities[:3],
            "vendor_clarification_questions": narrative.vendor_clarification_questions[:5],
            "critical_findings": narrative.critical_findings[:4],
            "structured_cost_opportunities": narrative.structured_cost_opportunities[:2],
            "decision_conditions": narrative.decision_conditions[:2],
        }
    )

