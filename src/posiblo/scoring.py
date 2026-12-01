from .codex_engine import InvalidResult
from .config import CRITERIA, PRIORITIES, ScoringConfig
from .models import Analysis
from .opportunity_validation import PLAUSIBLE, actionable
from .validator import references


def evaluate(result: Analysis, primary, sources, config: ScoringConfig, has_contact: bool, external: bool) -> dict:
    criteria = result.criteria.model_dump()
    for key in CRITERIA:
        row = criteria[key]
        if not 0 <= row["points"] <= config.weights[key]:
            raise InvalidResult(f"Score outside configured range for {key}")
        references(row["source_ids"], sources, required=row["points"] > 0)
    raw = sum(row["points"] for row in criteria.values())
    excluded_points = sum(criteria[key]["points"] for key in ("opportunity", "value", "feasibility")) if primary is None else 0
    reasons = []
    if primary is None or primary.gap_classification not in {"CONFIRMED_GAP", "INFERRED_GAP"}:
        reasons.append("No sufficiently evidenced primary opportunity")
    elif primary.unresolved_material_contradiction or primary.evidence_classification == "UNVERIFIED":
        reasons.append("Primary opportunity has unresolved or unverified evidence")
    elif primary.feasibility == "UNFEASIBLE":
        reasons.append("Primary opportunity is not feasible")
    if excluded_points:
        reasons.append("Excluded opportunity, value and feasibility points without a primary opportunity")
    adjusted = min(raw - excluded_points, config.insufficient_evidence_cap) if reasons else raw
    priority = next(key for key in PRIORITIES if adjusted >= config.thresholds[key])
    confidence_order = ("LOW", "MEDIUM", "HIGH")
    confidence = min(
        result.confidence, primary.confidence if primary else result.confidence,
        "HIGH" if external else "MEDIUM", key=confidence_order.index,
    )
    reasons_action = []
    if primary is None or primary.gap_classification not in PLAUSIBLE or primary.feasibility == "UNFEASIBLE":
        action = "DO_NOT_PURSUE"
    elif (actionable(primary) and confidence != "LOW" and adjusted >= config.immediate_minimum and has_contact
          and result.recommended_action == "CONTACT_NOW" and primary.recommended_action == "CONTACT_NOW"):
        action = "CONTACT_NOW"
    elif (not actionable(primary) or confidence == "LOW" or not has_contact
          or result.recommended_action in {"VALIDATE_FIRST", "CONTACT_NOW"}):
        action = "VALIDATE_FIRST"
        if result.recommended_action == "CONTACT_NOW":
            reasons_action.append("Immediate outreach gate failed")
    else:
        action = "KEEP_FOR_LATER"
    return {"raw": raw, "adjusted": adjusted, "priority": priority, "confidence": confidence,
            "action": action, "cap": config.insufficient_evidence_cap if reasons else None,
            "excluded_points": excluded_points,
            "cap_reasons": reasons, "action_reasons": reasons_action, "criteria": criteria,
            "weights": config.weights, "primary_strength": criteria["opportunity"]["points"] if not reasons else 0}
