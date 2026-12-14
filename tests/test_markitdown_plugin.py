"""MarkItDown plugin (``markitdown-chromerag/``): HTML conversion goes through ChromeRAG."""

from __future__ import annotations

import io
import sys
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.baselines  # needs markitdown (baselines extra)

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "markitdown-chromerag"
PRICING = ROOT / "examples" / "site" / "pricing.html"


@pytest.fixture
def plugin(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(PLUGIN_DIR / "src"))
    for name in [m for m in sys.modules if m.startswith("markitdown_chromerag")]:
        monkeypatch.delitem(sys.modules, name)
    import markitdown_chromerag

    return markitdown_chromerag


def _converter(plugin, **kwargs):
    from markitdown import MarkItDown

    md = MarkItDown(enable_plugins=False)
    plugin.register_converters(md, **kwargs)
    return md


def test_plugin_interface_and_entry_point(plugin) -> None:
    assert plugin.__plugin_interface_version__ == 1
    meta = tomllib.loads((PLUGIN_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    assert meta["project"]["entry-points"]["markitdown.plugin"] == {"chromerag": "markitdown_chromerag"}
    assert 0.0 < plugin.PRIORITY < 10.0


def test_html_file_gives_main_content_only(plugin) -> None:
    from markitdown import MarkItDown

    builtin = MarkItDown().convert(str(PRICING)).markdown
    result = _converter(plugin).convert(str(PRICING))
    assert result.title == "Plans and pricing"
    assert result.markdown.startswith("# Plans and pricing")
    assert "| Team | 20,000 | 49 |" in result.markdown
    for chrome in ("Accept all cookies", "Talk to sales"):
        assert chrome in builtin  # the built-in converter keeps the page chrome ...
        assert chrome not in result.markdown  # ... the plugin removes it


def test_options_and_stream_input(plugin) -> None:
    from markitdown import StreamInfo

    md = _converter(plugin, chromerag_front_matter=True, chromerag_priority="precision")
    result = md.convert_stream(
        io.BytesIO(PRICING.read_bytes()),
        stream_info=StreamInfo(mimetype="text/html", url="https://docs.example.com/docs/pricing"),
    )
    assert result.markdown.startswith("---\n")
    assert "url: https://docs.example.com/docs/pricing" in result.markdown


def test_empty_page_falls_back_to_builtin_converter(plugin, monkeypatch: pytest.MonkeyPatch) -> None:
    from markitdown import MarkItDown

    from chromerag.models import ExtractResult

    md = _converter(plugin)
    chromerag_converter = next(
        r.converter for r in md._converters if isinstance(r.converter, plugin.ChromeRAGHtmlConverter)
    )
    monkeypatch.setattr(
        chromerag_converter.extractor, "extract", lambda html, url=None: ExtractResult(url=url, markdown="---\n---\n")
    )
    result = md.convert(str(PRICING))
    assert result.markdown == MarkItDown().convert(str(PRICING)).markdown  # MarkItDown's own HtmlConverter answered
