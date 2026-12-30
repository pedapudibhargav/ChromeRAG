"""The public-address guard of ``chromerag.fetch``, on both fetch paths (httpx and urllib).

Offline: DNS answers come from a table, and connections to the made-up public address end at a server on this machine.
"""

from __future__ import annotations

import http.server
import importlib.util
import ipaddress
import os
import shutil
import socket
import ssl
import subprocess
import threading
import time
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path

import pytest

from chromerag import fetch
from chromerag.fetch import FetchError, check_url, fetch_html

PUBLIC = "93.184.215.14"
PUBLIC_V6 = "2606:2800:21f:cb07:6820:80da:af6b:8b2c"


class Net:
    """Fake DNS and routing. ``dns[host]`` holds successive answers; the last one repeats."""

    def __init__(self) -> None:
        self.dns: dict[str, list[list[str]]] = {}
        self.dialed: list[str] = []
        self.requests: list[tuple[str, str]] = []  # (Host header, path) seen by the local server
        self.dead: set[str] = set()  # refuse the connection
        self.silent: set[str] = set()  # do not answer until the timeout
        self.sent = 0  # bytes of a redirect body written by the local server
        self.port = 0

    def lookup(self, host: str) -> list[str]:
        try:
            return [str(ipaddress.ip_address(host))]  # a literal is never looked up
        except ValueError:
            answers = self.dns[host]
            return answers.pop(0) if len(answers) > 1 else answers[0]


def _serve(net: Net, tls: ssl.SSLContext | None = None) -> http.server.ThreadingHTTPServer:
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # keeps connections open, as real servers do

        def drip(self, head: bytes, piece: bytes, seconds: float) -> None:
            """Send a piece every 50 ms: each read is fast, the whole answer is not."""
            self.close_connection = True
            self.wfile.write(head)
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                self.wfile.write(piece)
                time.sleep(0.05)

        def do_GET(self) -> None:
            net.requests.append((self.headers["Host"], self.path))
            ok = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n"
            with suppress(OSError):  # the client may hang up
                if self.path == "/slow-page":
                    return self.drip(ok + b"\r\n", b"<p>x</p>", 0.6)
                if self.path == "/endless-page":
                    return self.drip(ok + b"\r\n", b"<p>x</p>", 8)
                if self.path == "/endless-headers":
                    return self.drip(ok + b"X-Slow: ", b"x", 8)
                if self.path.startswith("/big-to/"):
                    self.close_connection = True
                    location = self.path.removeprefix("/big-to/").encode()
                    self.wfile.write(b"HTTP/1.1 302 Found\r\nLocation: " + location + b"\r\nConnection: close\r\n\r\n")
                    for _ in range(64):
                        self.wfile.write(bytes(1 << 20))
                        net.sent += 1 << 20
                    return None
            body = f"<p>served {self.path}</p>".encode()
            if self.path.startswith("/to/"):
                self.send_response(302)
                self.send_header("Location", self.path.removeprefix("/to/"))
                body = b""
            else:
                self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.handle_error = lambda *args: None  # type: ignore[method-assign]  # refused TLS handshakes are expected
    if tls:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    return server


