"""MCP server (stdio) with one tool, ``fetch_clean``: URL in, main-content Markdown out.

    uvx chromerag mcp               # or, after pip install chromerag: chromerag-mcp

Client configuration (Claude Desktop, Cursor, VS Code and other MCP clients)::

    {"mcpServers": {"chromerag": {"command": "uvx", "args": ["chromerag", "mcp"]}}}

The server speaks the Model Context Protocol over stdio (newline-delimited JSON-RPC 2.0) using
only the standard library, so it needs no extra package; it uses httpx for fetching when the
``fetch`` extra is installed and urllib otherwise. Logs go to stderr; stdout carries protocol
messages only. Hosts that resolve to private, loopback or link-local addresses are refused unless
``--allow-private-hosts`` (or ``CHROMERAG_ALLOW_PRIVATE_HOSTS=1``) is given.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from typing import IO, Any

from chromerag import __version__
from chromerag.config import ContentPriority, PipelineConfig
from chromerag.extractor import ChromeRAG
from chromerag.fetch import FetchedPage, FetchError, fetch_html
from chromerag.integrations._metadata import body_markdown

# Newest first. The server answers with the client's version when it supports it, else the newest.
SUPPORTED_PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_MAX_CHARS = 40_000

FETCH_CLEAN_TOOL: dict[str, Any] = {
    "name": "fetch_clean",
    "title": "Fetch a web page as clean Markdown",
    "description": (
        "Fetch a web page and return only its main content as Markdown: navigation, footers, cookie "
        "banners, share strips, related links and comment sections of articles are removed; headings, "
        "lists, tables and code blocks are kept. Starts with YAML front matter (url, title, description, "
        "type) when available. Does not run JavaScript: single-page-application shells return a warning."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "http or https URL of the page"},
            "priority": {
                "type": "string",
                "enum": [p.value for p in ContentPriority],
                "default": ContentPriority.BALANCED.value,
                "description": "precision strips more, coverage keeps more",
            },
            "max_chars": {
                "type": "integer",
                "minimum": 0,
                "default": DEFAULT_MAX_CHARS,
                "description": "Cut the Markdown to this many characters (0 = no limit)",
            },
        },
        "required": ["url"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True, "openWorldHint": True},
}

Fetcher = Callable[[str], FetchedPage]


class _InvalidParams(Exception):
    pass


class McpServer:
    """Minimal MCP server: initialize, ping, tools/list and tools/call for ``fetch_clean``."""

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher
        self._extractors: dict[str, ChromeRAG] = {}

    def _extractor(self, priority: str) -> ChromeRAG:
        if priority not in self._extractors:
            self._extractors[priority] = ChromeRAG(config=PipelineConfig.from_priority(priority))
        return self._extractors[priority]

    def fetch_clean(self, arguments: dict[str, Any]) -> dict[str, Any]:
        url = arguments.get("url")
        priority = arguments.get("priority", ContentPriority.BALANCED.value)
        max_chars = arguments.get("max_chars", DEFAULT_MAX_CHARS)
        if not isinstance(url, str) or not url.strip():
            raise _InvalidParams("'url' must be a non-empty string")
        if priority not in {p.value for p in ContentPriority}:
            raise _InvalidParams(f"'priority' must be one of {[p.value for p in ContentPriority]}")
        if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars < 0:
            raise _InvalidParams("'max_chars' must be a non-negative integer")
        try:
            page = self.fetcher(url.strip())
        except FetchError as exc:
            return _tool_error(f"Could not fetch {url}: {exc}")
        result = self._extractor(priority).extract(page.html, url=page.final_url)
        text = result.markdown.strip()
        if not body_markdown(result.markdown).strip():
            return _tool_error(f"No main content found at {url}.")
        if max_chars and len(text) > max_chars:
            text = text[:max_chars].rstrip() + f"\n\n[truncated at {max_chars} of {len(result.markdown)} characters]"
        if result.warnings:
            text += "\n\n<!-- chromerag warnings: " + " | ".join(result.warnings) + " -->"
        return {"content": [{"type": "text", "text": text}], "isError": False}

    def handle(self, message: Any) -> dict[str, Any] | None:
        """Answer one JSON-RPC message; ``None`` for notifications and responses."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return _error(None, -32600, "Invalid Request")
        method = message.get("method")
        msg_id = message.get("id")
        if not isinstance(method, str):
            if "result" in message or "error" in message:
                return None  # a response to a server request; this server sends none
            return _error(msg_id, -32600, "Invalid Request")
        is_notification = "id" not in message
        params = message.get("params") or {}
        try:
            if method == "initialize":
                requested = params.get("protocolVersion")
                version = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else SUPPORTED_PROTOCOL_VERSIONS[0]
                result: dict[str, Any] = {
                    "protocolVersion": version,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "chromerag", "title": "ChromeRAG clean fetch", "version": __version__},
                    "instructions": "Use fetch_clean to read a web page as main-content Markdown without site chrome.",
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": [FETCH_CLEAN_TOOL]}
            elif method == "tools/call":
                if params.get("name") != "fetch_clean":
                    raise _InvalidParams(f"unknown tool: {params.get('name')!r}")
                arguments = params.get("arguments") or {}
                if not isinstance(arguments, dict):
                    raise _InvalidParams("'arguments' must be an object")
                result = self.fetch_clean(arguments)
            elif method.startswith("notifications/"):
                return None
            else:
                return None if is_notification else _error(msg_id, -32601, f"Method not found: {method}")
        except _InvalidParams as exc:
            return None if is_notification else _error(msg_id, -32602, str(exc))
        except Exception as exc:  # keep the server alive on unexpected extraction errors
            print(f"chromerag-mcp: {method} failed: {exc!r}", file=sys.stderr)
            return None if is_notification else _error(msg_id, -32603, f"Internal error: {exc}")
        return None if is_notification else {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def serve(self, stdin: IO[str], stdout: IO[str]) -> None:
        for line in stdin:
            if not line.strip():
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                replies: list[dict[str, Any]] = [_error(None, -32700, "Parse error")]
            else:
                batch = message if isinstance(message, list) else [message]
                replies = [r for r in (self.handle(m) for m in batch) if r is not None]
            for reply in replies:
                stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            stdout.flush()


def _error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _tool_error(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="chromerag-mcp", description="ChromeRAG MCP server (stdio): fetch_clean tool, URL in, Markdown out."
    )
    parser.add_argument("--version", action="version", version=f"chromerag-mcp {__version__}")
    parser.add_argument(
        "--allow-private-hosts",
        action="store_true",
        default=os.environ.get("CHROMERAG_ALLOW_PRIVATE_HOSTS", "") in ("1", "true", "yes"),
        help="Also fetch hosts on private, loopback or link-local addresses, and use proxy settings",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="Seconds to wait for each connection attempt and each read; a whole page may take about three times as long",
    )
    args = parser.parse_args(argv)

    def fetcher(url: str) -> FetchedPage:
        return fetch_html(url, timeout=args.timeout, allow_private=args.allow_private_hosts)

    # MCP stdio messages are UTF-8 JSON lines.
    stdin = open(sys.stdin.fileno(), encoding="utf-8", closefd=False)  # noqa: SIM115
    stdout = open(sys.stdout.fileno(), "w", encoding="utf-8", closefd=False)  # noqa: SIM115
    try:
        McpServer(fetcher).serve(stdin, stdout)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
