from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Text = Annotated[str, Field(min_length=1)]
Confidence = Literal["HIGH", "MEDIUM", "LOW"]
Evidence = Literal["CONFIRMED", "INFERRED", "UNVERIFIED"]
Action = Literal["CONTACT_NOW", "VALIDATE_FIRST", "KEEP_FOR_LATER", "DO_NOT_PURSUE"]
Gap = Literal["CONFIRMED_GAP", "INFERRED_GAP", "UNVERIFIED_GAP", "EXISTING_CAPABILITY", "NO_MEANINGFUL_OPPORTUNITY"]


class Filtering(Contract):
    business_name: Text
    industry: str
    country: str
    classification: Literal["RELEVANT", "UNCERTAIN", "IRRELEVANT"]
    justification: Text
    source_ids: list[str]
    limitations: list[str]


class Claim(Contract):
    finding: Text
    evidence: Evidence
    source_ids: list[str]


class Technology(Contract):
    system: Text
    deployed_capabilities: list[str]
    advertised_capabilities: list[str]
    unknown_capabilities: list[str]
    source_ids: list[str]


class Opportunity(Contract):
    category: Text
    pain_point: Text
    supporting_evidence: Text
    source_ids: list[str]
    root_cause: Text
    existing_technology: list[Technology]
    existing_capabilities: list[str]
    identified_gap: Text
    gap_classification: Gap
    gap_evidence: list[Claim]
    existing_capability_check: Text
    proposed_solution: str
    current_workflow: Text
    proposed_workflow: str
    implementation: str
    integrations: list[str]
    prerequisites: list[str]
    exception_handling: str
    complexity: Literal["LOW", "MEDIUM", "HIGH", "UNKNOWN"]
    feasibility: Literal["FEASIBLE", "CONDITIONAL", "UNFEASIBLE", "UNKNOWN"]
    commercial_value: str
    ai_necessary: bool
    ai_rationale: Text
    evidence_classification: Evidence
    contradictory_evidence: list[Claim]
    unresolved_material_contradiction: bool
    confidence: Confidence
    validation_questions: list[str]
    limitations: list[str]
    recommended_action: Action


class Criterion(Contract):
    points: int
    justification: Text
    source_ids: list[str]


class Criteria(Contract):
    opportunity: Criterion
    value: Criterion
    evidence: Criterion
    alignment: Criterion
    suitability: Criterion
    feasibility: Criterion


class Sales(Contract):
    language: Literal["he", "en"]
    opening: str
    email_draft: str
    whatsapp_draft: str
    qualification_questions: list[str]
    validation_question: str
    validation_message: str


class DecisionMaker(Contract):
    name: Text
    role: Text
    quote: Text
    source_id: Text


class Analysis(Contract):
    business_summary: Text
    findings: list[Claim]
    existing_technology: list[Technology]
    opportunities: list[Opportunity]
    primary_opportunity_index: int | None
    no_opportunity_reason: str
    criteria: Criteria
    confidence: Confidence
    recommended_action: Action
    limitations: list[str]
    decision_maker: DecisionMaker | None
    sales: Sales


class Review(Contract):
    accepted: bool
    issues: list[str]


class DiscoveryLink(Contract):
    url: Text
    source_type: Literal["official", "provider", "review", "job", "profile", "directory", "competitor", "social"]
    relevance: Text


class Discovery(Contract):
    links: list[DiscoveryLink]
    limitations: list[str]


class Source(Contract):
    source_id: str
    url: str
    source_type: str
    title: str
    retrieved_at: str
    publication_date: str
    excerpt: str
    extracted_finding: str
    accessibility: str
    verification: str
    technologies: list[str]
    retrieval_method: str = "HTTP"


class Contact(Contract):
    kind: Literal["phone", "email", "whatsapp", "contact_page", "decision_maker"]
    value: str
    role: str
    source_id: str