@pytest.fixture
def net(monkeypatch: pytest.MonkeyPatch) -> Iterator[Net]:
    net = Net()
    server = _serve(net)
    net.port = server.server_port
    real_connect = socket.create_connection
    real_getaddrinfo = socket.getaddrinfo

    def getaddrinfo(host, port, *args, **kwargs):  # type: ignore[no-untyped-def]
        infos = []
        for ip in net.lookup(host):
            family = socket.AF_INET6 if ":" in ip else socket.AF_INET
            infos.append((family, socket.SOCK_STREAM, 6, "", (ip, port, 0, 0) if ":" in ip else (ip, port)))
        return infos

    def create_connection(address, timeout=None, source_address=None, **kwargs):  # type: ignore[no-untyped-def]
        ip = net.lookup(address[0])[0]  # as the real function does for a name
        net.dialed.append(ip)
        if ip in net.dead:
            raise ConnectionRefusedError(f"{ip} refused")
        if ip in net.silent:
            time.sleep(timeout)
            raise TimeoutError("timed out")
        with monkeypatch.context() as patch:
            patch.setattr(socket, "getaddrinfo", real_getaddrinfo)
            return real_connect(("127.0.0.1", address[1]), timeout)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    for name in ("http_proxy", "https_proxy", "all_proxy", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    yield net
    server.shutdown()
    server.server_close()


@pytest.fixture(params=["httpx", "urllib"])
def path(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    if request.param == "httpx":
        pytest.importorskip("httpx")
    else:
        monkeypatch.setattr(fetch, "_httpx", lambda: None)
    return request.param


def test_public_host_is_fetched_at_the_checked_address(net: Net, path: str) -> None:
    net.dns["docs.test"] = [[PUBLIC]]
    page = fetch_html(f"http://docs.test:{net.port}/a?b=1")
    assert page.html == "<p>served /a?b=1</p>"
    assert page.final_url == f"http://docs.test:{net.port}/a?b=1"  # the name, not the address
    assert net.requests == [(f"docs.test:{net.port}", "/a?b=1")]
    assert net.dialed == [PUBLIC]


def test_changing_dns_answer_cannot_reach_a_private_address(net: Net, path: str) -> None:
    net.dns["changing.test"] = [[PUBLIC], ["127.0.0.1"]]
    page = fetch_html(f"http://changing.test:{net.port}/")
    assert net.dialed == [PUBLIC]  # looked up once, and that answer is the one used
    assert page.status == 200
    net.dialed.clear()
    with pytest.raises(FetchError, match="non-public"):
        fetch_html(f"http://changing.test:{net.port}/")
    assert net.dialed == []


def test_every_redirect_hop_is_checked_and_pinned(net: Net, path: str) -> None:
    net.dns["start.test"] = [[PUBLIC]]
    net.dns["changing.test"] = [[PUBLIC], ["127.0.0.1"]]
    net.dns["inside.test"] = [["10.0.0.5"]]
    start = f"http://start.test:{net.port}/to/"
    page = fetch_html(f"{start}http://changing.test:{net.port}/end")
    assert page.final_url == f"http://changing.test:{net.port}/end"
    assert net.dialed == [PUBLIC, PUBLIC]
    for target in ("http://inside.test/", "http://127.0.0.1/", "http://[::ffff:10.0.0.5]/"):
        net.dialed.clear()
        with pytest.raises(FetchError, match="non-public"):
            fetch_html(start + target)
        assert net.dialed == [PUBLIC]  # the first hop only
    with pytest.raises(FetchError):
        fetch_html(f"{start}ftp://start.test/x")


def test_one_private_answer_among_public_ones_is_refused(net: Net, path: str) -> None:
    for answer in ([PUBLIC, "10.0.0.5"], ["fd00::1", PUBLIC]):
        net.dns["mixed.test"] = [answer]
        with pytest.raises(FetchError, match="non-public"):
            fetch_html(f"http://mixed.test:{net.port}/")
    assert net.dialed == []


def test_next_address_is_tried_when_one_does_not_answer(net: Net, path: str) -> None:
    net.dns["two.test"] = [[PUBLIC_V6, PUBLIC]]
    net.dead = {PUBLIC_V6}
    assert fetch_html(f"http://two.test:{net.port}/").status == 200
    assert net.dialed == [PUBLIC_V6, PUBLIC]
    net.dead = {PUBLIC_V6, PUBLIC}
    with pytest.raises(FetchError, match="refused"):
        fetch_html(f"http://two.test:{net.port}/")


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1", "10.0.0.5", "169.254.169.254", "100.64.0.1", "0.0.0.0", "224.0.0.1", "239.1.1.1", "255.255.255.255",
        "192.0.0.9", "192.0.0.192",  # protocol assignments; public in some Python versions
        "168.63.129.16", "64:ff9b::a83f:8110",  # an internal service of Azure
        "::", "::1", "fe80::1", "fd00::1", "fec0::1", "ff02::1", "ff0e::1",
        "::ffff:127.0.0.1", "::ffff:10.0.0.5",  # IPv4-mapped
        "::127.0.0.1",  # IPv4-compatible (obsolete)
        "64:ff9b::7f00:1", "64:ff9b::a00:5", "64:ff9b::e000:1",  # NAT64
        "64:ff9b:1::7f00:1", "64:ff9b:1:7f00:0:100::",  # NAT64, local-use prefix
        "2002:7f00:1::", "2002:a00:5::1",  # 6to4
        "2001:0:5ef5:79fb:0:59f:80ff:fffe",  # Teredo, client 127.0.0.1
    ],
)
def test_non_public_addresses_are_refused(net: Net, address: str) -> None:
    net.dns["name.test"] = [[address]]
    literal = f"[{address}]" if ":" in address else address
    for url in (f"http://{literal}/", "http://name.test/"):
        with pytest.raises(FetchError, match="non-public"):
            check_url(url)
        check_url(url, allow_private=True)


