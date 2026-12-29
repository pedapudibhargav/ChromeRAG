"""Haystack converter (``ChromeRAGToDocument``).

The record logic is tested without any framework. The component itself is tested against
haystack-ai when it is installed; otherwise against a minimal stand-in for the four Haystack names it
imports, so the component logic is still exercised offline (the real-framework run is the authority).
"""

from __future__ import annotations

import dataclasses
import importlib
import importlib.util
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from chromerag import ChromeRAG
from chromerag.integrations._records import page_records

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "site"
PRICING = EXAMPLES / "pricing.html"
REAL_HAYSTACK = importlib.util.find_spec("haystack") is not None


def test_page_records_chunks_carry_heading_paths() -> None:
    result = ChromeRAG().extract(PRICING.read_text(encoding="utf-8"), url="https://docs.example.com/docs/pricing")
    records = list(page_records(result))
    assert records
    content, page_meta, record_meta = records[0]
    assert page_meta["title"] == "Plans and pricing"
    assert record_meta["heading_path"][0] == "Plans and pricing"
    assert record_meta["heading_path_text"] == " > ".join(record_meta["heading_path"])
    assert content.startswith(record_meta["heading_path_text"] + "\n")
    assert record_meta["chunk_count"] == len(records)
    plain = list(page_records(result, embed_heading_path=False))
    assert not plain[0][0].startswith(record_meta["heading_path_text"] + "\n")
    whole = list(page_records(result, mode="page"))
    assert len(whole) == 1 and whole[0][0].startswith("# Plans and pricing") and whole[0][2] == {}
    with pytest.raises(ValueError):
        list(page_records(result, mode="sentences"))


def _stub_haystack() -> types.ModuleType:
    """The four names the converter imports, with the behaviour it relies on."""
    hs = types.ModuleType("haystack")
    dc = types.ModuleType("haystack.dataclasses")

    @dataclasses.dataclass
    class Document:
        content: str | None = None
        meta: dict[str, Any] = dataclasses.field(default_factory=dict)

    @dataclasses.dataclass
    class ByteStream:
        data: bytes
        meta: dict[str, Any] = dataclasses.field(default_factory=dict)
        mime_type: str | None = None

    class _Component:
        def __call__(self, cls):
            return cls

        @staticmethod
        def output_types(**_: Any):
            return lambda fn: fn

    def default_to_dict(obj: Any, **init_parameters: Any) -> dict[str, Any]:
        return {"type": f"{obj.__class__.__module__}.{obj.__class__.__name__}", "init_parameters": init_parameters}

    def default_from_dict(cls: Any, data: dict[str, Any]) -> Any:
        return cls(**data.get("init_parameters", {}))

    hs.Document, hs.component, hs.default_to_dict, hs.default_from_dict = Document, _Component(), default_to_dict, \
        default_from_dict
    dc.ByteStream = ByteStream
    hs.dataclasses = dc
    return hs


@pytest.fixture
def hs(monkeypatch: pytest.MonkeyPatch):
    """Yield (converter module, ByteStream class), importing the module fresh."""
    if not REAL_HAYSTACK:
        stub = _stub_haystack()
        monkeypatch.setitem(sys.modules, "haystack", stub)
        monkeypatch.setitem(sys.modules, "haystack.dataclasses", stub.dataclasses)
    monkeypatch.delitem(sys.modules, "chromerag.integrations.haystack", raising=False)
    module = importlib.import_module("chromerag.integrations.haystack")
    from haystack.dataclasses import ByteStream

    yield module, ByteStream
    sys.modules.pop("chromerag.integrations.haystack", None)


