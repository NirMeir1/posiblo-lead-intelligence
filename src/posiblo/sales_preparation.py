from .codex_engine import InvalidResult


def language_for(setting: str, country: str, url: str):
    if setting != "auto":
        return setting
    from urllib.parse import urlsplit
    return "he" if country.strip().casefold() in {"israel", "il", "ישראל"} or (
        urlsplit(url).hostname or "").endswith(".il") else "en"


def prepare(sales, action: str, contacts, language: str) -> dict:
    if sales.language != language:
        raise InvalidResult("Sales drafts use the wrong language")
    data = sales.model_dump()
    if action == "CONTACT_NOW":
        questions = [question.strip() for question in sales.qualification_questions]
        if (not sales.opening.strip() or not sales.email_draft.strip() or len(questions) != 3
                or not all(questions) or len(set(questions)) != 3):
            raise InvalidResult("Immediate outreach needs an opening, an email, and three distinct questions")
    else:
        data.update(opening="", email_draft="", whatsapp_draft="", qualification_questions=[])
    if not any(contact.kind == "whatsapp" for contact in contacts):
        data["whatsapp_draft"] = ""
    if action == "VALIDATE_FIRST":
        if not sales.validation_question.strip() or not sales.validation_message.strip():
            raise InvalidResult("Validation-first leads require a targeted question and message")
    else:
        data.update(validation_question="", validation_message="")
    return data