@pytest.mark.parametrize("address", [PUBLIC, PUBLIC_V6, f"::ffff:{PUBLIC}", "64:ff9b::5db8:d70e"])
def test_public_addresses_are_accepted(net: Net, path: str, address: str) -> None:
    literal = f"[{address}]" if ":" in address else address
    assert fetch_html(f"http://{literal}:{net.port}/").status == 200
    assert [ipaddress.ip_address(ip) for ip in net.dialed] == [ipaddress.ip_address(address)]


def test_unresolvable_and_malformed_hosts_are_fetch_errors(
    net: Net, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for error in (socket.gaierror("no such host"), UnicodeError("label too long")):

        def fail(*args: object, error: Exception = error, **kwargs: object) -> None:
            raise error

        monkeypatch.setattr(socket, "getaddrinfo", fail)
        with pytest.raises(FetchError, match="cannot resolve"):
            fetch_html("http://missing.test/")
    with pytest.raises(FetchError):
        fetch_html("http://[::1/")
    with pytest.raises(FetchError):
        fetch_html("http://docs.test:99999/")


def test_allow_private_reaches_intranet_hosts(net: Net, path: str) -> None:
    net.dns["intranet.test"] = [["10.0.0.5"]]
    assert fetch_html(f"http://intranet.test:{net.port}/x", allow_private=True).html == "<p>served /x</p>"
    assert fetch_html(f"http://127.0.0.1:{net.port}/to/http://intranet.test:{net.port}/y", allow_private=True).status == 200
    with pytest.raises(FetchError, match="http"):
        fetch_html("file:///etc/hosts", allow_private=True)


def test_proxy_settings_are_used_only_with_allow_private(net: Net, path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    net.dns["proxy.test"] = [["10.0.0.9"]]
    net.dns["docs.test"] = [[PUBLIC]]
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, f"http://proxy.test:{net.port}")
    fetch_html(f"http://docs.test:{net.port}/")
    assert net.dialed == [PUBLIC]
    net.dead = {PUBLIC}
    with pytest.raises(FetchError, match="proxy"):  # the message says why a proxy-only network fails
        fetch_html(f"http://docs.test:{net.port}/")
    net.dialed.clear()
    fetch_html(f"http://docs.test:{net.port}/", allow_private=True)
    assert net.dialed == ["10.0.0.9"]


def test_body_of_a_redirect_is_not_downloaded(net: Net, path: str) -> None:
    net.dns["docs.test"] = [[PUBLIC]]
    page = fetch_html(f"http://docs.test:{net.port}/big-to/http://docs.test:{net.port}/end", max_bytes=1000)
    assert page.html == "<p>served /end</p>"
    assert net.sent < 32 << 20  # of 64 MiB; what the system buffers may still leave the server


def test_login_details_of_a_client_stay_with_its_host(net: Net) -> None:
    httpx = pytest.importorskip("httpx")
    net.dns.update({"a.test": [[PUBLIC]], "b.test": [[PUBLIC]]})
    seen: list[tuple[str, bool]] = []

    def answer(request: object) -> object:
        seen.append((str(request.url), "authorization" in request.headers))  # type: ignore[attr-defined]
        target = {"http://a.test/1": "/2", "http://a.test/2": "http://b.test/3"}.get(seen[-1][0])
        if target:
            return httpx.Response(302, headers={"location": target})
        return httpx.Response(200, html="<p>page</p>")

    with httpx.Client(transport=httpx.MockTransport(answer), auth=("user", "secret")) as client:
        assert fetch_html("http://a.test/1", client=client).final_url == "http://b.test/3"
    assert seen == [("http://a.test/1", True), ("http://a.test/2", True), ("http://b.test/3", False)]


def test_too_many_redirects(net: Net, path: str) -> None:
    net.dns["docs.test"] = [[PUBLIC]]
    site = f"http://docs.test:{net.port}"
    assert fetch_html(site + f"/to/{site}" * 5 + "/end").final_url == site + "/end"
    with pytest.raises(FetchError):
        fetch_html(site + f"/to/{site}" * 6 + "/end")


@pytest.mark.parametrize("allow_private", [False, True])
@pytest.mark.parametrize("page", ["/endless-page", "/endless-headers"])
def test_whole_fetch_has_a_time_limit(net: Net, path: str, page: str, allow_private: bool) -> None:
    net.dns["docs.test"] = [[PUBLIC]]
    start = time.monotonic()
    with pytest.raises(FetchError, match="longer than 0.6 seconds"):
        fetch_html(f"http://docs.test:{net.port}{page}", timeout=0.2, allow_private=allow_private)
    assert time.monotonic() - start < 3


def test_slow_page_within_the_limit_is_fetched(net: Net, path: str) -> None:
    net.dns["docs.test"] = [[PUBLIC]]
    page = fetch_html(f"http://docs.test:{net.port}/slow-page", timeout=0.5)  # takes 0.6 s in all
    assert page.html.count("<p>x</p>") > 3


def test_many_silent_addresses_share_the_time_limit(net: Net, path: str) -> None:
    addresses = [f"93.184.215.{i}" for i in range(20, 60)]
    net.dns["docs.test"] = [addresses]
    net.silent = set(addresses)
    start = time.monotonic()
    with pytest.raises(FetchError, match="longer than 0.6 seconds"):
        fetch_html(f"http://docs.test:{net.port}/", timeout=0.2)
    assert time.monotonic() - start < 3  # 40 attempts of 0.2 seconds would take 8
    # The number of attempts depends on the machine: fewer when it is slow, a few more when its clock is coarse.
    assert len(net.dialed) < len(addresses)


def test_international_host_name_and_path(net: Net, path: str) -> None:
    net.dns["xn--bcher-kva.test"] = [[PUBLIC]]
    page = fetch_html(f"http://bücher.test:{net.port}/ä?q=ü&r=%20")
    assert page.status == 200
    assert net.requests == [(f"xn--bcher-kva.test:{net.port}", "/%C3%A4?q=%C3%BC&r=%20")]


def test_unusable_proxy_setting_is_a_fetch_error(net: Net, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("httpx")
    if importlib.util.find_spec("socksio"):
        pytest.skip("socksio is installed, so SOCKS proxies work")
    monkeypatch.setenv("ALL_PROXY", "socks5://proxy.test:1080")
    with pytest.raises(FetchError, match="socksio"):
        fetch_html("http://docs.test/", allow_private=True)


# --------------------------------------------------------------------------- TLS


@pytest.fixture
def tls_port(net: Net, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[int]:
    """A local TLS server whose certificate, made for this test, is valid for secure.test only."""
    openssl = shutil.which("openssl")
    if not openssl:
        pytest.skip("needs the openssl command to make a test certificate")
    config = tmp_path / "cert.cnf"
    config.write_text(
        "[req]\ndistinguished_name=dn\nx509_extensions=ext\nprompt=no\n[dn]\nCN=secure.test\n"
        "[ext]\nsubjectAltName=DNS:secure.test\nbasicConstraints=critical,CA:TRUE\n"
    )
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-config", str(config),
         "-keyout", str(key), "-out", str(cert)],
        check=True, capture_output=True, env={**os.environ, "OPENSSL_CONF": str(config)},
    )  # fmt: skip
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    monkeypatch.setenv("SSL_CERT_FILE", str(cert))
    server = _serve(net, context)
    yield server.server_port
    server.shutdown()
    server.server_close()


def test_tls_uses_the_host_name(net: Net, path: str, tls_port: int) -> None:
    net.dns["secure.test"] = [[PUBLIC]]
    page = fetch_html(f"https://secure.test:{tls_port}/s")
    assert page.html == "<p>served /s</p>" and page.final_url == f"https://secure.test:{tls_port}/s"
    assert net.requests == [(f"secure.test:{tls_port}", "/s")] and net.dialed == [PUBLIC]


def test_tls_connects_only_to_checked_public_addresses(net: Net, path: str, tls_port: int) -> None:
    net.dns["secure.test"] = [["10.0.0.5"]]
    with pytest.raises(FetchError, match="non-public"):
        fetch_html(f"https://secure.test:{tls_port}/")
    assert net.dialed == []
    net.dns["secure.test"] = [[PUBLIC], ["10.0.0.5"]]
    assert fetch_html(f"https://secure.test:{tls_port}/").status == 200
    assert net.dialed == [PUBLIC]


def test_tls_fetch_has_a_time_limit(net: Net, path: str, tls_port: int) -> None:
    net.dns["secure.test"] = [[PUBLIC]]
    start = time.monotonic()
    with pytest.raises(FetchError, match="longer than 0.9 seconds"):
        fetch_html(f"https://secure.test:{tls_port}/endless-page", timeout=0.3)
    assert time.monotonic() - start < 3


def test_certificate_failure_is_not_repeated_on_other_addresses(net: Net, path: str, tls_port: int) -> None:
    net.dns["other.test"] = [[PUBLIC, PUBLIC_V6]]
    with pytest.raises(FetchError, match="(?i)certificate"):
        fetch_html(f"https://other.test:{tls_port}/")
    assert net.dialed == [PUBLIC]


def test_tls_connection_is_not_reused_for_another_host(net: Net, tls_port: int) -> None:
    httpx = pytest.importorskip("httpx")
    net.dns["secure.test"] = net.dns["other.test"] = [[PUBLIC]]
    with fetch._Deadline("", 20) as deadline, fetch._public_client(httpx, deadline) as client:
        assert client.get(f"https://secure.test:{tls_port}/").status_code == 200  # reads the body to its end
        with pytest.raises(httpx.ConnectError, match="(?i)certificate"):
            client.get(f"https://other.test:{tls_port}/")


def test_tls_certificate_must_match_the_host_name(net: Net, path: str, tls_port: int) -> None:
    net.dns["secure.test"] = net.dns["other.test"] = [[PUBLIC]]
    with pytest.raises(FetchError, match="(?i)certificate"):
        fetch_html(f"https://other.test:{tls_port}/")
    # Same address on both hops: the second host needs its own certificate check.
    with pytest.raises(FetchError, match="(?i)certificate"):
        fetch_html(f"https://secure.test:{tls_port}/to/https://other.test:{tls_port}/")