def test_converter_paths_and_bytestreams(hs, tmp_path: Path) -> None:
    module, ByteStream = hs
    converter = module.ChromeRAGToDocument()
    stream = ByteStream(data=PRICING.read_bytes(), meta={"url": "https://docs.example.com/docs/pricing"})
    missing = tmp_path / "missing.html"
    out = converter.run(sources=[PRICING, stream, missing], meta=[{"lang": "en"}, {"lang": "de"}, {}])
    docs = out["documents"]
    assert docs, "expected chunk documents"
    by_source: dict[str, list] = {}
    for doc in docs:
        by_source.setdefault(doc.meta.get("file_path") or doc.meta.get("url"), []).append(doc)
    assert set(by_source) == {"pricing.html", "https://docs.example.com/docs/pricing"}
    file_docs = by_source["pricing.html"]
    assert all(d.meta["lang"] == "en" for d in file_docs)
    assert all(d.meta["lang"] == "de" for d in by_source["https://docs.example.com/docs/pricing"])
    first = file_docs[0]
    assert first.meta["heading_path"][0] == "Plans and pricing"
    assert first.meta["chunk_index"] == 0 and first.meta["chunk_count"] == len(file_docs)
    assert first.meta["title"] == "Plans and pricing"
    text = "\n".join(d.content for d in docs)
    assert "| Team | 20,000 | 49 |" in text
    for chrome in ("Accept all cookies", "Talk to sales", "Widget Summit"):
        assert chrome not in text


def test_converter_page_mode_meta_and_serialization(hs) -> None:
    module, _ = hs
    converter = module.ChromeRAGToDocument(priority="precision", mode="page", store_full_path=True)
    docs = converter.run(sources=[str(PRICING)], meta={"title": "User title"})["documents"]
    assert len(docs) == 1
    assert docs[0].content.startswith("# Plans and pricing")
    assert docs[0].meta["title"] == "User title"  # user metadata wins over extracted front matter
    assert docs[0].meta["file_path"] == str(PRICING)
    data = converter.to_dict()
    assert data["init_parameters"]["priority"] == "precision" and data["init_parameters"]["mode"] == "page"
    again = module.ChromeRAGToDocument.from_dict(data)
    assert again.to_dict() == data
    with pytest.raises(ValueError):
        module.ChromeRAGToDocument(mode="sentences")
    with pytest.raises(ValueError):
        converter.run(sources=[PRICING], meta=[{}, {}])


def test_converter_bytestream_file_path_and_empty_sources(hs, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    module, ByteStream = hs
    full = str(tmp_path / "site" / "pricing.html")
    stream = ByteStream(data=PRICING.read_bytes(), meta={"file_path": full})
    empty_stream = ByteStream(data=b"", meta={"file_path": "empty.html"})
    empty_file = tmp_path / "empty.html"
    empty_file.write_bytes(b"")
    converter = module.ChromeRAGToDocument(mode="page")
    with caplog.at_level("WARNING"):
        docs = converter.run(sources=[stream, empty_stream, empty_file])["documents"]
    # As in HTMLToDocument: a ByteStream's file_path is reduced to the file name, empty sources are skipped.
    assert len(docs) == 1 and docs[0].meta["file_path"] == "pricing.html"
    empty_warnings = [r.getMessage() for r in caplog.records if "because it is empty" in r.getMessage()]
    assert len(empty_warnings) == 2
    kept = module.ChromeRAGToDocument(mode="page", store_full_path=True).run(sources=[stream])["documents"]
    assert kept[0].meta["file_path"] == full


def test_converter_meta_is_copied_per_source(hs) -> None:
    module, _ = hs
    shared = {"tags": ["docs"]}
    docs = module.ChromeRAGToDocument(mode="page").run(sources=[PRICING, PRICING], meta=shared)["documents"]
    docs[0].meta["tags"].append("changed")
    assert docs[1].meta["tags"] == ["docs"] and shared["tags"] == ["docs"]


def test_skip_thin_keeps_a_russian_page_and_drops_an_empty_shell(hs) -> None:
    module, ByteStream = hs
    text = (
        "Новое здание городской библиотеки открылось прошлой весной. На трёх этажах есть читальные залы и небольшой сад. "
        "Для жителей города запись бесплатная. Принесите удостоверение личности и подтверждение адреса на стойку первого "
        "этажа. Билет готов через несколько минут и действует во всех филиалах."
    )
    page = f"<html><body><main><h1>Библиотека</h1><p>{text}</p></main></body></html>"
    shell = f'<html><body><nav>Главная Новости</nav><div id="root"></div><script>{"x" * 2000}</script></body></html>'
    converter = module.ChromeRAGToDocument(skip_thin=True)
    docs = converter.run(sources=[ByteStream(data=page.encode("utf-8")), ByteStream(data=shell.encode("utf-8"))])["documents"]
    assert len(docs) == 1 and text in docs[0].content
