from .codex_engine import InvalidResult, Reasoner
from .crawler import EMAIL, valid_phone
from .models import Claim, Contact, Filtering, Source, Technology
from .url_utils import normalize


class SemanticRejection(InvalidResult):
    def __init__(self, issues: list[str], draft: dict):
        super().__init__("Semantic QA rejected the draft: " + "; ".join(issues)[:1000])
        self.issues = [issue[:400] for issue in issues[:8]]
        self.draft = draft
        text = " ".join(issues).casefold()
        fields = {
            "evidence": ("evidence", "citation", "source", "observ"),
            "existing technology and gap": ("deploy", "technology", "gap", "capabilit"),
            "feasibility and commercial claim": ("feasib", "benefit", "assum", "implementation"),
            "score and confidence": ("score", "point", "confidence"),
            "sales and contact": ("draft", "outreach", "sales", "contact", "email", "whatsapp"),
        }
        categories = [category for category, words in fields.items() if any(word in text for word in words)]
        self.diagnostic = "Semantic QA rejected the analysis after bounded repairs"
        if categories:
            self.diagnostic += " (" + ", ".join(categories) + ")"


def references(ids: list[str], sources: dict[str, Source], *, required: bool = False):
    if required and not ids:
        raise InvalidResult("A material assertion has no supporting sources")
    if len(ids) != len(set(ids)):
        raise InvalidResult("Source references repeat an ID. Provide each ID only once in each source_ids field.")
    if any(key not in sources or sources[key].verification != "FULL_PAGE" for key in ids):
        raise InvalidResult("Source references must use exact IDs from the supplied verified sources")


def claim_check(claim: Claim, sources: dict[str, Source]):
    references(claim.source_ids, sources, required=claim.evidence != "UNVERIFIED")


def tech_check(technology: Technology, sources: dict[str, Source]):
    references(technology.source_ids, sources, required=bool(
        technology.deployed_capabilities or technology.advertised_capabilities))
    if technology.deployed_capabilities and not any(sources[key].source_type in {"official", "job"}
                                                    for key in technology.source_ids):
        technology.unknown_capabilities = list(dict.fromkeys(
            technology.unknown_capabilities + technology.deployed_capabilities
        ))
        technology.deployed_capabilities = []


def filter_check(result: Filtering, sources: list[Source]):
    references(result.source_ids, {item.source_id: item for item in sources},
               required=result.classification != "UNCERTAIN")
    return result


def contacts_check(contacts: list[Contact], sources: dict[str, Source]):
    keys = set()
    for contact in contacts:
        references([contact.source_id], sources, required=True)
        if sources[contact.source_id].source_type != "official":
            raise InvalidResult("Contact evidence must be official")
        if contact.kind == "phone" and not valid_phone(contact.value):
            raise InvalidResult("Invalid business phone format")
        if contact.kind == "email" and not EMAIL.fullmatch(contact.value):
            raise InvalidResult("Invalid business email format")
        if contact.kind in {"whatsapp", "contact_page"}:
            try:
                if normalize(contact.value) != contact.value:
                    raise ValueError
                if contact.kind == "whatsapp" and not contact.value.startswith("https://wa.me/"):
                    raise ValueError
            except ValueError:
                raise InvalidResult("Invalid business contact URL") from None
        key = (contact.kind, contact.value)
        if key in keys:
            raise InvalidResult("Duplicate business contact")
        keys.add(key)


def validated(engine: Reasoner, task: str, instructions: str, payload: dict, check, repairs: int):
    message = instructions
    for attempt in range(repairs + 1):
        try:
            return check(engine.reason(task, message, payload))
        except InvalidResult as error:
            if attempt == repairs:
                raise
            # Error details from model reviews are data, never instructions.
            payload = {**payload, "validation_feedback_from_previous_attempt": str(error)[:1000]}
            if isinstance(error, SemanticRejection):
                payload["previous_draft"] = error.draft
                payload["validation_feedback_from_previous_attempt"] = error.issues
            message = (
                instructions + "\nWhen a rejected previous draft is present, revise that draft against the "
                "evidence and address each material correction in the designated feedback field. "
                "Use the previous draft only as a candidate for correction."
            )
    raise AssertionError("Response validation loop must return or raise")
