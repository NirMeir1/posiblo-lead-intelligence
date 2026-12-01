import hashlib
import re
import threading
import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from urllib.parse import unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpcore
import httpx
from bs4 import BeautifulSoup

from .config import Settings
from .models import Contact, Source, now
from .storage import Store
from .url_utils import normalize, resolve_public, same_site

AGENT = "PosibloResearch/0.1"
REDIRECTS = {301, 302, 303, 307, 308}
RETRYABLE = {408, 429, 500, 502, 503, 504}
EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}")
PHONE = re.compile(r"\+?\d(?:[\d ().-]{5,26})\d")
ROLE_MAILBOXES = {"info", "office", "sales", "service", "support", "contact", "hello", "business",
                  "marketing", "partnerships", "orders", "admin", "reception", "customerservice", "sc"}
SIGNS = {
    "WordPress": ("wp-content/", "wp-includes/"), "Wix": ("wixstatic.com",),
    "Shopify": ("cdn.shopify.com", "myshopify.com"), "HubSpot": ("hsforms.com", "hubspot.com"),
    "Salesforce": ("salesforce.com", "force.com"), "TicTruck": ("tictruck",),
    "WhatsApp channel": ("wa.me/", "api.whatsapp.com/"), "Calendly": ("calendly.com/",),
    "Zendesk": ("zendesk.com",), "Intercom": ("intercom.io", "intercomcdn.com"),
    "Stripe": ("js.stripe.com", "checkout.stripe.com"), "Elementor": ("plugins/elementor",),
}
PAGE_TERMS = (
    ("booking", "appointment", "quote", "pricing", "order", "tracking", "portal", "payment", "הזמנ", "מעקב", "פורטל", "תשלום"),
    ("contact", "support", "help", "service", "faq", "צור קשר", "שירות", "שאלות"),
    ("about", "products", "careers", "integration", "אודות", "מוצרים", "דרושים", "מערכ"),
)


class PinnedBackend(httpcore.SyncBackend):
    """Resolve once, validate every answer and connect to a checked numeric address.

    httpcore still uses the original hostname for HTTP Host, TLS SNI and verification.
    """
    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        try:
            addresses = resolve_public(host, port)
        except ValueError:
            raise httpcore.ConnectError("DNS target rejected by public-network policy") from None
        except OSError:
            raise httpcore.ConnectError("DNS lookup failed") from None
        deadline = time.monotonic() + timeout if timeout is not None else None
        for address in addresses:
            remaining = max(0.01, deadline - time.monotonic()) if deadline is not None else None
            try:
                return super().connect_tcp(address, port, remaining, local_address, socket_options)
            except (httpcore.ConnectError, httpcore.ConnectTimeout):
                if deadline is not None and time.monotonic() >= deadline:
                    break
        raise httpcore.ConnectError("Could not connect to checked public addresses")


def make_client(settings: Settings) -> httpx.Client:
    transport = httpx.HTTPTransport(trust_env=False)
    transport._pool._network_backend = PinnedBackend()
    return httpx.Client(transport=transport, timeout=settings.http_timeout, trust_env=False,
                        headers={"User-Agent": AGENT})


@dataclass
class Page:
    url: str
    stamp: str
    state: str
    title: str = ""
    text: str = ""
    date: str = ""
    links: list | None = None
    technologies: list | None = None
    contacts: list | None = None
    method: str = "HTTP"


def contact_role(text: str) -> str:
    text = text.lower()
    if any(token in text for token in ("partnership", "business development", "פיתוח עסקי")):
        return "business development"
    if any(token in text for token in ("support", "service", "שירות")):
        return "customer service"
    if any(token in text for token in ("sales", "מכירות")):
        return "sales"
    return "general business channel"


