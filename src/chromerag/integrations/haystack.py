"""Haystack converter: HTML sources → cleaned ``Document`` objects with heading-path metadata.

    pip install "chromerag[haystack]"

    from haystack import Pipeline
    from chromerag.integrations.haystack import ChromeRAGToDocument

    converter = ChromeRAGToDocument()                       # one Document per heading-aware chunk
    docs = converter.run(sources=["pages/pricing.html"], meta={"url": "https://example.com/pricing"})["documents"]

It is a drop-in alternative to Haystack's ``HTMLToDocument`` (which runs Trafilatura): same
``sources`` (file paths or ``ByteStream``) and ``meta`` inputs, same ``documents`` output.

``mode="chunks"`` (default) returns one ``Document`` per ChromeRAG chunk: up to about 180 words,
never cutting a paragraph, code block or table, with ``meta["heading_path"]`` (list of headings from
the page title down), ``meta["heading_path_text"]`` (``"Title > Section"``), ``meta["chunk_index"]`` and
``meta["chunk_count"]``. With ``embed_heading_path=True`` (default) the heading path is prepended to the
content, which helps retrieval. ``mode="page"`` returns one ``Document`` per source with the whole
main-content Markdown, ready for your own splitter.

Front matter (title, description, type, dates, breadcrumb) goes into ``meta`` as scalar values;
ChromeRAG warnings (for example an unrendered JavaScript shell) are kept in
``meta["chromerag_warnings"]``. The page URL is read from ``meta["url"]`` (or the ``ByteStream``'s
``meta["url"]``) and improves page-type detection.
"""

# No ``from __future__ import annotations``: Haystack reads the real types of ``run()``'s parameters.
import logging
from pathlib import Path
from typing import Any

from chromerag.config import ContentPriority, PipelineConfig
from chromerag.extractor import ChromeRAG
from chromerag.integrations._records import MODES, page_records

try:
    from haystack import Document, component, default_from_dict, default_to_dict
    from haystack.dataclasses import ByteStream
except ImportError as exc:  # pragma: no cover - exercised only without the extra
    raise ImportError('ChromeRAGToDocument needs haystack-ai: pip install "chromerag[haystack]"') from exc

logger = logging.getLogger(__name__)


@component
class ChromeRAGToDocument:
    """Convert HTML files or ``ByteStream`` objects to Haystack ``Document`` objects with ChromeRAG."""

    def __init__(
        self,
        priority: str = ContentPriority.BALANCED.value,
        mode: str = "chunks",
        embed_heading_path: bool = True,
        max_words: int = 180,
        min_words: int = 50,
        skip_thin: bool = False,
        store_full_path: bool = False,
    ) -> None:
        """
        :param priority: ``"precision"`` strips more, ``"coverage"`` keeps more, ``"balanced"`` is the default.
        :param mode: ``"chunks"`` for one Document per heading-aware chunk, ``"page"`` for one per source.
        :param embed_heading_path: in chunk mode, prepend ``"Title > Section"`` to each chunk's content.
        :param max_words: largest chunk size in words (chunk mode).
        :param min_words: short sections are merged with a neighbour up to this size (chunk mode).
        :param skip_thin: drop sources that look like thin pages or unrendered JavaScript shells.
        :param store_full_path: keep the full ``file_path`` in metadata; by default only the file name.
        """
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, not {mode!r}")
        self.priority = ContentPriority(priority).value
        self.mode = mode
        self.embed_heading_path = embed_heading_path
        self.max_words = max_words
        self.min_words = min_words
        self.skip_thin = skip_thin
        self.store_full_path = store_full_path
        self._extractor = ChromeRAG(config=PipelineConfig.from_priority(self.priority))

    def to_dict(self) -> dict[str, Any]:
        return default_to_dict(
            self,
            priority=self.priority,
            mode=self.mode,
            embed_heading_path=self.embed_heading_path,
            max_words=self.max_words,
            min_words=self.min_words,
            skip_thin=self.skip_thin,
            store_full_path=self.store_full_path,
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChromeRAGToDocument":
        return default_from_dict(cls, data)

    @component.output_types(documents=list[Document])
    def run(
        self,
        sources: list[str | Path | ByteStream],
        meta: dict[str, Any] | list[dict[str, Any]] | None = None,
    ) -> dict[str, list[Document]]:
        """
        :param sources: HTML file paths or ``ByteStream`` objects.
        :param meta: metadata for every Document: one dict for all sources, or a list with one dict per source.
            Put the page URL in ``"url"``.
        :returns: ``{"documents": [...]}``. Sources that cannot be read are skipped with a warning.
        """
        metas = _normalize_meta(meta, len(sources))
        documents: list[Document] = []
        for source, extra_meta in zip(sources, metas):
            try:
                html, source_meta = self._read(source)
            except Exception as exc:
                logger.warning("ChromeRAGToDocument: could not read %s, skipping it: %s", source, exc)
                continue
            merged = {**source_meta, **extra_meta}
            url = merged.get("url")
            try:
                result = self._extractor.extract(html, url=url if isinstance(url, str) else None)
            except Exception as exc:
                logger.warning("ChromeRAGToDocument: could not convert %s, skipping it: %s", source, exc)
                continue
            if self.skip_thin and result.input_quality.get("is_thin"):
                continue
            for content, page_meta, record_meta in page_records(
                result,
                mode=self.mode,
                embed_heading_path=self.embed_heading_path,
                max_words=self.max_words,
                min_words=self.min_words,
            ):
                # Extracted front matter < user and source metadata < per-chunk fields.
                documents.append(Document(content=content, meta={**page_meta, **merged, **record_meta}))
        return {"documents": documents}

    def _read(self, source: str | Path | ByteStream) -> tuple[str, dict[str, Any]]:
        if isinstance(source, ByteStream):
            encoding = (source.meta or {}).get("encoding") or "utf-8"
            return source.data.decode(encoding, errors="replace"), dict(source.meta or {})
        path = Path(source)
        html = path.read_bytes().decode("utf-8", errors="replace")
        return html, {"file_path": str(path) if self.store_full_path else path.name}


def _normalize_meta(meta: dict[str, Any] | list[dict[str, Any]] | None, count: int) -> list[dict[str, Any]]:
    if meta is None:
        return [{} for _ in range(count)]
    if isinstance(meta, dict):
        return [dict(meta) for _ in range(count)]
    if len(meta) != count:
        raise ValueError("meta must be one dict, or a list with one dict per source")
    return [dict(m) for m in meta]
