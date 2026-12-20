"""Optional URL fetching for the servers (Open WebUI loader, MCP) and demos.

    pip install "chromerag[fetch]"     # uses httpx; without it the standard library's urllib is used

The core library never touches the network: ``ChromeRAG().extract`` takes an HTML string. This
module is used only by ``chromerag serve`` and ``chromerag-mcp``, which receive URLs. It fetches one
page with a timeout, a size cap and an HTML content-type check, and by default refuses hosts that
resolve to private, loopback, link-local or reserved addresses, so a server cannot be used to read
internal services. Pass ``allow_private=True`` (``--allow-private-hosts``) to fetch intranet pages.
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from chromerag import __version__

USER_AGENT = f"ChromeRAG/{__version__} (+https://github.com/pedapudibhargav/ChromeRAG)"
DEFAULT_TIMEOUT = 20.0
DEFAULT_MAX_BYTES = 10_000_000
_HTML_TYPES = ("text/html", "application/xhtml+xml")
_ACCEPT = "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5"


class FetchError(Exception):
    """A URL could not be fetched as an HTML page."""


@dataclass(frozen=True)
class FetchedPage:
    url: str  # the URL that was asked for
    final_url: str  # after redirects
    status: int
    html: str


def _httpx() -> Any:
    try:
        import httpx
    except ImportError:
        return None
    return httpx


def _decode(body: bytes, charset: str | None) -> str:
    try:
        return body.decode(charset or "utf-8", errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def _check_type_and_size(url: str, content_type: str | None, content_length: str | None, max_bytes: int) -> None:
    ctype = (content_type or "").split(";", 1)[0].strip().lower()
    if ctype and ctype not in _HTML_TYPES:
        raise FetchError(f"not an HTML page ({ctype}): {url}")
    if content_length and content_length.isdigit() and int(content_length) > max_bytes:
        raise FetchError(f"page larger than {max_bytes} bytes: {url}")


def _fetch_urllib(url: str, *, timeout: float, max_bytes: int, allow_private: bool) -> FetchedPage:
    """Standard-library fallback when httpx is not installed (same checks as the httpx path)."""
    import urllib.error
    import urllib.request

    class CheckedRedirect(urllib.request.HTTPRedirectHandler):
        max_redirections = 5

        def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
            check_url(newurl, allow_private=allow_private)
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    opener = urllib.request.build_opener(CheckedRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": _ACCEPT})
    try:
        with opener.open(request, timeout=timeout) as response:
            _check_type_and_size(
                url, response.headers.get("content-type"), response.headers.get("content-length"), max_bytes
            )
            body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                raise FetchError(f"page larger than {max_bytes} bytes: {url}")
            html = _decode(body, response.headers.get_content_charset())
            return FetchedPage(url=url, final_url=response.geturl(), status=response.status, html=html)
    except FetchError:
        raise
    except urllib.error.HTTPError as exc:
        raise FetchError(f"HTTP {exc.code} for {url}") from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise FetchError(f"{type(exc).__name__} for {url}: {exc}") from exc


def check_url(url: str, *, allow_private: bool = False) -> None:
    """Raise ``FetchError`` unless ``url`` is http(s) and (by default) resolves to public addresses only."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise FetchError(f"only http and https URLs are supported: {url!r}")
    host = parts.hostname
    if not host:
        raise FetchError(f"URL has no host: {url!r}")
    if allow_private:
        return
    try:
        addresses = [ipaddress.ip_address(host)]  # IP literal: no lookup
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80))
        except OSError as exc:
            raise FetchError(f"cannot resolve host {host!r}: {exc}") from exc
        addresses = [ipaddress.ip_address(info[4][0].split("%", 1)[0]) for info in infos]
    for address in addresses:
        if not address.is_global:
            raise FetchError(
                f"host {host!r} resolves to a non-public address ({address}); "
                "start the server with --allow-private-hosts to fetch internal pages"
            )


def fetch_html(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
    allow_private: bool = False,
    client: Any | None = None,
) -> FetchedPage:
    """Fetch one HTML page. Raises ``FetchError`` for every failure (bad URL, network, status, type, size).

    ``client`` may be an ``httpx.Client`` (tests pass one with a mock transport); every request,
    including each redirect hop, is checked with :func:`check_url`. Without httpx installed (and no
    ``client``), the standard library's urllib is used with the same checks.
    """
    check_url(url, allow_private=allow_private)
    httpx = _httpx()
    if httpx is None and client is None:
        return _fetch_urllib(url, timeout=timeout, max_bytes=max_bytes, allow_private=allow_private)

    def hook(request: Any) -> None:
        check_url(str(request.url), allow_private=allow_private)

    own = client is None
    if own:
        client = httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            max_redirects=5,
            headers={"User-Agent": USER_AGENT, "Accept": _ACCEPT},
        )
    try:
        client.event_hooks.setdefault("request", [])
        client.event_hooks["request"] = [*client.event_hooks["request"], hook]
        try:
            with client.stream("GET", url) as response:
                if response.status_code >= 400:
                    raise FetchError(f"HTTP {response.status_code} for {url}")
                _check_type_and_size(
                    url, response.headers.get("content-type"), response.headers.get("content-length"), max_bytes
                )
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        raise FetchError(f"page larger than {max_bytes} bytes: {url}")
                html = _decode(bytes(body), response.charset_encoding)
                return FetchedPage(url=url, final_url=str(response.url), status=response.status_code, html=html)
        except FetchError:
            raise
        except httpx.HTTPError as exc:
            raise FetchError(f"{type(exc).__name__} for {url}: {exc}") from exc
    finally:
        if own:
            client.close()
        else:
            client.event_hooks["request"] = [h for h in client.event_hooks["request"] if h is not hook]
