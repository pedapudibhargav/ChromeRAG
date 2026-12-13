"""MCP server (``chromerag-mcp`` / ``chromerag mcp``): protocol handling and the fetch_clean tool, offline."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from chromerag import __version__
from chromerag import fetch as fetch_module
from chromerag.fetch import FetchedPage, FetchError, fetch_html
from chromerag.mcp_server import SUPPORTED_PROTOCOL_VERSIONS, McpServer

ROOT = Path(__file__).resolve().parents[1]
PRICING = (ROOT / "examples" / "site" / "pricing.html").read_text(encoding="utf-8")


def fake_fetcher(url: str) -> FetchedPage:
    if "broken" in url:
        raise FetchError("HTTP 503")
    if "empty" in url:
        return FetchedPage(url=url, final_url=url, status=200, html="<html><body></body></html>")
    return FetchedPage(url=url, final_url=url, status=200, html=PRICING)


def call(server: McpServer, method: str, params: dict | None = None, msg_id: int = 1) -> dict:
    reply = server.handle({"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params or {}})
    assert reply is not None and reply["id"] == msg_id
    return reply


def test_initialize_negotiates_version() -> None:
    server = McpServer(fake_fetcher)
    reply = call(server, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "t", "version": "0"}})
    result = reply["result"]
    assert result["protocolVersion"] == "2025-06-18"
    assert result["capabilities"]["tools"] == {"listChanged": False}
    assert result["serverInfo"]["version"] == __version__
    unknown = call(server, "initialize", {"protocolVersion": "1999-01-01"})["result"]
    assert unknown["protocolVersion"] == SUPPORTED_PROTOCOL_VERSIONS[0]


def test_tools_list_and_notifications() -> None:
    server = McpServer(fake_fetcher)
    tools = call(server, "tools/list")["result"]["tools"]
    assert [t["name"] for t in tools] == ["fetch_clean"]
    assert tools[0]["inputSchema"]["required"] == ["url"]
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert call(server, "ping")["result"] == {}
    assert call(server, "resources/list")["error"]["code"] == -32601


def test_fetch_clean_returns_main_content() -> None:
    server = McpServer(fake_fetcher)
    result = call(server, "tools/call", {"name": "fetch_clean",
                                         "arguments": {"url": "https://docs.example.com/docs/pricing"}})["result"]
    assert result["isError"] is False
    text = result["content"][0]["text"]
    assert "# Plans and pricing" in text and "| Team | 20,000 | 49 |" in text
    for chrome in ("Accept all cookies", "Talk to sales", "Widget Summit"):
        assert chrome not in text
    short = call(server, "tools/call", {"name": "fetch_clean",
                                        "arguments": {"url": "https://docs.example.com/docs/pricing",
                                                      "max_chars": 50}})["result"]["content"][0]["text"]
    assert "[truncated at 50 of" in short


def test_fetch_clean_errors() -> None:
    server = McpServer(fake_fetcher)
    broken = call(server, "tools/call", {"name": "fetch_clean", "arguments": {"url": "https://broken.example/"}})
    assert broken["result"]["isError"] is True and "HTTP 503" in broken["result"]["content"][0]["text"]
    empty = call(server, "tools/call", {"name": "fetch_clean", "arguments": {"url": "https://empty.example/"}})
    assert empty["result"]["isError"] is True
    for bad in ({"url": ""}, {"url": "https://a.example/", "priority": "max"}, {"url": "https://a.example/",
                                                                                   "max_chars": -1}):
        assert call(server, "tools/call", {"name": "fetch_clean", "arguments": bad})["error"]["code"] == -32602
    assert call(server, "tools/call", {"name": "nope", "arguments": {}})["error"]["code"] == -32602


def test_serve_loop_handles_parse_errors_and_batches() -> None:
    server = McpServer(fake_fetcher)
    stdin = io.StringIO(
        "not json\n\n"
        + json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        + json.dumps([{"jsonrpc": "2.0", "id": 7, "method": "ping"}, {"jsonrpc": "2.0", "id": 8, "method": "x"}])
        + "\n"
    )
    stdout = io.StringIO()
    server.serve(stdin, stdout)
    replies = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert replies[0]["error"]["code"] == -32700
    assert replies[1] == {"jsonrpc": "2.0", "id": 7, "result": {}}
    assert replies[2]["error"]["code"] == -32601


def test_stdio_subprocess_end_to_end() -> None:
    """Real stdio round trip; the tool call targets a loopback address, which is refused without any network use."""
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "fetch_clean", "arguments": {"url": "http://127.0.0.1:9/"}}},
    ]
    proc = subprocess.run(
        [sys.executable, "-c", "import sys; from chromerag.cli import main; sys.exit(main(['mcp']))"],
        input="".join(json.dumps(m) + "\n" for m in messages),
        capture_output=True, text=True, encoding="utf-8", timeout=60,
        env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src"), "CHROMERAG_ALLOW_PRIVATE_HOSTS": ""},
    )
    assert proc.returncode == 0, proc.stderr
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, 2, 3]
    assert replies[1]["result"]["tools"][0]["name"] == "fetch_clean"
    assert replies[2]["result"]["isError"] is True
    assert "non-public" in replies[2]["result"]["content"][0]["text"]


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/page")
            self.end_headers()
            return
        if self.path == "/pdf":
            body, ctype = b"%PDF", "application/pdf"
        else:
            body, ctype = PRICING.encode("utf-8"), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def local_site():
    httpd = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_urllib_fallback_without_httpx(local_site: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fetch_module, "_httpx", lambda: None)
    page = fetch_html(local_site + "/redirect", allow_private=True)
    assert page.final_url.endswith("/page") and "Plans and pricing" in page.html
    with pytest.raises(FetchError, match="not an HTML"):
        fetch_html(local_site + "/pdf", allow_private=True)
    with pytest.raises(FetchError, match="non-public"):
        fetch_html(local_site + "/page")
