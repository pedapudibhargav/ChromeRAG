"""Optional URL fetching for the servers (Open WebUI loader, MCP) and demos.

    pip install "chromerag[fetch]"     # uses httpx; without it the standard library's urllib is used

The core library never touches the network: ``ChromeRAG().extract`` takes an HTML string. This
module is used only by ``chromerag serve`` and ``chromerag-mcp``, which receive URLs. It fetches one
page with a timeout, a size cap and an HTML content-type check, and by default refuses hosts that
resolve to private, loopback, link-local, multicast or reserved addresses, so a server cannot be used to
read internal services. Each host, redirects included, is looked up once; every address in the answer must
be public, and the connection goes to one of those addresses.

``timeout`` is the wait for each connection attempt and each read. The whole fetch, redirects included, may
take ``TOTAL_TIMEOUT_FACTOR`` times as long. A few steps are not cut off at that limit: a TLS handshake (at most
about one more ``timeout``), a name lookup that hangs in the system resolver, and, with ``allow_private=True``, a host
with many addresses that do not answer.

Proxy settings (``HTTP_PROXY``, ``HTTPS_PROXY``, ``ALL_PROXY`` and the system's) are ignored by default: a
proxy looks up the host itself, so the check would not hold. Pass ``allow_private=True``
(``--allow-private-hosts``) to fetch intranet pages or to go through a proxy; nothing is checked then.
"""

from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
import string
import threading
import time
import urllib.error
import urllib.request
from contextlib import suppress
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit

from chromerag import __version__

USER_AGENT = f"ChromeRAG/{__version__} (+https://github.com/pedapudibhargav/ChromeRAG)"
DEFAULT_TIMEOUT = 20.0
TOTAL_TIMEOUT_FACTOR = 3
MAX_REDIRECTS = 5
DEFAULT_MAX_BYTES = 10_000_000
_HTML_TYPES = ("text/html", "application/xhtml+xml")
_ACCEPT = "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5"

_NAT64 = ipaddress.IPv6Network("64:ff9b::/96")  # the last 32 bits are the IPv4 address that is reached
_GLOBAL_UNICAST = ipaddress.IPv6Network("2000::/3")
# Tunnels inside 2000::/3 that lead to an embedded IPv4 address: Teredo and 6to4, both obsolete.
_TUNNELS = (ipaddress.IPv6Network("2001::/32"), ipaddress.IPv6Network("2002::/16"))
_SPECIAL_IPV4 = (
    ipaddress.IPv4Network("192.0.0.0/24"),  # protocol assignments; older Python versions call parts of it global
    ipaddress.IPv4Network("168.63.129.16/32"),  # a public address that Azure uses for an internal service
)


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


def _is_public(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """True for an address on the public internet. Stricter than ``is_global``, which also varies by Python version."""
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is not None:
            address = address.ipv4_mapped
        elif address in _NAT64:
            address = ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)
        elif address not in _GLOBAL_UNICAST or any(address in network for network in _TUNNELS):
            return False  # includes the local-use NAT64 prefix 64:ff9b:1::/48
    if any(address in network for network in _SPECIAL_IPV4):
        return False
    return address.is_global and not address.is_multicast


def _split_url(url: str) -> tuple[str, int]:
    """Host and port of an http(s) URL; ``FetchError`` for anything else."""
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError as exc:
        raise FetchError(f"invalid URL {url!r}: {exc}") from exc
    if parts.scheme not in ("http", "https"):
        raise FetchError(f"only http and https URLs are supported: {url!r}")
    if not host:
        raise FetchError(f"URL has no host: {url!r}")
    return host, port or (443 if parts.scheme == "https" else 80)


def _public_addresses(host: str, port: int) -> list[str]:
    """Look ``host`` up once and return its addresses; ``FetchError`` unless all of them are public."""
    try:
        addresses = [ipaddress.ip_address(host)]  # IP literal: no lookup
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except (OSError, UnicodeError) as exc:
            raise FetchError(f"cannot resolve host {host!r}: {exc}") from exc
        addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    if not addresses:
        raise FetchError(f"cannot resolve host {host!r}: no addresses")
    for address in addresses:
        if not _is_public(address):
            raise FetchError(
                f"host {host!r} resolves to a non-public address ({address}); "
                "start the server with --allow-private-hosts to fetch internal pages"
            )
    return list(dict.fromkeys(map(str, addresses)))


def check_url(url: str, *, allow_private: bool = False) -> None:
    """Raise ``FetchError`` unless ``url`` is http(s) and (by default) resolves to public addresses only.

    A later connection by host name may get another DNS answer. ``fetch_html`` connects to the checked address.
    """
    host, port = _split_url(url)
    if not allow_private:
        _public_addresses(host, port)


