"""`chromerag baseline`: benchmark-format predictions on tiny synthetic pages (no benchmark data)."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

from chromerag import ChromeRAG
from chromerag.baseline import markdown_to_text
from chromerag.cli import main

PROSE = "Database migrations keep the schema versioned and repeatable across every environment. " * 12

PAGES = {
    "0001": (
        "<html><head><title>Migrations guide</title>"
        '<script type="application/ld+json">{"@context": "https://schema.org", "@type": "Article", '
        '"headline": "Migrations guide", "author": {"@type": "Person", "name": "Ada Example"}}</script>'
        "</head><body><nav><a href='/'>Home</a> <a href='/docs'>Docs</a></nav>"
        f"<main><h1>Migrations guide</h1><p>{PROSE}</p>"
        "<ul><li>Write the <strong>up</strong> step first</li><li>Then the <em>down</em> step</li></ul>"
        "</main><footer>Copyright Example Corp</footer></body></html>"
    ),
    "0002": (
        "<html><body><header>Site header</header><article><h2>Release notes</h2>"
        f"<p>{PROSE}</p><table><tr><th>Version</th><th>Date</th></tr>"
        "<tr><td>1.2</td><td>2026-01-05</td></tr><tr><td>1.3</td><td>2026-02-09</td></tr></table>"
        "</article></body></html>"
    ),
    "0003": f"<html><body><div><p>Plain page with snake_case_names. {PROSE}</p></div></body></html>",
}


def _wcxb_split(root: Path) -> Path:
    (root / "html").mkdir(parents=True)
    (root / "ground-truth").mkdir()
    for pid, html in PAGES.items():
        (root / "html" / f"{pid}.html.gz").write_bytes(gzip.compress(html.encode("utf-8")))
        gt = {"url": f"https://example.com/docs/{pid}", "file_id": pid, "ground_truth": {"main_content": "x"}}
        (root / "ground-truth" / f"{pid}.json").write_text(json.dumps(gt), encoding="utf-8")
    return root


def _expected_md(pid: str, *, strip: bool = True) -> str:
    md = ChromeRAG().extract(PAGES[pid], url=f"https://example.com/docs/{pid}").markdown
    if strip and md.startswith("---\n"):
        md = md.split("\n---\n", 1)[1].lstrip("\n")
    return md


def test_wcxb_format_matches_library_and_strips_front_matter(tmp_path: Path) -> None:
    split = _wcxb_split(tmp_path / "test")
    out = tmp_path / "out" / "preds.json"
    assert main(["baseline", str(split), "--format", "wcxb", "-o", str(out)]) == 0

    preds = json.loads(out.read_text(encoding="utf-8"))
    assert list(preds) == ["0001", "0002", "0003"]
    assert all(isinstance(v, str) for v in preds.values())
    # Raw output of page 0001 carries JSON-LD front matter; the benchmark output must not.
    assert ChromeRAG().extract(PAGES["0001"]).markdown.startswith("---\n")
    assert not preds["0001"].startswith("---")
    for pid in PAGES:
        assert preds[pid] == _expected_md(pid)
    assert "Copyright Example Corp" not in preds["0001"]

    manifest = json.loads((out.parent / "preds.manifest.json").read_text(encoding="utf-8"))
    assert manifest["format"] == "wcxb"
    assert manifest["pages"] == 3 and manifest["pages_with_url"] == 3
    assert manifest["errors"] == []
    assert manifest["options"]["mode"] == "balanced"
    assert manifest["options"]["strip_front_matter"] is True
    assert manifest["chromerag_version"]
    assert manifest["timestamp_utc"]


def test_wcxb_keep_front_matter_and_workers_give_same_order(tmp_path: Path) -> None:
    split = _wcxb_split(tmp_path / "test")
    one = tmp_path / "one.json"
    two = tmp_path / "two.json"
    assert main(["baseline", str(split), "--format", "wcxb", "-o", str(one), "--no-strip-front-matter"]) == 0
    assert main(["baseline", str(split), "--format", "wcxb", "-o", str(two), "--no-strip-front-matter", "--workers", "2"]) == 0
    assert one.read_bytes() == two.read_bytes()
    assert json.loads(one.read_text(encoding="utf-8"))["0001"].startswith("---\n")


def test_article_extraction_benchmark_format_is_plain_text(tmp_path: Path) -> None:
    root = tmp_path / "aeb"
    (root / "html").mkdir(parents=True)
    for pid, html in PAGES.items():
        name = f"{pid}.html.gz" if pid != "0003" else f"{pid}.html"
        data = html.encode("utf-8")
        (root / "html" / name).write_bytes(gzip.compress(data) if name.endswith(".gz") else data)
    gt = {pid: {"url": f"https://example.com/docs/{pid}", "articleBody": "reference"} for pid in PAGES}
    (root / "ground-truth.json").write_text(json.dumps(gt), encoding="utf-8")
    out = tmp_path / "chromerag.json"
    assert main(["baseline", str(root), "--format", "article-extraction-benchmark", "-o", str(out), "--mode", "coverage"]) == 0

    preds = json.loads(out.read_text(encoding="utf-8"))
    assert sorted(preds) == ["0001", "0002", "0003"]
    body1 = preds["0001"]["articleBody"]
    assert set(preds["0001"]) == {"articleBody"}
    assert "Migrations guide" in body1 and "Write the up step first" in body1
    for marker in ("---", "# ", "**", "- "):
        assert marker not in body1
    body2 = preds["0002"]["articleBody"]
    assert "1.2\t2026-01-05" in body2 and "|" not in body2
    assert "snake_case_names" in preds["0003"]["articleBody"]
    manifest = json.loads((tmp_path / "chromerag.manifest.json").read_text(encoding="utf-8"))
    assert manifest["options"]["plain_text"] is True and manifest["options"]["mode"] == "coverage"
    assert manifest["pages_with_url"] == 3


def test_files_format_md_and_plain(tmp_path: Path) -> None:
    src = tmp_path / "pages"
    src.mkdir()
    for pid, html in PAGES.items():
        (src / f"page-{pid}.html").write_text(html, encoding="utf-8")
    out_md = tmp_path / "out_md"
    assert main(["baseline", str(src), "--format", "files", "-o", str(out_md)]) == 0
    assert sorted(p.name for p in out_md.iterdir()) == ["page-0001.md", "page-0002.md", "page-0003.md"]
    # files keeps front matter by default; benchmark formats strip it.
    assert (out_md / "page-0001.md").read_text(encoding="utf-8") == ChromeRAG().extract(PAGES["0001"]).markdown
    assert (tmp_path / "out_md.manifest.json").is_file()

    out_txt = tmp_path / "out_txt"
    assert main(["baseline", str(src), "--format", "files", "-o", str(out_txt), "--plain", "--strip-front-matter"]) == 0
    txt = (out_txt / "page-0001.txt").read_text(encoding="utf-8")
    assert "Migrations guide" in txt and not txt.startswith("---") and "**" not in txt


def test_baseline_errors_are_clean(tmp_path: Path) -> None:
    assert main(["baseline", str(tmp_path / "missing"), "--format", "wcxb", "-o", str(tmp_path / "p.json")]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["baseline", str(empty), "--format", "files", "-o", str(tmp_path / "o")]) == 2


def test_markdown_to_text_rules() -> None:
    md = (
        "# Title #\n\n> quoted **bold** and *em* text\n\n1. first [link](https://x.test) item\n"
        "- ![alt text](img.png) and `code_span`\n\n---\n\n| a | b \\| c |\n|---|:---:|\n| 1 | 2 |\n\n"
        "```\n# not a heading\n**kept**\n```\n\n2 * 3 * 4 and ~~old~~ snake_case\n"
    )
    assert markdown_to_text(md) == (
        "Title\n\nquoted bold and em text\n\nfirst link item\nalt text and code_span\n\n"
        "a\tb | c\n1\t2\n\n# not a heading\n**kept**\n\n2 * 3 * 4 and old snake_case\n"
    )
