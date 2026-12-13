"""Hugging Face Space demo (``space/app.py``): the comparison logic, offline, without Gradio."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.baselines  # needs trafilatura and markitdown

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch):
    # tiktoken would download its vocabulary on first use; force the offline estimate in tests.
    monkeypatch.setitem(sys.modules, "tiktoken", None)
    spec = importlib.util.spec_from_file_location("chromerag_space_app", ROOT / "space" / "app.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


def test_compare_pasted_html(app) -> None:
    outputs, status = app.compare(html=app.EXAMPLE_HTML)
    assert [o.tool for o in outputs] == ["ChromeRAG", "Trafilatura", "MarkItDown"]
    assert all(o.error is None for o in outputs), [o.error for o in outputs]
    by_tool = {o.tool: o for o in outputs}
    assert "| Team | 20,000 | 49 |" in by_tool["ChromeRAG"].markdown
    assert "Accept all cookies" not in by_tool["ChromeRAG"].markdown
    assert "Accept all cookies" in by_tool["MarkItDown"].markdown
    assert by_tool["ChromeRAG"].tokens < by_tool["MarkItDown"].tokens
    assert "characters / 4" in status and "ChromeRAG:" in status


def test_compare_inputs_and_failures(app, monkeypatch: pytest.MonkeyPatch) -> None:
    assert app.compare() == ([], "Paste HTML or enter a URL.")
    outputs, status = app.compare(url="http://127.0.0.1:9/")  # refused before any connection
    assert outputs == [] and "non-public" in status

    def broken(html: str, url: str | None) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(app, "run_trafilatura", broken)
    outputs, status = app.compare(html=app.EXAMPLE_HTML)
    failed = {o.tool: o.error for o in outputs if o.error}
    assert failed == {"Trafilatura": "RuntimeError: boom"}
    assert "Trafilatura: failed" in status
    ui = app._ui_compare("", app.EXAMPLE_HTML, "balanced")
    assert len(ui) == 4 and ui[2] == "[RuntimeError: boom]"


def test_space_files_are_consistent() -> None:
    readme = (ROOT / "space" / "README.md").read_text(encoding="utf-8")
    assert readme.startswith("---\n") and "sdk: gradio" in readme and "app_file: app.py" in readme
    reqs = (ROOT / "space" / "requirements.txt").read_text(encoding="utf-8")
    assert "chromerag" in reqs and "trafilatura" in reqs and "markitdown" in reqs