class _Deadline:
    """The time limit for one whole fetch.

    Socket timeouts start again with every read, so a page that arrives a few bytes at a time never reaches them.
    When the time is up, a timer shuts the current connection down, which ends any read in progress.
    """

    def __init__(self, url: str, seconds: float) -> None:
        self.url = url
        self.seconds = seconds
        self.expired = False
        self.sock: socket.socket | None = None  # the current connection
        self._end = time.monotonic() + seconds
        self._timer = threading.Timer(seconds, self._expire)
        self._timer.daemon = True

    def __enter__(self) -> _Deadline:
        self._timer.start()
        return self

    def __exit__(self, exc_type: object, exc: BaseException | None, traceback: object) -> None:
        self._timer.cancel()
        if self.expired:  # also when the fetch seemed to succeed: a connection that was cut can look like a page's end
            raise self._error() from exc

    def _error(self) -> FetchError:
        return FetchError(f"fetch took longer than {self.seconds:g} seconds: {self.url}")

    def _expire(self) -> None:
        self.expired = True
        self._cut()

    def _cut(self) -> None:
        if self.sock is not None:
            with suppress(OSError):  # already closed
                # Not SSLSocket.shutdown, which would drop the TLS state while another thread is reading.
                socket.socket.shutdown(self.sock, socket.SHUT_RDWR)

    def left(self, limit: float) -> float:
        """The timeout for the next connection attempt: ``limit``, or less when little time is left."""
        left = self._end - time.monotonic()
        if left <= 0:
            raise self._error()
        return min(limit, left)

    def watch(self, sock: socket.socket) -> None:
        self.sock = sock
        if self.expired:
            self._cut()

    def trace(self, event: str, info: dict[str, Any]) -> None:
        """httpx's ``trace`` extension: called for each step of a request."""
        if event.endswith((".connect_tcp.complete", ".start_tls.complete")):
            self.watch(info["return_value"].get_extra_info("socket"))


def _connect_public(host: str, port: int, timeout: float, deadline: _Deadline) -> socket.socket:
    """Connect to the first address of ``host`` that answers, after checking all of them."""
    error: OSError | None = None
    for address in _public_addresses(host, port):
        try:
            return socket.create_connection((address, port), deadline.left(timeout))
        except OSError as exc:
            error = exc
    assert error is not None  # _public_addresses returns at least one address
    raise error


class _HTTPConnection(http.client.HTTPConnection):
    def __init__(self, *args: Any, deadline: _Deadline, public_only: bool, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.deadline = deadline
        self.public_only = public_only

    def connect(self) -> None:
        if self.public_only:
            self.sock = _connect_public(self.host, self.port, self.timeout, self.deadline)
            self.sock.settimeout(self.timeout)
        else:
            self.timeout = self.deadline.left(self.timeout)
            super().connect()
        self.deadline.watch(self.sock)


class _HTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *args: Any, deadline: _Deadline, public_only: bool, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.deadline = deadline
        self.public_only = public_only

    def connect(self) -> None:
        if self.public_only:
            context = ssl.create_default_context()
            context.set_alpn_protocols(["http/1.1"])
            sock = _connect_public(self.host, self.port, self.timeout, self.deadline)
            sock.settimeout(self.timeout)
            self.deadline.watch(sock)
            try:
                self.sock = context.wrap_socket(sock, server_hostname=self.host)  # checks the certificate for the name
            except BaseException:
                sock.close()
                raise
        else:
            self.timeout = self.deadline.left(self.timeout)
            super().connect()
        self.deadline.watch(self.sock)


class _HTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, **options: Any) -> None:
        super().__init__()
        self.options = options

    def http_open(self, req: urllib.request.Request) -> Any:
        return self.do_open(_HTTPConnection, req, **self.options)  # type: ignore[arg-type]


class _HTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, **options: Any) -> None:
        super().__init__()
        self.options = options

    def https_open(self, req: urllib.request.Request) -> Any:
        return self.do_open(_HTTPSConnection, req, **self.options)  # type: ignore[arg-type]


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections = MAX_REDIRECTS

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        fp.close()  # urllib would read the whole body of the redirect, whatever its size
        _split_url(newurl)  # urllib itself would also follow ftp
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _ascii_url(url: str) -> str:
    """Encode an international host name and non-ASCII characters, which urllib does not do itself."""
    parts = urlsplit(url)
    host = parts.hostname or ""
    if not host.isascii():
        port = f":{parts.port}" if parts.port else ""
        parts = parts._replace(netloc=host.encode("idna").decode("ascii") + port)
    path, query, fragment = (quote(part, safe=string.punctuation) for part in parts[2:])
    return parts._replace(path=path, query=query, fragment=fragment).geturl()


def _fetch_urllib(
    url: str, *, timeout: float, max_bytes: int, allow_private: bool, deadline: _Deadline
) -> FetchedPage:
    """Standard-library fallback when httpx is not installed (same checks as the httpx path)."""
    options = {"deadline": deadline, "public_only": not allow_private}
    handlers: list[Any] = [_CheckedRedirect, _HTTPHandler(**options), _HTTPSHandler(**options)]
    if not allow_private:
        handlers.append(urllib.request.ProxyHandler({}))
    opener = urllib.request.build_opener(*handlers)
    try:
        request = urllib.request.Request(_ascii_url(url), headers={"User-Agent": USER_AGENT, "Accept": _ACCEPT})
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
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
        raise FetchError(f"{type(exc).__name__} for {url}: {exc}{_proxy_note(allow_private)}") from exc


