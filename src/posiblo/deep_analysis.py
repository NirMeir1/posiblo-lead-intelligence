import hashlib
import re

from .codex_engine import InvalidResult
from .models import Analysis, Contact, Review
from .opportunity_validation import PLAUSIBLE, actionable, opportunity_check
from .sales_preparation import language_for, prepare
from .scoring import evaluate
from .validator import SemanticRejection, claim_check, contacts_check, tech_check, validated


def analyze(engine, instructions, review_prompt, business_id, stage1, research, settings, scoring):
    sources = {source.source_id: source for source in research.sources}
    citeable = [source for source in research.sources if source.verification == "FULL_PAGE"]
    language = language_for(settings.outreach_language, stage1["country"], stage1["canonical_url"])
    payload = {
        "business_name": stage1["business_name"], "official_url": stage1["canonical_url"],
        "sources": [source.model_dump() for source in citeable],
        "allowed_source_ids": [source.source_id for source in citeable],
        "allowed_deployment_source_ids": [source.source_id for source in citeable
                                          if source.source_type in {"official", "job"}],
        "verified_business_contacts": [item.model_dump() for item in research.contacts],
        "research_limitations": [re.sub(r"\bS-[0-9a-f]{16}\b\s*", "", item) for item in research.limitations],
        "external_evidence_verified": research.external_covered,
        "scoring_weights": scoring.weights, "requested_outreach_language": language,
    }

    def check(value):
        result = Analysis.model_validate(value)
        for claim in result.findings:
            claim_check(claim, sources)
        for technology in result.existing_technology:
            tech_check(technology, sources)
        signatures = set()
        for item in result.opportunities:
            opportunity_check(item, sources)
            signature = (" ".join(item.pain_point.casefold().split()), " ".join(item.identified_gap.casefold().split()))
            if signature in signatures:
                raise InvalidResult("Duplicate opportunity")
            signatures.add(signature)
        index = result.primary_opportunity_index
        if index is not None and (not 0 <= index < len(result.opportunities)
                                  or result.opportunities[index].gap_classification not in PLAUSIBLE):
            raise InvalidResult("Primary opportunity index must reference a plausible opportunity")
        if index is None and (not result.no_opportunity_reason.strip()
                              or any(item.gap_classification in PLAUSIBLE for item in result.opportunities)):
            raise InvalidResult("A plausible opportunity needs a primary index; otherwise give a no-opportunity reason")
        primary = result.opportunities[index] if index is not None else None
        contacts = list(research.contacts)
        if maker := result.decision_maker:
            evidence = sources.get(maker.source_id)
            quote = " ".join(maker.quote.split()).casefold()
            identity = [" ".join(field.split()).casefold() for field in (maker.name, maker.role)]
            if (evidence and evidence.source_type == "official" and evidence.verification == "FULL_PAGE"
                    and quote and quote in " ".join(evidence.excerpt.split()).casefold()
                    and all(field and field in quote for field in identity)):
                contacts.append(Contact(kind="decision_maker", value=maker.name, role=maker.role,
                                        source_id=maker.source_id))
            else:
                result.decision_maker = None
                result.limitations.append("An identified decision-maker could not be verified on an official page.")
        contacts_check(contacts, sources)
        score = evaluate(result, primary, sources, scoring, any(
            item.kind in {"email", "phone", "whatsapp", "contact_page"} for item in contacts
        ), research.external_covered)
        sales = prepare(result.sales, score["action"], contacts, language)
        document = result.model_dump()
        document.update(score=score, sales=sales, recommended_action=score["action"], confidence=score["confidence"])
        for number, (finding, opportunity) in enumerate(zip(document["opportunities"], result.opportunities)):
            if number == index:
                finding["recommended_action"] = score["action"]
            elif opportunity.gap_classification not in PLAUSIBLE or opportunity.feasibility == "UNFEASIBLE":
                finding["recommended_action"] = "DO_NOT_PURSUE"
            else:
                finding["recommended_action"] = "KEEP_FOR_LATER" if actionable(opportunity) else "VALIDATE_FIRST"
        review = Review.model_validate(engine.reason(
            "validation", review_prompt, {**payload, "draft": document}
        ))
        if not review.accepted or review.issues:
            raise SemanticRejection(review.issues, result.model_dump())
        for item in document["opportunities"]:
            key = hashlib.sha256((item["pain_point"] + "\0" + item["identified_gap"]).encode()).hexdigest()[:12]
            item["opportunity_id"] = f"O-{business_id}-{key}"
        return {**document, "classification": stage1["classification"], "business_name": stage1["business_name"],
                "canonical_url": stage1["canonical_url"], "country": stage1["country"], "industry": stage1["industry"],
                "contacts": [item.model_dump() for item in contacts],
                "sources": [source.model_dump() for source in research.sources],
                "limitations": list(dict.fromkeys(research.limitations + result.limitations)), "semantic_qa": "ACCEPTED"}

    return validated(engine, "analysis", instructions, payload, check, settings.repairs)
