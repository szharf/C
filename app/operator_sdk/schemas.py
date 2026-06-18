# BankAgent Engine Operator SDK - Input/Output Schemas

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

from .base_operator import OperatorInput


# =============================================================================
# Technical Operator Schemas (7 operators)
# =============================================================================


class MultiModalParserInput(OperatorInput):
    """
    Input schema for MultiModalParser operator.

    This operator handles document classification, OCR, NER, and table restoration.
    """
    document_package: List[Dict[str, Any]] = Field(
        ...,
        description="List of documents: [{'filename': str, 'content': bytes/base64}]",
    )
    ocr_engine: str = Field(default="internal", description="OCR engine: 'internal' or 'tesseract'")


class MultiModalParserResult(BaseModel):
    """Result schema for MultiModalParser operator"""
    documents: List[Dict[str, Any]] = Field(..., description="Processed documents with extracted data")
    ocr_details: List[Dict[str, Any]] = Field(..., description="OCR confidence per file")
    average_ocr_confidence: float = Field(..., ge=0, le=100, description="Average OCR confidence")


class RuleExtractorInput(OperatorInput):
    """
    Input schema for RuleExtractor operator.

    This operator parses SWIFT MT700/MT707 messages and extracts LC rules.
    """
    swift_text: str = Field(..., description="Full MT700/MT707 SWIFT message text")
    message_type: str = Field(default="MT700", description="Message type: MT700 or MT707")


class RuleExtractorResult(BaseModel):
    """Result schema for RuleExtractor operator"""
    rules: List[Dict[str, Any]] = Field(
        ...,
        description="Extracted rules: [{'id': 'Rule_45A', 'logic': 'MUST_MATCH', 'text': '...'}]",
    )
    lc_number: Optional[str] = Field(None, description="Extracted LC number")
    issuing_bank: Optional[str] = Field(None, description="Extracted issuing bank")


class CrossValidatorInput(OperatorInput):
    """
    Input schema for CrossValidator operator.

    This operator performs document-consistency and document-document validation.
    """
    structured_documents: List[Dict[str, Any]] = Field(..., description="Parsed document data")
    lc_rules: List[Dict[str, Any]] = Field(..., description="LC rules to validate against")
    validation_mode: str = Field(default="both", description="Validation mode: 'doc', 'cross', or 'both'")


class CrossValidatorResult(BaseModel):
    """Result schema for CrossValidator operator"""
    discrepancies: List[Dict[str, Any]] = Field(
        ...,
        description="Found discrepancies: [{'field': str, 'similarity': float, 'diff': str}]",
    )
    doc_consistency_score: float = Field(..., ge=0, le=100, description="Document-LC consistency score")
    cross_consistency_score: float = Field(..., ge=0, le=100, description="Document-document consistency score")


class LogicalReasonerInput(OperatorInput):
    """
    Input schema for LogicalReasoner operator.

    This operator performs logical reasoning on dates, amounts, and UCP600 rules.
    """
    date_fields: Dict[str, str] = Field(default_factory=dict, description="Date fields: {'shipment_date': '2026-03-01'}")
    amount_fields: Dict[str, float] = Field(default_factory=dict, description="Amount fields")
    lc_rules: List[Dict[str, Any]] = Field(default_factory=list, description="LC rules")
    ucp_rules: List[str] = Field(default_factory=list, description="UCP600 articles to apply")


class LogicalReasonerResult(BaseModel):
    """Result schema for LogicalReasoner operator"""
    warnings: List[Dict[str, Any]] = Field(
        ...,
        description="Logical warnings: [{'type': 'date_warning', 'message': '...', 'rule': 'UCP600 Article 14'}]",
    )
    logical_errors: List[Dict[str, Any]] = Field(default_factory=list, description="Logical errors found")
    is_valid: bool = Field(..., description="Overall logical validity")


class RiskScannerInput(OperatorInput):
    """
    Input schema for RiskScanner operator.

    This operator scans entities against sanction lists.
    """
    entities: List[Dict[str, str]] = Field(
        ...,
        description="Entities to scan: [{'type': 'beneficiary', 'name': '...', 'country': '...'}]",
    )
    scan_mode: str = Field(default="all", description="Scan mode: 'sanctions', 'ports', or 'all'")


class RiskScannerResult(BaseModel):
    """Result schema for RiskScanner operator"""
    hits: List[Dict[str, Any]] = Field(
        ...,
        description="Sanction hits: [{'entity': str, 'list': 'OFAC', 'match_score': float}]",
    )
    risk_level: str = Field(..., description="Risk level: 'low', 'medium', 'high', or 'critical'")
    scanned_count: int = Field(..., description="Number of entities scanned")


class ConfidenceScorerInput(OperatorInput):
    """
    Input schema for ConfidenceScorer operator.

    This operator calculates unified confidence scores.
    """
    sub_scores: Dict[str, float] = Field(
        ...,
        description="Sub-scores: {'ocr': 92.3, 'nlp': 88.5, 'rule_match': 95.0}",
    )
    weights: Optional[Dict[str, float]] = Field(
        None,
        description="Custom weights: {'ocr': 0.4, 'nlp': 0.3, 'rule': 0.3}",
    )


