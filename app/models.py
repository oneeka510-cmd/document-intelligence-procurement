"""Validated document and comparison schemas."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(StrictModel):
    source_filename: str = Field(description="Exact source filename")
    page: int | None = Field(description="One-based PDF page number, or null")
    sheet: str | None = Field(description="Spreadsheet sheet name, or null")
    excerpt: str | None = Field(description="Short supporting text, or null")


class Specification(StrictModel):
    name: str
    value: str | None
    unit: str | None
    evidence: Evidence


class QuotationItem(StrictModel):
    item_number: str | None
    description: str
    quantity: Decimal | None
    unit: str | None
    unit_price: Decimal | None
    total_price: Decimal | None
    specifications: list[Specification]
    evidence: Evidence


class Quotation(StrictModel):
    vendor_name: str | None
    quotation_number: str | None
    quotation_date: str | None
    currency: str | None
    items: list[QuotationItem]
    base_quotation_amount: Decimal | None
    additional_charges: Decimal | None
    tax_amount: Decimal | None
    grand_total: Decimal | None
    delivery_timeline: str | None
    warranty: str | None
    installation_commissioning_included: bool | None
    installation_commissioning_charge: Decimal | None
    exclusions: list[str]
    evidence: list[Evidence]


class TechnicalRequirement(StrictModel):
    requirement: str
    required_value: str | None
    unit: str | None
    applies_to: str | None
    evidence: Evidence


class TechnicalRequirements(StrictModel):
    project_name: str | None
    requirements: list[TechnicalRequirement]


class BOQItem(StrictModel):
    item_number: str | None
    description: str
    quantity: Decimal | None
    unit: str | None
    required_specification: str | None
    evidence: Evidence


class PurchaseLine(StrictModel):
    item_number: str | None
    description: str
    quantity: Decimal | None
    unit: str | None
    unit_price: Decimal | None
    line_total: Decimal | None
    evidence: Evidence


class PurchaseDocument(StrictModel):
    document_type: Literal["purchase_order", "invoice"]
    vendor_name: str | None
    po_number: str | None
    invoice_number: str | None
    currency: str | None
    lines: list[PurchaseLine]
    subtotal: Decimal | None
    tax_amount: Decimal | None
    grand_total: Decimal | None
    evidence: list[Evidence]


ComparisonStatus = Literal["Compliant", "Deviation", "Not specified", "Needs review"]
MatchStatus = Literal["Match", "Mismatch", "Not specified", "Needs review"]


class ComparisonFinding(StrictModel):
    category: str
    field_or_item: str
    expected_value: str | None
    vendor_1_value: str | None
    vendor_2_value: str | None
    status: ComparisonStatus
    explanation: str
    evidence: list[Evidence]


class POInvoiceFinding(StrictModel):
    field_or_item: str
    po_value: str | None
    invoice_value: str | None
    status: MatchStatus
    explanation: str
    evidence: list[Evidence]


class ReportInsight(StrictModel):
    title: str
    detail: str
    related_finding: str | None


class CriticalFindingNarrative(StrictModel):
    severity: Literal["High", "Medium", "Low"]
    vendor: str
    finding: str
    business_impact: str
    required_action: str
    related_finding: str


class CostOpportunityNarrative(StrictModel):
    vendor: str
    title: str
    rationale: str
    recommended_action: str
    estimated_impact: str
    related_finding: str | None


class ProjectReportNarrative(StrictModel):
    executive_summary: str
    key_risks: list[ReportInsight]
    cost_optimisation_opportunities: list[ReportInsight]
    vendor_clarification_questions: list[str]
    evaluation_conclusion: str
    critical_findings: list[CriticalFindingNarrative] = Field(default_factory=list)
    structured_cost_opportunities: list[CostOpportunityNarrative] = Field(default_factory=list)
    decision_conditions: list[str] = Field(default_factory=list)


class ProjectDocumentExtraction(StrictModel):
    project_name: str | None
    technical_requirements: list[TechnicalRequirement]
    vendor_1: Quotation
    vendor_2: Quotation


class ProjectAnalysis(StrictModel):
    extraction_warnings: list[str]
    requirements: TechnicalRequirements
    boq_items: list[BOQItem]
    vendor_1: Quotation
    vendor_2: Quotation
    technical_comparison: list[ComparisonFinding]
    commercial_comparison: list[ComparisonFinding]
    boq_findings: list[ComparisonFinding]
    ai_narrative: ProjectReportNarrative
    report_markdown: str
    report_pdf_base64: str


class POInvoiceAnalysis(StrictModel):
    extraction_warnings: list[str]
    purchase_order: PurchaseDocument
    invoice: PurchaseDocument
    findings: list[POInvoiceFinding]
    report_markdown: str
    report_pdf_base64: str

