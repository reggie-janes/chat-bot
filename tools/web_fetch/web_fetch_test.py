import json

import httpx

from .web_fetch import fetch


def _mock_httpx_client(monkeypatch, handler):
    """Route all httpx.Client requests through a MockTransport that calls `handler`."""
    transport = httpx.MockTransport(handler)
    original = httpx.Client

    class _PatchedClient(original):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", _PatchedClient)


_HTML_PAGE = """
<!doctype html>
<html>
<head><title>Hello World</title></head>
<body>
  <nav>nav links</nav>
  <article>
    <h1>Hello World</h1>
    <p>This is the main content of the page. It is long enough that
    trafilatura should extract it as the body.</p>
    <p>Another paragraph with more substantive content for the extractor
    to latch onto.</p>
  </article>
  <footer>some footer</footer>
</body>
</html>
"""


def test_empty_url_returns_error():
    result = json.loads(fetch(""))
    assert "error" in result


def test_whitespace_url_returns_error():
    result = json.loads(fetch("   "))
    assert "error" in result


def test_url_without_scheme_returns_error():
    result = json.loads(fetch("example.com"))
    assert "error" in result
    assert "http" in result["error"].lower()


def test_successful_fetch(monkeypatch):
    def handler(request):
        return httpx.Response(200, html=_HTML_PAGE)

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(fetch("https://example.com/page"))
    assert "error" not in result
    assert result["url"] == "https://example.com/page"
    assert result["title"] == "Hello World"
    assert "main content" in result["content"]
    assert "nav links" not in result["content"]
    assert "some footer" not in result["content"]


def test_http_error_status(monkeypatch):
    def handler(request):
        return httpx.Response(404)

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(fetch("https://example.com/missing"))
    assert "error" in result
    assert "404" in result["error"]


def test_timeout(monkeypatch):
    def handler(request):
        raise httpx.TimeoutException("timed out")

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(fetch("https://example.com/"))
    assert "error" in result
    assert "timed out" in result["error"].lower()


def test_network_error(monkeypatch):
    def handler(request):
        raise httpx.ConnectError("refused")

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(fetch("https://example.com/"))
    assert "error" in result
    assert "ConnectError" in result["error"]


def test_unextractable_content(monkeypatch):
    def handler(request):
        return httpx.Response(200, html="<html><body></body></html>")

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(fetch("https://example.com/empty"))
    assert "error" in result
    assert "extract" in result["error"].lower()


def test_pdf_content_type_rejected(monkeypatch):
    def handler(request):
        return httpx.Response(
            200,
            content=b"%PDF-1.4 fake pdf bytes",
            headers={"content-type": "application/pdf"},
        )

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(fetch("https://example.com/file.pdf"))
    assert "error" in result
    assert "application/pdf" in result["error"]


def test_output_truncated(monkeypatch):
    long_paragraph = "lorem ipsum dolor sit amet " * 5000
    big_html = f"<html><head><title>Big</title></head><body><article><p>{long_paragraph}</p></article></body></html>"

    def handler(request):
        return httpx.Response(200, html=big_html)

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(fetch("https://example.com/big"))
    assert "error" not in result
    assert result["content"].endswith("[...truncated...]")
