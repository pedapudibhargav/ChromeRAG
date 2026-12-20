"""URL fetching used by the servers: offline tests with an httpx mock transport."""

from __future__ import annotations

import socket

import pytest

httpx = pytest.importorskip("httpx")

from chromerag.fetch import FetchError, check_url, fetch_html  # noqa: E402

PUBLIC_IP = "93.184.215.14"


@pytest.fixture
def public_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every host name resolves to one public address; no real DNS lookup happens."""

    def fake(host: str, port: object, *args: object, **kwargs: object) -> list[tuple]:
        if host in ("localhost", "intranet.example"):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80))]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_IP, 80))]

    monkeypatch.setattr(socket, "getaddrinfo", fake)


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def test_check_url_rejects_bad_schemes_and_private_hosts(public_dns: None) -> None:
    for bad in ("ftp://example.com/x", "file:///etc/passwd", "javascript:alert(1)", "http:///nohost"):
        with pytest.raises(FetchError):
            check_url(bad)
    for private in ("http://127.0.0.1/", "http://10.0.0.5/", "http://[::1]/", "http://169.254.169.254/latest",
                    "http://localhost:8080/", "http://intranet.example/"):
        with pytest.raises(FetchError, match="non-public"):
            check_url(private)
        check_url(private, allow_private=True)
    check_url("https://docs.example.com/page")


def test_fetch_html_returns_decoded_page(public_dns: None) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = "<html><body><p>café</p></body></html>".encode("latin-1")
        return httpx.Response(200, content=body, headers={"content-type": "text/html; charset=iso-8859-1"})

    page = fetch_html("https://example.com/a", client=_client(handler))
    assert page.status == 200
    assert "café" in page.html
    assert page.final_url == "https://example.com/a"


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(404, text="nope", headers={"content-type": "text/html"}), "HTTP 404"),
        (httpx.Response(200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"}), "not an HTML"),
        (httpx.Response(200, content=b"x" * 2000, headers={"content-type": "text/html"}), "larger than"),
    ],
)
def test_fetch_html_errors(public_dns: None, response: httpx.Response, message: str) -> None:
    with pytest.raises(FetchError, match=message):
        fetch_html("https://example.com/a", client=_client(lambda request: response), max_bytes=1000)


def test_redirect_to_private_host_is_refused(public_dns: None) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "example.com":
            return httpx.Response(302, headers={"location": "http://127.0.0.1/admin"})
        return httpx.Response(200, text="<p>secret</p>", headers={"content-type": "text/html"})

    with pytest.raises(FetchError, match="non-public"):
        fetch_html("https://example.com/a", client=_client(handler))


def test_transport_errors_become_fetch_errors(public_dns: None) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(FetchError, match="ConnectError"):
        fetch_html("https://example.com/a", client=_client(handler))
