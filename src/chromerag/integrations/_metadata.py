"""Shared metadata helper for the framework integrations."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


def path_key(path: str | Path) -> str:
    """Normalize path strings for URL lookup (forward slashes on all platforms)."""
    return Path(path).as_posix()


def flat(value: Any) -> str | int | float | bool | None:
    """Vector stores accept scalar metadata only; lists (e.g. breadcrumbs) become 'a > b'."""
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple)) and all(isinstance(v, (str, int, float)) for v in value):
        return " > ".join(str(v) for v in value)
    return None


_FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n+", re.S)


def body_markdown(markdown: str) -> str:
    """Markdown without ChromeRAG's leading YAML front matter (that goes into metadata instead)."""
    return _FRONT_MATTER.sub("", markdown)


def result_metadata(result: Any, source: str) -> dict[str, Any]:
    """Scalar metadata for one ``ExtractResult``: ``source``, flattened front matter and warnings."""
    metadata: dict[str, Any] = {
        "source": source,
        **{k: flat(v) for k, v in result.front_matter.items() if flat(v) is not None},
    }
    if result.warnings:
        metadata["chromerag_warnings"] = " | ".join(result.warnings)
    return metadata
