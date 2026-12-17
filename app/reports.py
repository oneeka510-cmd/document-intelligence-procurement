"""Report narrative helpers and Markdown compatibility output."""

from __future__ import annotations

import re

from app.models import (
    ComparisonFinding,
    CostOpportunityNarrative,
    CriticalFindingNarrative,
    POInvoiceFinding,
    ProjectReportNarrative,
    PurchaseDocument,
    Quotation,
    ReportInsight,
)


def _critical_impact(finding: ComparisonFinding) -> str:
    if finding.category == "BOQ":
        return "The scope variance may affect capacity and evaluated cost."
    if finding.status == "Not specified":
        return "Compliance and price completeness cannot be confirmed."
    if finding.category == "Commercial":
        return "The offers are not yet comparable on a common commercial basis."
    return "The offered value requires technical confirmation before the quotation can be treated as compliant."


def _critical_action(finding: ComparisonFinding) -> str:
    if finding.category == "BOQ":
        return "Request a revised offer matching the complete BOQ scope."
    if finding.status == "Not specified":
        return "Obtain signed confirmation and a supporting datasheet."
    return "Obtain written clarification and reflect the confirmed position in the revised offer."


def _critical_from_findings(findings: list[ComparisonFinding]) -> list[CriticalFindingNarrative]:
    selected = [
        item for item in findings
        if item.status in {"Deviation", "Not specified"}
    ][:4]
    output: list[CriticalFindingNarrative] = []
    for item in selected:
        scope = _question_scope(item)
        if item.category == "BOQ":
            finding_text = f"{item.field_or_item} does not match the required BOQ scope."
        elif item.status == "Not specified":
            finding_text = f"{item.field_or_item} is not stated in the submitted offer."
        else:
            finding_text = f"{item.field_or_item} requires technical confirmation."
        output.append(
            CriticalFindingNarrative(
                severity="High" if item.status == "Deviation" else "Medium",
                vendor={"vendor_1": "Vendor 1", "vendor_2": "Vendor 2", "both": "Both vendors"}[scope],
                finding=finding_text,
                business_impact=_critical_impact(item),
                required_action=_critical_action(item),
                related_finding=item.field_or_item,
            )
        )
    return output


def _cell(value: object | None) -> str:
    if value is None:
        return "Not specified"
    return str(value).replace("|", "\\|").replace("\n", " ")


def _sources(finding: ComparisonFinding | POInvoiceFinding) -> str:
    labels: list[str] = []
    for evidence in finding.evidence:
        location = f"p. {evidence.page}" if evidence.page else evidence.sheet
        label = evidence.source_filename
        if location:
            label += f" ({location})"
        if label not in labels:
            labels.append(label)
    return "; ".join(labels) or "No source reference"


def _comparison_table(findings: list[ComparisonFinding]) -> str:
    rows = [
        "| Field / item | Required | Vendor 1 | Vendor 2 | Status | Sources |",
        "|---|---|---|---|---|---|",
    ]
    for finding in findings:
        rows.append(
            "| "
            + " | ".join(
                _cell(value)
                for value in [
                    finding.field_or_item,
                    finding.expected_value,
                    finding.vendor_1_value,
                    finding.vendor_2_value,
                    finding.status,
                    _sources(finding),
                ]
            )
            + " |"
        )
    return "\n".join(rows)


def _question_scope(finding: ComparisonFinding) -> str:
    explanation = finding.explanation.casefold()
    names = []
    if "vendor 1" in explanation or (
        finding.vendor_1_value is None and finding.vendor_2_value is not None
    ):
        names.append("vendor_1")
    if "vendor 2" in explanation or (
        finding.vendor_2_value is None and finding.vendor_1_value is not None
    ):
        names.append("vendor_2")
    if finding.category == "Commercial" or len(names) != 1:
        return "both"
    return names[0]


def _question_match(
    question: str, findings: list[ComparisonFinding]
) -> ComparisonFinding | None:
    question_tokens = set(re.findall(r"[a-z0-9]+", question.casefold()))
    ranked = []
    for finding in findings:
        field_tokens = set(re.findall(r"[a-z0-9]+", finding.field_or_item.casefold()))
        meaningful = field_tokens - {"and", "or", "the", "of", "included"}
        score = len(question_tokens & meaningful)
        ranked.append((score, finding))
    if not ranked:
        return None
    score, finding = max(ranked, key=lambda item: item[0])
    return finding if score else None


