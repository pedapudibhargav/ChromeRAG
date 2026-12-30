"""Before/after demo (``space/``): comparison logic, form handling and the files of the static Space. Offline."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

import pytest
import yaml

SPACE = Path(__file__).resolve().parents[1] / "space"


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch):
    spec = importlib.util.spec_from_file_location("chromerag_space_app", SPACE / "app.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


def _example(name: str) -> str:
    return (SPACE / "examples" / name).read_text(encoding="utf-8")


def test_pricing_example(app) -> None:
    result = app.compare(_example("pricing.html"))
    marks = dict(result.before)
    assert "| Team | 20,000 | 49 |" in result.markdown
    assert marks["Team 20,000 49"] is True
    assert marks["We use cookies to improve your experience. Privacy policy Accept all cookies"] is False
    assert 0 < result.words_removed < result.words_before


def test_forum_example_keeps_every_post_and_the_note_is_true(app) -> None:
    result = app.compare(_example("forum.html"))
    assert len(re.findall(r"^by \w+, \d+ February 2026", result.markdown, re.M)) == 5
    marks = dict(result.before)
    assert marks["New posts"] is False and marks["Similar topics"] is False
    assert marks["Dishwashers"] is False  # a breadcrumb; the word also ends a sentence in a post
    # The note under the example names what is left over.
    assert "Sponsored:" in result.markdown
    assert result.markdown.count("- Quote") == 2
    assert [kept for line, kept in result.before if line == "Quote"].count(True) == 2


def test_visible_lines_skip_hidden_parts(app) -> None:
    html = "<!doctype html><title>T</title><style>x{}</style><!-- c --><p>One\n<b>two</b></p><script>s()</script><p>3</p>"
    assert app.visible_lines(html) == ["One two", "3"]


def test_form_escapes_input_and_never_fetches(app, monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("the demo opened a connection")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    attack = "</textarea><script>alert(1)</script><p>Some ordinary words in one paragraph of text.</p>"
    status, page = app.answer_form(urlencode({"html": attack}).encode())
    assert status == 200 and "<script" not in page
    status, page = app.answer_form(urlencode({"html": "http://127.0.0.1:9/"}).encode())
    assert status == 200  # an address is treated as text
    assert app.answer_form(b"")[0] == 400
    assert app.answer_form(b"a&" * 10)[0] == 400
    assert app.answer_form(b"x" * (app.MAX_BODY_BYTES + 1))[0] == 413


def test_static_space_files() -> None:
    readme = (SPACE / "README.md").read_text(encoding="utf-8")
    meta = yaml.safe_load(readme.split("---\n")[1])
    assert meta["sdk"] == "static" and (SPACE / meta["app_file"]).is_file()
    assert len(meta["short_description"]) <= 60
    pins = [p for p in (SPACE / "requirements.txt").read_text(encoding="utf-8").splitlines() if not p.startswith("#")]
    assert pins and all(re.fullmatch(r"[\w-]+==[\w.]+", p) for p in pins)
    version = next(p for p in pins if p.startswith("chromerag==")).split("==")[1]
    page = (SPACE / "index.html").read_text(encoding="utf-8")
    assert f"ChromeRAG {version}:" in page and version in readme
    assert "https://doi.org/10.1016/j.softx.2026.103360" in page
    assert "<script" not in page and "src=" not in page
