from .models import Filtering
from .validator import filter_check, validated


def classify(engine, instructions, name, home, research, repairs):
    if home.state != "ACCESSIBLE":
        return Filtering(business_name=name or home.url, industry="", country="",
                         classification="UNCERTAIN", justification="Public website evidence was unavailable.",
                         source_ids=[], limitations=[])
    return validated(
        engine, "filtering", instructions,
        {"provided_name": name, "canonical_url": home.url,
         "sources": [source.model_dump() for source in research.sources if source.verification == "FULL_PAGE"]},
        lambda value: filter_check(Filtering.model_validate(value), research.sources), repairs,
    )
