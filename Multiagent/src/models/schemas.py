from pydantic import BaseModel, Field
from typing import Optional, List


class OrderContext(BaseModel):
    order_date: str
    delivery_date: Optional[str] = None
    item_category: str
    fulfillment_type: str
    shipping_region: str
    order_status: str
    payment_method: Optional[str] = None


class TicketClassification(BaseModel):
    issue_type: str
    confidence: float
    missing_fields: List[str] = Field(default_factory=list)
    clarifying_questions: List[str] = Field(default_factory=list)


class Citation(BaseModel):
    chunk_id: str
    company: str
    section: str
    source_url: str
    verbatim_text: str


class ResolutionOutput(BaseModel):
    classification: TicketClassification
    decision: str
    rationale: str
    citations: List[Citation]
    customer_response_draft: str
    next_steps: List[str]
    compliance_status: str
    confidence_level: str


class ComplianceIssue(BaseModel):
    issue_type: str
    detail: str
    chunk_id: Optional[str] = None


class ComplianceCheckResult(BaseModel):
    status: str
    issues: List[ComplianceIssue] = Field(default_factory=list)
    revision_feedback: str = ""


class RetrievedChunk(BaseModel):
    chunk_id: str
    company: str
    policy_category: str
    section: str
    region: str
    source_url: str
    doc_type: str
    text: str
    score: float = 0.0


class PolicySearchResult(BaseModel):
    chunks: List[RetrievedChunk]
    max_score: float
    below_threshold: bool
