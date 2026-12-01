import httpx
import pytest

from posiblo.crawler import Crawler
from posiblo.storage import Store


def test_safe_redirect_cache_and_robots(tmp_path, configuration):
    settings, _ = configuration
    hits = []
    def transport(request):
        target = str(request.url)
        hits.append(target)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /blocked\n")
        if request.url.path == "/redirect":
            return httpx.Response(302, headers={"location": "http://127.0.0.1/private"})
        if request.url.path == "/alias":
            return httpx.Response(301, headers={"location": "/"})
        return httpx.Response(200, text="<main>Verified company text long enough to use. <a href='/contact'>Contact</a></main>",
                              headers={"Content-Type": "text/html"})
    crawler = Crawler(settings, Store(tmp_path / "test.db"), httpx.Client(transport=httpx.MockTransport(transport)))
    try:
        assert crawler.fetch("https://example.org/redirect").state == "UNSAFE_REDIRECT"
        assert crawler.fetch("https://example.org/blocked").state == "ROBOTS_UNAVAILABLE_OR_DISALLOWED"
        first = crawler.fetch("https://example.org/alias")
        assert first.url == "https://example.org/" and first.state == "ACCESSIBLE"
        assert crawler.fetch("https://example.org/alias").stamp == first.stamp
        pages = crawler.collect(first, 2, False)
        assert [page.url for page in pages] == ["https://example.org/", "https://example.org/contact"]
        assert "http://127.0.0.1/private" not in hits and "https://example.org/blocked" not in hits
        assert hits.count("https://example.org/alias") == 1
    finally:
        crawler.close()


def test_playwright_public_route_only(tmp_path, configuration):
    playwright = pytest.importorskip("playwright.sync_api")
    from pathlib import Path
    with playwright.sync_playwright() as driver:
        if not Path(driver.chromium.executable_path).is_file():
            pytest.skip("Chromium is not installed")
    settings, _ = configuration
    settings = settings.model_copy(update={"javascript": True})
    requests = []
    def transport(request):
        requests.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/script.js":
            return httpx.Response(200, headers={"Content-Type": "application/javascript"}, text="""
                document.querySelector('main').textContent = 'Public booking instructions rendered by a same-origin script.';
                fetch('http://127.0.0.1/protected').catch(() => null);
            """)
        return httpx.Response(200, headers={"Content-Type": "text/html"},
                              text='<main></main><script src="/script.js"></script>')
    crawler = Crawler(settings, Store(tmp_path / "browser.db"), httpx.Client(transport=httpx.MockTransport(transport)))
    try:
        rendered = crawler.fetch("https://render.example.com/")
        assert rendered.state == "ACCESSIBLE", crawler.browser_issue
        assert "Public booking instructions" in rendered.text
        assert requests == ["https://render.example.com/robots.txt", "https://render.example.com/",
                            "https://render.example.com/script.js"]
    finally:
        crawler.close()