def _first_complete_sentence(text: str) -> str:
    clean = " ".join(str(text or "").split())
    match = re.match(r"^(.+?[.!?])(?:\s|$)", clean)
    return match.group(1) if match else clean


def _vendor_gap_count(
    findings: list[ComparisonFinding], vendor_number: int
) -> int:
    count = 0
    vendor_label = f"vendor {vendor_number}"
    value_field = f"vendor_{vendor_number}_value"
    for finding in findings:
        if finding.category not in {"Technical", "BOQ"}:
            continue
        value = getattr(finding, value_field)
        missing = value is None or str(value).casefold() in {
            "not specified",
            "none",
        }
        named_problem = vendor_label in finding.explanation.casefold()
        if missing or named_problem:
            count += 1
    return count


def _evidence_recommendation(
    findings: list[ComparisonFinding], vendor_1: Quotation, vendor_2: Quotation
) -> str:
    vendor_1_name = vendor_1.vendor_name or "Vendor 1"
    vendor_2_name = vendor_2.vendor_name or "Vendor 2"
    gaps_1 = _vendor_gap_count(findings, 1)
    gaps_2 = _vendor_gap_count(findings, 2)
    if gaps_1 != gaps_2:
        preferred, other, preferred_gaps, other_gaps = (
            (vendor_1, vendor_2, gaps_1, gaps_2)
            if gaps_1 < gaps_2
            else (vendor_2, vendor_1, gaps_2, gaps_1)
        )
        preferred_name = preferred.vendor_name or (
            vendor_1_name if preferred is vendor_1 else vendor_2_name
        )
        price_note = ""
        if preferred.grand_total is not None and other.grand_total is not None:
            if preferred.grand_total > other.grand_total:
                price_note = " Its quoted total is higher, so the commercial premium must be justified."
            elif preferred.grand_total < other.grand_total:
                price_note = " It also has the lower quoted total."
        return (
            f"Based on current evidence, {preferred_name} should be considered because it has "
            f"fewer technical and BOQ gaps ({preferred_gaps} versus {other_gaps}).{price_note} "
            "Vendor clarification is still required before award."
        )
    if gaps_1 or gaps_2:
        return (
            f"Neither {vendor_1_name} nor {vendor_2_name} is sufficiently complete based on "
            f"current evidence. Both offers have {gaps_1} identified technical or BOQ gaps, "
            "so follow-up clarification is required before either is considered for award."
        )
    if vendor_1.grand_total is not None and vendor_2.grand_total is not None:
        lower = vendor_1 if vendor_1.grand_total < vendor_2.grand_total else vendor_2
        lower_name = lower.vendor_name or (
            vendor_1_name if lower is vendor_1 else vendor_2_name
        )
        return (
            f"Both offers are technically complete on the reviewed evidence. {lower_name} "
            "should be considered for the next evaluation stage based on the lower quoted "
            "total, subject to final scope and commercial validation."
        )
    return (
        "Both vendors remain under consideration because the reviewed evidence does not "
        "support a clear preference. Follow-up clarification is required before award."
    )


