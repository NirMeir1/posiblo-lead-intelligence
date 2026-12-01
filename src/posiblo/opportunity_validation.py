from .codex_engine import InvalidResult
from .models import Opportunity, Source
from .validator import claim_check, references, tech_check

PLAUSIBLE = {"CONFIRMED_GAP", "INFERRED_GAP", "UNVERIFIED_GAP"}


def direct_gap(opportunity: Opportunity, sources: dict[str, Source]) -> bool:
    return any(claim.evidence == "CONFIRMED" and
               any(sources[key].source_type == "official" for key in claim.source_ids)
               for claim in opportunity.gap_evidence)


def opportunity_check(item: Opportunity, sources: dict[str, Source]):
    references(item.source_ids, sources, required=item.gap_classification in PLAUSIBLE)
    for claim in item.gap_evidence + item.contradictory_evidence:
        claim_check(claim, sources)
    for technology in item.existing_technology:
        tech_check(technology, sources)
    if item.gap_classification == "CONFIRMED_GAP" and not direct_gap(item, sources):
        raise InvalidResult("A confirmed gap requires direct, official gap evidence")
    if item.gap_classification == "INFERRED_GAP" and not any(claim.source_ids for claim in item.gap_evidence):
        raise InvalidResult("An inferred gap requires evidence for the inference")
    if item.gap_classification in PLAUSIBLE and not all(field.strip() for field in (
        item.proposed_solution, item.proposed_workflow, item.implementation, item.exception_handling,
        item.commercial_value,
    )):
        raise InvalidResult("A plausible opportunity needs a practical solution, workflow, implementation and value")
    if item.gap_classification in {"INFERRED_GAP", "UNVERIFIED_GAP"} and not item.validation_questions:
        raise InvalidResult("Unresolved gaps require targeted validation questions")
    if item.unresolved_material_contradiction and not item.contradictory_evidence:
        raise InvalidResult("A stated contradiction requires a corresponding claim")


def actionable(item: Opportunity) -> bool:
    return (item.gap_classification == "CONFIRMED_GAP" and item.evidence_classification == "CONFIRMED"
            and item.confidence != "LOW" and item.feasibility == "FEASIBLE"
            and not item.unresolved_material_contradiction and bool(item.proposed_solution.strip()))