def _proxy_note(allow_private: bool) -> str:
    """Explain a failed direct connection on a network that has a proxy configured."""
    if allow_private or not {"http", "https", "all"} & urllib.request.getproxies().keys():
        return ""
    return " (proxy settings are ignored unless the server runs with --allow-private-hosts)"


def _public_client(httpx: Any, deadline: _Deadline, **options: Any) -> Any:
    """An ``httpx.Client`` that connects only to checked public addresses."""

    class PublicTransport(httpx.HTTPTransport):
        def handle_request(self, request: Any) -> Any:
            host, port = _split_url(str(request.url))
            timeouts = request.extensions["timeout"]
            deadline.sock = None
            error = None
            for address in _public_addresses(host, port):
                # Connect to the address. The Host header is already set; TLS uses the name for SNI and the certificate.
                pinned = httpx.Request(
                    request.method,
                    request.url.copy_with(host=address),
                    headers=request.headers,
                    stream=request.stream,
                    extensions={
                        **request.extensions,
                        "sni_hostname": request.url.raw_host.decode("ascii"),
                        "timeout": {**timeouts, "connect": deadline.left(timeouts["connect"])},
                        "trace": deadline.trace,
                    },
                )
                try:
                    return super().handle_request(pinned)
                except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                    if deadline.sock is not None:  # connected, so TLS failed: another address would not help
                        raise
                    error = exc
            assert error is not None  # _public_addresses returns at least one address
            raise error

    # No connection is reused: two hosts on one address must each pass their own certificate check.
    # A client with its own transport does not use proxy settings.
    return httpx.Client(transport=PublicTransport(limits=httpx.Limits(max_keepalive_connections=0)), **options)


def _fetch_httpx(
    httpx: Any, client: Any, url: str, *, max_bytes: int, check: bool, deadline: _Deadline
) -> FetchedPage:
    request = client.build_request("GET", url, extensions={"trace": deadline.trace})
    auth: dict[str, Any] = {}  # first request: the client's own login details, if it has any
    for _ in range(MAX_REDIRECTS + 1):
        check_url(str(request.url), allow_private=not check)
        response = client.send(request, stream=True, follow_redirects=False, **auth)
        try:
            if response.next_request is not None:
                request = response.next_request  # the body of the redirect is not read
                # httpx has kept or removed the Authorization header by host. Do not let the client add it again.
                auth = {"auth": None}
                continue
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
        finally:
            response.close()
    raise FetchError(f"more than {MAX_REDIRECTS} redirects: {url}")


def fetch_html(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
    allow_private: bool = False,
    client: Any | None = None,
) -> FetchedPage:
    """Fetch one HTML page. Raises ``FetchError`` for every failure (bad URL, network, status, type, size, time).

    ``timeout`` is in seconds, for each connection attempt and each read; the whole fetch may take
    ``TOTAL_TIMEOUT_FACTOR`` times as long. Without httpx installed (and no ``client``), the standard library's
    urllib is used with the same checks.

    ``client`` may be an ``httpx.Client`` (tests pass one with a mock transport). Every address it is sent to is
    checked with :func:`check_url`, but it connects in its own way and with its own timeouts: only the built-in
    clients are tied to the checked address. Redirects are followed whatever the client's ``follow_redirects`` says;
    its login details (``auth``) are not sent to another host. The limit for the whole fetch may not end a read on a
    connection that the client had already opened.
    """
    _split_url(url)
    httpx = _httpx()
    with _Deadline(url, TOTAL_TIMEOUT_FACTOR * timeout) as deadline:
        if httpx is None and client is None:
            return _fetch_urllib(
                url, timeout=timeout, max_bytes=max_bytes, allow_private=allow_private, deadline=deadline
            )
        own = None
        try:
            if client is None:
                options = {"timeout": timeout, "headers": {"User-Agent": USER_AGENT, "Accept": _ACCEPT}}
                own = httpx.Client(**options) if allow_private else _public_client(httpx, deadline, **options)
            # The built-in public client checks the address itself, so that the host is looked up only once.
            check = own is None and not allow_private
            return _fetch_httpx(httpx, client or own, url, max_bytes=max_bytes, check=check, deadline=deadline)
        except FetchError:
            raise
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            raise FetchError(f"{type(exc).__name__} for {url}: {exc}{_proxy_note(allow_private)}") from exc
        except (ImportError, ValueError) as exc:  # a proxy setting that httpx cannot use, such as SOCKS without socksio
            raise FetchError(f"cannot fetch {url}: {exc}") from exc
        finally:
            if own is not None:
                own.close()