class ConfidenceScorerResult(BaseModel):
    """Result schema for ConfidenceScorer operator"""
    final_score: float = Field(..., ge=0, le=100, description="Final confidence score")
    weighted_breakdown: Dict[str, float] = Field(..., description="Weighted contribution of each component")
    traffic_light: str = Field(..., description="Traffic light: 'green', 'yellow', or 'red'")


class ReportAssemblerInput(OperatorInput):
    """
    Input schema for ReportAssembler operator.

    This operator generates review reports in Markdown/HTML.
    """
    discrepancies: List[Dict[str, Any]] = Field(default_factory=list, description="Discrepancies to include")
    risk_report: Dict[str, Any] = Field(default_factory=dict, description="Risk assessment report")
    recommendations: List[str] = Field(default_factory=list, description="Recommendations")
    output_format: str = Field(default="both", description="Output format: 'markdown', 'html', or 'both'")


class ReportAssemblerResult(BaseModel):
    """Result schema for ReportAssembler operator"""
    report_html: str = Field(..., description="HTML report")
    report_markdown: str = Field(..., description="Markdown report")
    highlights: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Highlighted sections: [{'field': str, 'value': str, 'issue': str}]",
    )
    summary: str = Field(..., description="Report summary")


# =============================================================================
# Business Operator Schemas (5 operators)
# =============================================================================


class SanctionGuardInput(OperatorInput):
    """
    Input schema for SanctionGuard operator.

    This operator performs hard fallback on sanction list matches.
    """
    entities: List[Dict[str, str]] = Field(
        ...,
        description="Entities to check: [{'type': 'beneficiary', 'name': '...', 'country': '...'}]",
    )
    dynamic_sanction_list: List[str] = Field(
        default_factory=list,
        description="Dynamic sanction list (auto-injected by platform)",
    )


class SanctionGuardResult(BaseModel):
    """Result schema for SanctionGuard operator"""
    blocked: bool = Field(..., description="Whether the transaction should be blocked")
    hit_details: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Hit details: [{'entity': str, 'list': str, 'match_score': float}]",
    )
    sanction_lists_checked: List[str] = Field(default_factory=list, description="Lists that were checked")


class SoftClauseDetectorInput(OperatorInput):
    """
    Input schema for SoftClauseDetector operator.

    This operator identifies soft clause traps in LC terms.
    """
    additional_terms_text: str = Field(..., description="47A/additional terms full text")
    clause_types: List[str] = Field(
        default_factory=list,
        description="Clause types to detect: ['approval', 'inspection', 'certification']",
    )


class SoftClauseDetectorResult(BaseModel):
    """Result schema for SoftClauseDetector operator"""
    soft_clauses: List[Dict[str, Any]] = Field(
        ...,
        description="Detected soft clauses: [{'keyword': str, 'risk_level': str, 'suggestion': str}]",
    )
    fatal_count: int = Field(..., description="Number of fatal soft clauses found")
    total_count: int = Field(..., description="Total number of soft clauses found")


class DiscrepancyMarkerInput(OperatorInput):
    """
    Input schema for DiscrepancyMarker operator.

    This operator marks discrepancies with rule references.
    """
    validation_results: List[Dict[str, Any]] = Field(..., description="Validation results to mark")
    include_suggestions: bool = Field(default=True, description="Whether to include fix suggestions")


class DiscrepancyMarkerResult(BaseModel):
    """Result schema for DiscrepancyMarker operator"""
    marked_discrepancies: List[Dict[str, Any]] = Field(
        ...,
        description="Marked discrepancies: [{'desc': str, 'clause': str, 'suggested_fix': str}]",
    )
    total_discrepancies: int = Field(..., description="Total number of discrepancies")
    severity_distribution: Dict[str, int] = Field(..., description="Count by severity: {'major': 2, 'minor': 3}")


class ToleranceCalculatorInput(OperatorInput):
    """
    Input schema for ToleranceCalculator operator.

    This operator calculates UCP600 Article 30 tolerances.
    """
    invoice_amount: float = Field(..., description="Invoice amount")
    invoice_quantity: float = Field(..., description="Invoice quantity")
    lc_tolerance: str = Field(..., description="LC tolerance: 'About' or '+/-5%'")
    lc_amount: float = Field(..., description="LC amount")
    lc_quantity: Optional[float] = Field(None, description="LC quantity (if specified)")


class ToleranceCalculatorResult(BaseModel):
    """Result schema for ToleranceCalculator operator"""
    deviation_percent: float = Field(..., description="Calculated deviation percentage")
    amount_status: str = Field(..., description="Amount status: 'within', 'borderline', or 'exceed'")
    quantity_status: str = Field(..., description="Quantity status: 'within', 'borderline', or 'exceed'")
    calculation_formula: str = Field(..., description="Formula applied (UCP600 Article 30 reference)")


class FeedbackCollectorInput(OperatorInput):
    """
    Input schema for FeedbackCollector operator.

    This operator collects human feedback for model training.
    """
    document_snippet: str = Field(..., description="Document text snippet")
    ai_prediction: str = Field(..., description="AI prediction")
    human_correction: str = Field(..., description="Human correction")
    rule_cited: str = Field(..., description="Rule cited by AI")


class FeedbackCollectorResult(BaseModel):
    """Result schema for FeedbackCollector operator"""
    negative_sample_id: str = Field(..., description="Generated negative sample ID")
    saved_to_training_queue: bool = Field(..., description="Whether saved to training queue")
    timestamp: str = Field(..., description="Timestamp of collection")
