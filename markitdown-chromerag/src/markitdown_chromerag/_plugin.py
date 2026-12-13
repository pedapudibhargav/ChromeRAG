"""ChromeRAG HTML converter for MarkItDown.

MarkItDown's built-in ``HtmlConverter`` turns the whole ``<body>`` into Markdown, navigation and footer
included. This plugin registers a converter for the same inputs (``.html``/``.htm``, ``text/html``,
``application/xhtml``) that returns only the main content, extracted by ChromeRAG.

It registers at priority 9.0: after MarkItDown's site-specific converters (Wikipedia, Bing results,
RSS and the other format converters at priority 0.0) and before the generic ``HtmlConverter`` and
``PlainTextConverter`` (priority 10.0). If ChromeRAG finds no main content (for example an
unrendered JavaScript shell), the converter raises, and MarkItDown falls back to its own
``HtmlConverter``.

Options, passed to ``MarkItDown(enable_plugins=True, ...)``:

- ``chromerag_priority``: ``"precision"``, ``"balanced"`` (default) or ``"coverage"``.
- ``chromerag_front_matter``: keep ChromeRAG's YAML front matter (url, title, description, type) at the
  top of the Markdown (default ``False``; the title is always in ``result.title``).
"""

from __future__ import annotations

from typing import Any, BinaryIO

from markitdown import DocumentConverter, DocumentConverterResult, MarkItDown, StreamInfo

from chromerag import ChromeRAG, ContentPriority, PipelineConfig
from chromerag.textio import decode_html

__plugin_interface_version__ = 1  # the plugin interface version this plugin targets

PRIORITY = 9.0  # lower runs first: after site-specific converters (0.0), before HtmlConverter (10.0)

ACCEPTED_MIME_TYPE_PREFIXES = ("text/html", "application/xhtml")
ACCEPTED_FILE_EXTENSIONS = (".html", ".htm")


class ChromeRAGNoContent(Exception):
    """ChromeRAG found no main content; MarkItDown then tries its next converter."""


def _strip_front_matter(markdown: str) -> str:
    if markdown.startswith("---\n"):
        end = markdown.find("\n---", 3)
        if end != -1:
            return markdown[end + 4 :].lstrip("\n")
    return markdown


class ChromeRAGHtmlConverter(DocumentConverter):
    """HTML to main-content Markdown with ChromeRAG."""

    def __init__(
        self,
        priority: ContentPriority | str = ContentPriority.BALANCED,
        front_matter: bool = False,
    ) -> None:
        super().__init__()
        self.extractor = ChromeRAG(config=PipelineConfig.from_priority(priority))
        self.front_matter = front_matter

    def accepts(self, file_stream: BinaryIO, stream_info: StreamInfo, **kwargs: Any) -> bool:
        mimetype = (stream_info.mimetype or "").lower()
        extension = (stream_info.extension or "").lower()
        return extension in ACCEPTED_FILE_EXTENSIONS or mimetype.startswith(ACCEPTED_MIME_TYPE_PREFIXES)

    def convert(self, file_stream: BinaryIO, stream_info: StreamInfo, **kwargs: Any) -> DocumentConverterResult:
        data = file_stream.read()
        if stream_info.charset:
            try:
                html = data.decode(stream_info.charset, errors="replace")
            except LookupError:
                html = decode_html(data)
        else:
            html = decode_html(data)
        result = self.extractor.extract(html, url=stream_info.url or kwargs.get("url"))
        body = _strip_front_matter(result.markdown).strip()
        if not body:
            raise ChromeRAGNoContent("ChromeRAG found no main content; " + " | ".join(result.warnings))
        title = result.front_matter.get("title")
        markdown = result.markdown.strip() if self.front_matter else body
        return DocumentConverterResult(markdown=markdown, title=str(title) if title else None)


def register_converters(markitdown: MarkItDown, **kwargs: Any) -> None:
    """Called by MarkItDown when plugins are enabled."""
    markitdown.register_converter(
        ChromeRAGHtmlConverter(
            priority=kwargs.get("chromerag_priority", ContentPriority.BALANCED),
            front_matter=bool(kwargs.get("chromerag_front_matter", False)),
        ),
        priority=PRIORITY,
    )
