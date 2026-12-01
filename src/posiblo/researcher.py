from dataclasses import dataclass
from urllib.parse import urlsplit

from .codex_engine import EngineError, InvalidResult, Reasoner
from .config import Settings
from .crawler import Crawler, Page, extract_contacts, source_for
from .models import Contact, Discovery, Source
from .url_utils import normalize, same_site


@dataclass
class Research:
    sources: list[Source]
    contacts: list[Contact]
    limitations: list[str]
    external_covered: bool = False

    def as_document(self):
        return {"sources": [item.model_dump() for item in self.sources],
                "contacts": [item.model_dump() for item in self.contacts],
                "limitations": self.limitations, "external_covered": self.external_covered}

    @classmethod
    def from_document(cls, data):
        return cls([Source.model_validate(item) for item in data["sources"]],
                   [Contact.model_validate(item) for item in data["contacts"]],
                   data["limitations"], data["external_covered"])


class ExternalDiscovery:
    def __init__(self, engine: Reasoner, instructions: str, settings: Settings):
        self.engine = engine
        self.instructions = instructions
        self.settings = settings

    def discover(self, name: str, home: str) -> Discovery:
        if not self.settings.web_search or not self.settings.external_pages:
            return Discovery(links=[], limitations=["External discovery is disabled by configuration"])
        try:
            return Discovery.model_validate(self.engine.reason(
                "discovery", self.instructions,
                {"business_name": name, "official_domain": urlsplit(home).hostname,
                 "limit": self.settings.external_pages}, web=True))
        except InvalidResult:
            return Discovery(links=[], limitations=["External discovery returned an invalid response"])
        except EngineError as error:
            if error.code not in {"CODEX_FAILURE", "CODEX_TIMEOUT"}:
                raise
            return Discovery(links=[], limitations=["External discovery could not be completed"])


def quick(crawler: Crawler, home: Page, refresh: bool) -> Research:
    scope = "official"
    sources = [source_for(page, scope) for page in crawler.collect(home, 2, refresh)]
    return Research(sources, [], limits(sources))


def limits(sources: list[Source]) -> list[str]:
    return [f"{source.source_id} {source.url} — {source.accessibility}"
            for source in sources if source.accessibility != "ACCESSIBLE"]


def deep(crawler: Crawler, discovery: ExternalDiscovery, home: Page, name: str, refresh: bool) -> Research:
    settings = crawler.settings
    internal = crawler.collect(home, settings.deep_pages, refresh,
                               max_age=min(settings.source_days, settings.contact_days))
    sources = [source_for(page, "official") for page in internal]
    contacts = extract_contacts(internal, sources)
    external = discovery.discover(name, home.url)
    notes = list(external.limitations)
    seen = {item.url for item in sources}
    attempted, verified_external = 0, 0
    for link in external.links:
        if attempted >= settings.external_pages:
            break
        try:
            url = normalize(link.url)
        except ValueError:
            continue
        if url in seen:
            continue
        seen.add(url)
        attempted += 1
        page = crawler.fetch(url, refresh)
        if page.url != url and page.url in seen:
            continue
        seen.add(page.url)
        kind = "official" if same_site(home.url, page.url, settings.shared_hosts) else link.source_type
        if kind == "official" and not same_site(home.url, page.url, settings.shared_hosts):
            kind = "profile"
        source = source_for(page, kind)
        sources.append(source)
        if source.verification == "FULL_PAGE" and kind != "official":
            verified_external += 1
    if not verified_external:
        notes.append("No external full-page evidence was verified")
    unavailable = limits(sources)
    return Research(sources, contacts, notes + unavailable, bool(verified_external) and not notes and not unavailable)