def finalise_project_narrative(
    narrative: ProjectReportNarrative,
    findings: list[ComparisonFinding],
    vendor_1: Quotation,
    vendor_2: Quotation,
) -> ProjectReportNarrative:
    """Guarantee vendor-scoped questions and a complete-sentence conclusion."""
    vendor_1_name = vendor_1.vendor_name or "Vendor 1"
    vendor_2_name = vendor_2.vendor_name or "Vendor 2"
    questions: list[str] = []
    for question in narrative.vendor_clarification_questions:
        explicit_scope = re.match(
            r"^(vendor\s*1|vendor\s*2|both vendors)\s*[-:]\s*(.+)$",
            question.strip(),
            flags=re.IGNORECASE,
        )
        if explicit_scope:
            prefix = explicit_scope.group(1).casefold().replace(" ", "")
            clean = explicit_scope.group(2).strip()
            scope = {
                "vendor1": "vendor_1",
                "vendor2": "vendor_2",
                "bothvendors": "both",
            }[prefix]
        else:
            clean = question.strip()
            finding = _question_match(clean, findings)
            scope = _question_scope(finding) if finding else "both"
        label = {
            "vendor_1": vendor_1_name,
            "vendor_2": vendor_2_name,
            "both": "Both vendors",
        }[scope]
        questions.append(f"{label}: {clean}")
    if (
        vendor_1.grand_total is not None
        and vendor_2.grand_total is not None
        and vendor_1.grand_total != vendor_2.grand_total
    ):
        higher = vendor_1_name if vendor_1.grand_total > vendor_2.grand_total else vendor_2_name
        if not any(question.casefold().startswith(higher.casefold() + ":") for question in questions):
            questions.append(
                f"{higher}: Explain the quoted price premium and provide a scope and exclusion breakdown."
            )
    if not any(question.casefold().startswith("both vendors:") for question in questions):
        questions.append(
            "Both vendors: Confirm final scope, exclusions, warranty, delivery and fixed-price validity."
        )
    balanced_questions: list[str] = []
    seen_scopes: set[str] = set()
    for question in questions:
        scope = question.split(":", 1)[0].strip().casefold()
        if scope not in seen_scopes:
            balanced_questions.append(question)
            seen_scopes.add(scope)
    for question in questions:
        if question not in balanced_questions:
            balanced_questions.append(question)
    critical_findings = narrative.critical_findings or _critical_from_findings(findings)
    scoped_critical: list[CriticalFindingNarrative] = []
    for item in critical_findings[:4]:
        vendor = {
            "Vendor 1": vendor_1_name,
            "Vendor 2": vendor_2_name,
            "Both vendors": "Both vendors",
        }.get(item.vendor, item.vendor)
        scoped_critical.append(item.model_copy(update={"vendor": vendor}))
    structured_cost = narrative.structured_cost_opportunities
    if not structured_cost:
        structured_cost = [
            CostOpportunityNarrative(
                vendor="Both vendors",
                title=item.title,
                rationale=item.detail,
                recommended_action="Validate the opportunity through revised, like-for-like commercial offers.",
                estimated_impact="Impact not yet quantifiable",
                related_finding=item.related_finding,
            )
            for item in narrative.cost_optimisation_opportunities[:2]
        ]
    if not structured_cost:
        structured_cost = [
            CostOpportunityNarrative(
                vendor="Both vendors",
                title="Normalise commercial scope",
                rationale=(
                    "The submitted offers should be compared on the same equipment, services, "
                    "delivery, warranty and exclusion basis."
                ),
                recommended_action=(
                    "Request revised like-for-like offers before comparing evaluated cost."
                ),
                estimated_impact="Impact not yet quantifiable",
                related_finding="Commercial comparison",
            )
        ]
    decision_conditions = narrative.decision_conditions or [
        _first_complete_sentence(narrative.evaluation_conclusion)
    ]
    return narrative.model_copy(
        update={
            "executive_summary": _evidence_recommendation(
                findings, vendor_1, vendor_2
            ),
            "vendor_clarification_questions": balanced_questions[:4],
            "evaluation_conclusion": _first_complete_sentence(
                narrative.evaluation_conclusion
            ),
            "critical_findings": scoped_critical,
            "structured_cost_opportunities": structured_cost[:2],
            "decision_conditions": decision_conditions[:2],
        }
    )


