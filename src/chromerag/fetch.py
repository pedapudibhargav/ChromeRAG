"""Optional URL fetching for the servers (Open WebUI loader, MCP) and demos.

    pip install "chromerag[fetch]"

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
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise ImportError('Fetching URLs needs httpx: pip install "chromerag[fetch]"') from exc
    return httpx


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
    including each redirect hop, is checked with :func:`check_url`.
    """
    httpx = _httpx()
    check_url(url, allow_private=allow_private)

    def hook(request: Any) -> None:
        check_url(str(request.url), allow_private=allow_private)

    own = client is None
    if own:
        client = httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            max_redirects=5,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5"},
        )
    try:
        client.event_hooks.setdefault("request", [])
        client.event_hooks["request"] = [*client.event_hooks["request"], hook]
        try:
            with client.stream("GET", url) as response:
                if response.status_code >= 400:
                    raise FetchError(f"HTTP {response.status_code} for {url}")
                ctype = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if ctype and ctype not in _HTML_TYPES:
                    raise FetchError(f"not an HTML page ({ctype}): {url}")
                declared = response.headers.get("content-length")
                if declared and declared.isdigit() and int(declared) > max_bytes:
                    raise FetchError(f"page larger than {max_bytes} bytes: {url}")
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        raise FetchError(f"page larger than {max_bytes} bytes: {url}")
                encoding = response.charset_encoding or "utf-8"
                try:
                    html = bytes(body).decode(encoding, errors="replace")
                except LookupError:
                    html = bytes(body).decode("utf-8", errors="replace")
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
