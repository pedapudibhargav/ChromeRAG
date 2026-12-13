"""Framework-free conversion of one ``ExtractResult`` into (content, metadata) records.

Used by the Haystack converter; kept separate so it can be tested without any framework installed.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from chromerag.integrations._metadata import body_markdown, flat

MODES = ("chunks", "page")


def page_metadata(result: Any) -> dict[str, Any]:
    """Front matter as scalar metadata, plus ChromeRAG warnings."""
    meta = {k: flat(v) for k, v in result.front_matter.items() if flat(v) is not None}
    if result.warnings:
        meta["chromerag_warnings"] = " | ".join(result.warnings)
    return meta


def page_records(
    result: Any,
    *,
    mode: str = "chunks",
    embed_heading_path: bool = True,
    max_words: int = 180,
    min_words: int = 50,
) -> Iterator[tuple[str, dict[str, Any], dict[str, Any]]]:
    """Yield ``(content, page_meta, record_meta)`` for one page.

    ``page_meta`` is the page's front matter (callers let user metadata override it); ``record_meta`` holds
    the per-record fields (heading path, chunk index) that must not be overridden.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, not {mode!r}")
    page_meta = page_metadata(result)
    if mode == "page":
        body = body_markdown(result.markdown).strip()
        if body:
            yield body, page_meta, {}
        return
    chunks = result.chunks(max_words=max_words, min_words=min_words)
    for chunk in chunks:
        content = chunk.embed_text if embed_heading_path else chunk.text
        if not content.strip():
            continue
        yield content, page_meta, {
            "heading_path": list(chunk.heading_path),
            "heading_path_text": " > ".join(chunk.heading_path),
            "heading_depth": chunk.depth,
            "chunk_index": chunk.index,
            "chunk_count": len(chunks),
            "words": chunk.words,
        }