def project_report(
    filenames: list[str],
    vendor_1: Quotation,
    vendor_2: Quotation,
    technical: list[ComparisonFinding],
    commercial: list[ComparisonFinding],
    boq: list[ComparisonFinding],
    narrative: ProjectReportNarrative,
) -> str:
    issues = [finding for finding in [*technical, *boq] if finding.status != "Compliant"]
    questions = [f"- {question}" for question in narrative.vendor_clarification_questions]
    risks = [f"- **{item.title}:** {item.detail}" for item in narrative.key_risks]
    opportunities = [
        f"- **{item.title}:** {item.detail}"
        for item in narrative.cost_optimisation_opportunities
    ]
    return f"""# Industrial Project Intelligence Evaluation

## 1. Project overview

{narrative.executive_summary}

## 2. Documents reviewed

{chr(10).join(f'- `{name}`' for name in filenames)}

Vendors extracted: **{_cell(vendor_1.vendor_name)}** and **{_cell(vendor_2.vendor_name)}**.

## 3. Technical comparison

{_comparison_table(technical)}

## 4. Commercial comparison

{_comparison_table(commercial)}

## 5. BOQ mismatches

{_comparison_table(boq)}

## 6. Technical deviations and missing information

{chr(10).join(f'- **{item.field_or_item}**: {item.status}: {item.explanation}' for item in issues) or '- None identified.'}

## 7. Key risks

{chr(10).join(risks) or '- No material risks were generated from the validated findings.'}

## 8. Cost optimisation opportunities

{chr(10).join(opportunities) or '- No cost optimisation opportunities were supported by the validated findings.'}

## 9. Questions to clarify with vendors

{chr(10).join(questions)}

## 10. Evaluation summary

{narrative.evaluation_conclusion}

This report does not select a winning vendor. Missing values are not treated as compliant,
and all deviations or ambiguous statements require human procurement and engineering review.
"""


def fallback_project_narrative(
    technical: list[ComparisonFinding],
    commercial: list[ComparisonFinding],
    boq: list[ComparisonFinding],
) -> ProjectReportNarrative:
    """Safe report copy when the narrative model is temporarily unavailable."""
    review_items = [item for item in [*technical, *boq] if item.status != "Compliant"]
    risks = [
        ReportInsight(
            title=item.field_or_item,
            detail=item.explanation,
            related_finding=item.field_or_item,
        )
        for item in review_items[:4]
    ]
    questions = [
        f"Please clarify {item.field_or_item}: {item.explanation}"
        for item in review_items[:5]
    ]
    if not questions:
        questions = ["Please confirm that all quoted scope and commercial terms remain valid."]
    return ProjectReportNarrative(
        executive_summary=(
            "The submitted quotations were compared against the stated technical requirements "
            "and BOQ. The tables below separate confirmed values from omissions and items that "
            "need human review."
        ),
        key_risks=risks,
        cost_optimisation_opportunities=[
            ReportInsight(
                title="Normalise commercial scope",
                detail=(
                    "Confirm exclusions, installation scope, delivery, and warranty on a common "
                    "basis before comparing evaluated cost."
                ),
                related_finding="Commercial comparison",
            )
        ],
        vendor_clarification_questions=questions,
        evaluation_conclusion=(
            "The comparison provides a review basis, but open technical and commercial items "
            "should be resolved before award."
        ),
        critical_findings=_critical_from_findings([*technical, *commercial, *boq]),
        structured_cost_opportunities=[
            CostOpportunityNarrative(
                vendor="Both vendors",
                title="Normalise commercial scope",
                rationale=(
                    "Quoted totals may include different equipment, installation, delivery, "
                    "warranty and exclusion boundaries."
                ),
                recommended_action=(
                    "Obtain revised offers on one scope basis before comparing evaluated cost."
                ),
                estimated_impact="Impact not yet quantifiable",
                related_finding="Commercial comparison",
            )
        ],
        decision_conditions=[
            "Resolve all technical omissions and normalise commercial scope before award."
        ],
    )


def po_invoice_report(
    po_filename: str,
    invoice_filename: str,
    purchase_order: PurchaseDocument,
    invoice: PurchaseDocument,
    findings: list[POInvoiceFinding],
) -> str:
    rows = [
        "| Field / item | PO value | Invoice value | Status | Explanation | Sources |",
        "|---|---|---|---|---|---|",
    ]
    for finding in findings:
        rows.append(
            "| "
            + " | ".join(
                _cell(value)
                for value in [
                    finding.field_or_item,
                    finding.po_value,
                    finding.invoice_value,
                    finding.status,
                    finding.explanation,
                    _sources(finding),
                ]
            )
            + " |"
        )
    mismatch_count = sum(finding.status == "Mismatch" for finding in findings)
    return f"""# Purchase Order & Invoice Check

## Documents reviewed

- Purchase order: `{po_filename}`
- Invoice: `{invoice_filename}`

## Comparison

{chr(10).join(rows)}

## Summary

The deterministic check found **{mismatch_count} mismatch(es)**. This prototype flags
discrepancies for human review and does not approve or reject payment.
"""