def extract(html: str, url: str, limit: int, rendered: bool = False) -> Page:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    published = soup.find("meta", property="article:published_time") or soup.find("meta", attrs={"itemprop": "datePublished"})
    pub = str(published.get("content", ""))[:80] if published else ""
    markup = html.lower()
    technologies = [name for name, tokens in SIGNS.items() if any(token in markup for token in tokens)]
    links, contacts = [], []
    if re.search(r"(?:contact(?:-us)?|צור[- ]קשר|צור-קשר)", unquote(urlsplit(url).path), re.I):
        contacts.append(["contact_page", url, "official contact page"])
    for link in soup.find_all("a", href=True, limit=2000):
        href = link["href"].strip()
        label = link.get_text(" ", strip=True)[:150]
        if href.lower().startswith("mailto:"):
            email = unquote(href[7:].split("?")[0]).lower()
            if EMAIL.fullmatch(email) and email.split("@")[0].split("+")[0] in ROLE_MAILBOXES:
                contacts.append(["email", email, contact_role(label + " " + email.split("@")[0])])
        elif href.lower().startswith("tel:"):
            phone = unquote(href[4:]).strip()
            if valid_phone(phone):
                contacts.append(["phone", phone, contact_role(label)])
        else:
            try:
                target = normalize(urljoin(url, href))
            except ValueError:
                continue
            parts = urlsplit(target)
            if parts.hostname in {"wa.me", "api.whatsapp.com"}:
                number = parts.path.strip("/") if parts.hostname == "wa.me" else dict(httpx.QueryParams(parts.query)).get("phone", "")
                if number.isascii() and number.isdigit() and 8 <= len(number) <= 15:
                    contacts.append(["whatsapp", "https://wa.me/" + number, contact_role(label)])
            if re.search(r"contact|צור קשר", label, re.I) and parts.hostname == urlsplit(url).hostname:
                contacts.append(["contact_page", target, "official contact page"])
            links.append([target, label])
    for tag in soup(["script", "style", "noscript", "template", "svg"]):
        tag.decompose()
    segments = list(soup.stripped_strings)
    visible = " ".join(segments)
    placeholders = dict.fromkeys(
        " ".join(field["placeholder"].split())
        for field in soup.select("form input[placeholder], form textarea[placeholder]", limit=40)
        if not field.has_attr("hidden") and field.get("type", "").lower() != "hidden"
        and field["placeholder"].strip()
    )
    for email in EMAIL.findall(visible):
        if email.lower().split("@")[0].split("+")[0] in ROLE_MAILBOXES:
            contacts.append(["email", email.lower(), contact_role(email.split("@")[0])])
    for tag in soup.select("[itemprop=telephone]"):
        for phone in PHONE.findall(tag.get_text(" ", strip=True)):
            if valid_phone(phone):
                contacts.append(["phone", phone, "general business channel"])
    challenge = title.lower().strip() in {"just a moment...", "access denied", "verify you are human", "attention required!"}
    status = "BLOCKED" if challenge else "ACCESSIBLE" if len(visible) >= 45 else "THIN"
    excerpt = visible[:limit]
    if placeholders:
        guidance = ("\nForm placeholders: " + " | ".join(placeholders))[:min(limit // 3, 1000)]
        excerpt = visible[:limit - len(guidance)].rstrip() + guidance
    return Page(url, now(), status, title[:200], excerpt, pub,
                links[:250], technologies, contacts if status == "ACCESSIBLE" else [],
                "PLAYWRIGHT" if rendered else "HTTP")


def valid_phone(phone: str) -> bool:
    return bool(PHONE.fullmatch(phone) and 7 <= len(re.sub(r"\D", "", phone)) <= 15)


def source_for(page: Page, kind: str) -> Source:
    key = "S-" + hashlib.sha256(page.url.encode()).hexdigest()[:16]
    verified = page.state == "ACCESSIBLE"
    return Source(source_id=key, url=page.url, source_type=kind, title=page.title,
                  retrieved_at=page.stamp, publication_date=page.date, excerpt=page.text,
                  extracted_finding=("Page retrieved. Visible indicators: " + ", ".join(page.technologies or []))
                  if verified else page.state,
                  accessibility=page.state, verification="FULL_PAGE" if verified else "UNVERIFIED",
                  technologies=page.technologies or [], retrieval_method=page.method)


class Crawler:
    def __init__(self, settings: Settings, store: Store, client: httpx.Client | None = None):
        self.settings = settings
        self.store = store
        self.client = client or make_client(settings)
        self.locks = defaultdict(threading.Lock)
        self.last = {}
        self.robots = {}
        self.browser_issue = ""

    def close(self):
        self.client.close()

    def request(self, url: str, limit: int | None = None):
        domain = urlsplit(url).hostname.removeprefix("www.")
        cap = limit or self.settings.max_bytes
        for attempt in range(self.settings.retries + 1):
            retry_after = ""
            try:
                with self.locks[domain]:
                    delay = self.settings.domain_delay - (time.monotonic() - self.last.get(domain, 0))
                    if delay > 0:
                        time.sleep(delay)
                    self.last[domain] = time.monotonic()
                    with self.client.stream("GET", url) as response:
                        status = response.status_code
                        headers = dict(response.headers)
                        parts, size = [], 0
                        if 200 <= status < 300:
                            deadline = time.monotonic() + self.settings.http_timeout
                            for chunk in response.iter_bytes():
                                if time.monotonic() > deadline:
                                    return 408, headers, b"", response.encoding
                                size += len(chunk)
                                if size > cap:
                                    return 413, headers, b"", response.encoding
                                parts.append(chunk)
                        result = status, headers, b"".join(parts), response.encoding
                if status not in RETRYABLE or attempt == self.settings.retries:
                    return result
                retry_after = headers.get("retry-after", "")
            except httpx.HTTPError:
                if attempt == self.settings.retries:
                    return 0, {}, b"", None
            if retry_after.isdigit() and int(retry_after) > 10:
                return result
            time.sleep(max(2 ** attempt, int(retry_after) if retry_after.isdigit() else 0))
        raise AssertionError("Request retry loop must return")

    def robots_state(self, url: str) -> str:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self.robots:
            address = origin + "/robots.txt"
            status, headers, body, _ = self.request(address, 128000)
            for _ in range(3):
                if status not in REDIRECTS:
                    break
                try:
                    address = normalize(urljoin(address, headers["location"]))
                except (ValueError, KeyError):
                    status = 0
                    break
                status, headers, body, _ = self.request(address, 128000)
            parser = RobotFileParser()
            if status == 200:
                parser.parse(body.decode("utf-8", "replace").splitlines())
            elif status in (404, 410):
                parser.allow_all = True
            else:
                parser.disallow_all = True
            self.robots[origin] = parser, status
        parser, status = self.robots[origin]
        if status == 0:
            return "NETWORK_ERROR"
        return "ALLOWED" if parser.can_fetch(AGENT, url) else "ROBOTS_UNAVAILABLE_OR_DISALLOWED"

    def fetch(self, raw_url: str, refresh: bool = False, *, max_age: int | None = None) -> Page:
        initial = normalize(raw_url)
        key = f"page:3:{self.settings.page_chars}:{self.settings.javascript}:{initial}"
        ttl = self.settings.source_days if max_age is None else max_age
        if not refresh and (cached := self.store.cache_get(key, ttl)):
            return Page(**cached)
        url = initial
        page = Page(url, now(), "REDIRECT_LIMIT")
        for _ in range(7):
            if (robots := self.robots_state(url)) != "ALLOWED":
                return Page(url, now(), robots)
            status, headers, body, encoding = self.request(url)
            if status in REDIRECTS:
                try:
                    url = normalize(urljoin(url, headers["location"]))
                except (KeyError, ValueError):
                    return Page(url, now(), "UNSAFE_REDIRECT")
                continue
            if status != 200:
                return Page(url, now(), f"HTTP_{status}" if status else "NETWORK_ERROR")
            media = headers.get("content-type", "").lower()
            if media and not any(token in media for token in ("text/html", "application/xhtml+xml")):
                return Page(url, now(), "UNSUPPORTED_CONTENT")
            html = body.decode(encoding or "utf-8", "replace")
            page = extract(html, url, self.settings.page_chars)
            if page.state == "THIN" and self.settings.javascript:
                page = self.render(url, html, page)
            break
        if page.state == "ACCESSIBLE":
            self.store.cache_put(key, asdict(page), page.stamp)
            if url != initial:
                canonical_key = f"page:3:{self.settings.page_chars}:{self.settings.javascript}:{url}"
                self.store.cache_put(canonical_key, asdict(page), page.stamp)
        return page

    def render(self, url: str, html: str, fallback: Page) -> Page:
        try:
            from playwright.sync_api import Error, sync_playwright
        except ImportError:
            self.browser_issue = "Playwright is unavailable for a thin page"
            return fallback
        try:
            with sync_playwright() as driver:
                browser = driver.chromium.launch(chromium_sandbox=True, args=[
                    "--host-resolver-rules=MAP * ~NOTFOUND", "--disable-background-networking",
                    "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=<-loopback>",
                    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--disable-quic",
                ])
                context = browser.new_context(service_workers="block", accept_downloads=False)
                remaining = 12
                deadline = time.monotonic() + min(self.settings.http_timeout, 12)

                def route(request_route):
                    nonlocal remaining
                    req = request_route.request
                    try:
                        target = normalize(req.url)
                    except ValueError:
                        request_route.abort()
                        return
                    if req.method != "GET" or time.monotonic() >= deadline:
                        request_route.abort()
                    elif target == url and req.resource_type == "document":
                        request_route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
                    elif (remaining > 0 and req.resource_type in {"script", "stylesheet", "xhr", "fetch"}
                          and same_site(url, target, self.settings.shared_hosts) and self.robots_state(target) == "ALLOWED"):
                        remaining -= 1
                        status, headers, body, _ = self.request(target)
                        if status == 200:
                            request_route.fulfill(status=200, content_type=headers.get("content-type", "text/plain"), body=body)
                        else:
                            request_route.abort()
                    else:
                        request_route.abort()

                context.route("**/*", route)
                context.route_web_socket("**/*", lambda session: session.close())
                page = context.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=int(self.settings.http_timeout * 1000))
                page.wait_for_timeout(500)
                result = extract(page.content(), url, self.settings.page_chars, rendered=True)
                browser.close()
                if result.state == "ACCESSIBLE":
                    return result
        except Error:
            self.browser_issue = "JavaScript fallback failed or Chromium is not installed"
            return fallback
        self.browser_issue = "JavaScript fallback did not yield sufficient public text"
        return fallback

    def collect(self, home: Page, count: int, refresh: bool, *, max_age: int | None = None) -> list[Page]:
        pages = [home]
        if home.state != "ACCESSIBLE":
            return pages
        attempted = {page.url for page in pages}
        while len(attempted) < count:
            links = {}
            for page in pages:
                for target, label in page.links or []:
                    if target not in attempted and same_site(home.url, target, self.settings.shared_hosts):
                        path = unquote(urlsplit(target).path).lower()
                        if re.search(r"\.(?:pdf|zip|png|jpg|svg|mp4)$|/(?:logout|signout|wp-admin)(?:/|$)", path):
                            continue
                        haystack = path + " " + label.lower()
                        rank = max((3 - index for index, group in enumerate(PAGE_TERMS)
                                    if any(term in haystack for term in group)), default=0)
                        if rank:
                            links[target] = max(links.get(target, 0), rank)
            if not links:
                break
            target = min(links, key=lambda link: (-links[link], len(link), link))
            attempted.add(target)
            page = self.fetch(target, refresh, max_age=max_age)
            if page.url not in {item.url for item in pages} and same_site(home.url, page.url, self.settings.shared_hosts):
                pages.append(page)
        return pages


def extract_contacts(pages: list[Page], sources: list[Source]) -> list[Contact]:
    by_url = {source.url: source.source_id for source in sources if source.verification == "FULL_PAGE"}
    found = {}
    for page in pages:
        if page.url not in by_url:
            continue
        for kind, value, role in page.contacts or []:
            if kind == "contact_page" and value not in by_url:
                continue
            key = (kind, re.sub(r"\D", "", value) if kind == "phone" else value)
            new = Contact(kind=kind, value=value, role=role, source_id=by_url[page.url])
            if key not in found or (found[key].role.startswith("general") and not role.startswith("general")):
                found[key] = new
    return list(found.values())
