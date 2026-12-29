"""CLI workflow (extract / learn / batch) and chrome-pruning regression tests."""

from __future__ import annotations

import json
from pathlib import Path

from chromerag import ChromeRAG, mine_site_chrome
from chromerag.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "site"


def test_content_wrapper_with_sidebar_class_is_not_pruned() -> None:
    # Regression: class tokens like "has-sidebar" used to delete the whole article body.
    prose = "Vitest is a testing framework powered by Vite with a Jest compatible API. " * 20
    html = (
        "<html><body><aside>Guide Config API</aside>"
        f'<div class="VPContent has-sidebar"><div class="doc"><p>{prose}</p></div></div>'
        "</body></html>"
    )
    md = ChromeRAG().extract(html).markdown
    assert "Jest compatible API" in md


def test_small_sidebar_is_still_pruned() -> None:
    body = "Content paragraph about database migrations and schema versioning. " * 20
    html = (
        '<html><body><div class="sidebar"><p>Related links and other navigation</p></div>'
        f"<main><p>{body}</p></main></body></html>"
    )
    md = ChromeRAG().extract(html).markdown
    assert "database migrations" in md
    assert "Related links" not in md


def test_learn_creates_missing_output_dir_and_batch_uses_model(tmp_path: Path) -> None:
    model = tmp_path / "nested" / "dir" / "site.json"
    assert main(["learn", str(EXAMPLES), "-o", str(model), "--min-pages", "3"]) == 0
    payload = json.loads(model.read_text(encoding="utf-8"))
    assert payload["models"]["docs.example.com/docs"]["signatures"]

    out = tmp_path / "batch"
    assert main(["batch", str(EXAMPLES), "-o", str(out), "--chrome-model", str(model)]) == 0
    summary = json.loads((out / "batch_summary.json").read_text(encoding="utf-8"))
    assert len(summary) == 4
    assert all(row["stce_applied"] for row in summary)
    assert [p.name for p in (out / "pricing").iterdir()] == ["chromerag.md"]
    pricing = (out / "pricing" / "chromerag.md").read_text(encoding="utf-8")
    assert "Widget Summit" not in pricing  # repeated in-content paragraph removed by STCE
    single = ChromeRAG().extract((EXAMPLES / "pricing.html").read_text(encoding="utf-8")).markdown
    assert "Plans and pricing" in single
    assert "| Team |" in pricing and "| 49 |" in pricing  # pipe table, content kept


def test_extract_writes_into_missing_dir(tmp_path: Path) -> None:
    out = tmp_path / "a" / "b" / "pricing.md"
    assert main(["extract", str(EXAMPLES / "pricing.html"), "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("---")


def test_extract_url_names_the_commands_that_fetch(capsys) -> None:
    url = "HTTPS://example.com/a?b=1&c=2"
    assert main(["extract", url]) == 2
    err = capsys.readouterr().err
    assert f"This is a URL, not a file: {url}" in err
    assert f"curl -L -o page.html '{url}'" in err  # quoted for the shell
    assert "chromerag mcp" in err and "chromerag serve --openwebui" in err
    assert "File not found" not in err and "poc." not in err


def test_extract_very_long_url_does_not_crash(monkeypatch, capsys) -> None:
    # On Python 3.12 Path.exists() raises OSError for such a name; newer versions return False.
    def too_long(self: Path, **kwargs: object) -> bool:
        raise OSError(63, "File name too long")

    monkeypatch.setattr(Path, "exists", too_long)
    url = "https://example.com/?q=" + "a" * 2000
    assert main(["extract", url]) == 2
    assert "This is a URL, not a file" in capsys.readouterr().err


def test_extract_missing_file_message(tmp_path: Path, capsys) -> None:
    missing = tmp_path / "no.html"
    assert main(["extract", str(missing)]) == 2
    err = capsys.readouterr().err
    assert f"File not found: {missing}" in err
    assert "poc." not in err  # poc/ is not in the wheel


def test_pricing_example_chunk_matches_readme(capsys) -> None:
    # README quick start 2 and scripts/readme_smoke.sh.
    assert main(["extract", str(EXAMPLES / "pricing.html"), "--chunks"]) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [r["heading_path"] for r in rows] == [["Plans and pricing"]]
    assert "\n\n## Reference table\n\n| Plan |" in rows[0]["text"]


def test_missing_chrome_model_is_a_clean_error(tmp_path: Path) -> None:
    rc = main(
        ["batch", str(EXAMPLES), "-o", str(tmp_path / "o"), "--chrome-model", "nope.json"]
    )
    assert rc == 2


def _page(path: str, block: str, body: str) -> tuple[str, str]:
    return (
        f"https://docs.example.com/docs/{path}",
        f"<html><body>{block}<main><p>{body}</p></main></body></html>",
    )


PROMO = (
    '<div class="css-x1y2z3"><a href="/signup">Get started free</a> and deploy '
    "your first widget in minutes</div>"
)


def test_stce_keeps_match_far_larger_than_learned_block() -> None:
    # Regression: a CSS-in-JS class learned from a small promo also wrapped a whole
    # article on another page, and STCE deleted the article.
    pages = [_page(f"p{i}", PROMO, f"Distinct page {i} body text. " * 30) for i in range(3)]
    model = mine_site_chrome(pages, min_pages=3)["docs.example.com/docs"]
    assert model.signatures

    article = "Configuring retries for webhook delivery with exponential backoff. " * 40
    html = f'<html><body>{PROMO}<div class="css-x1y2z3"><p>{article}</p></div></body></html>'
    md = ChromeRAG(site_chrome=model).extract(html, url="https://docs.example.com/docs/x").markdown
    assert "exponential backoff" in md


def test_stce_does_not_learn_shared_class_with_different_text() -> None:
    # Link cards share a class on every page but carry different text: content, not chrome.
    pages = [
        _page(
            f"p{i}",
            f'<div class="CardGroup"><a href="/a{i}">Guide {i}: accept payments online</a>'
            f'<a href="/b{i}">Tutorial {i}: build a checkout flow</a></div>',
            f"Distinct page {i} body text. " * 30,
        )
        for i in range(3)
    ]
    model = mine_site_chrome(pages, min_pages=3)["docs.example.com/docs"]
    assert not model.signatures


def test_stce_counts_a_repeated_url_once() -> None:
    first = _page("pricing", PROMO, "Pricing body. " * 30)
    pages = [first, (first[0] + "/", first[1]), _page("other", PROMO, "Other body. " * 30)]
    model = mine_site_chrome(pages, min_pages=3)["docs.example.com/docs"]
    assert model.n_pages == 2
    assert not model.signatures


def test_stce_learns_identical_short_text_without_chrome_markup() -> None:
    # A tagline repeated verbatim on every page is template even without nav/footer markup.
    tagline = '<div id="siteSub">From Example Docs, the free handbook</div>'
    pages = [_page(f"p{i}", tagline, f"Distinct page {i} body text. " * 30) for i in range(3)]
    model = mine_site_chrome(pages, min_pages=3)["docs.example.com/docs"]
    assert model.signatures
    html = pages[0][1]
    md = ChromeRAG(site_chrome=model).extract(html, url=pages[0][0]).markdown
    assert "free handbook" not in md
    assert "Distinct page 0" in md


def test_stce_keeps_content_that_only_shares_a_utility_class() -> None:
    # Utility CSS classes give unrelated blocks one signature; the learned block is a link bar,
    # the later match is prose with different text, so it must stay.
    bar = (
        '<div class="flex gap-4"><a href="/a">Home</a> <a href="/b">Guides and tutorials</a> '
        '<a href="/c">API reference</a> <a href="/d">Changelog</a></div>'
    )
    pages = [_page(f"p{i}", bar, f"Distinct page {i} body text. " * 30) for i in range(3)]
    model = mine_site_chrome(pages, min_pages=3)["docs.example.com/docs"]
    assert model.signatures
    prose = "Retry failed webhook deliveries with exponential backoff and jitter."
    html = f'<html><body>{bar}<main><div class="flex gap-4"><p>{prose}</p></div></main></body></html>'
    md = ChromeRAG(site_chrome=model).extract(html, url="https://docs.example.com/docs/x").markdown
    assert "exponential backoff" in md
    assert "API reference" not in md


def test_stce_counts_near_duplicate_pages_once() -> None:
    # The same page published for several versions must not turn its content into "template".
    body = "Django documentation: tutorials, topic guides, reference and how-to guides. " * 20
    pages = [
        (f"https://docs.example.com/docs/{v}/", f'<html><body><div class="intro">{body}</div></body></html>')
        for v in ("5.2", "5.1", "5.0", "4.2")
    ]
    model = mine_site_chrome(pages, min_pages=3)["docs.example.com/docs"]
    assert model.n_pages == 1
    assert not model.signatures


def test_stce_keeps_link_list_content_that_only_shares_a_layout_class() -> None:
    # A list of resource links shares a layout class with a learned link bar; link density
    # alone must not make it removable when its text differs from what was learned.
    bar = (
        '<div class="grid-row"><a href="/a">Home</a> <a href="/b">Guides and tutorials</a> '
        '<a href="/c">API reference</a> <a href="/d">Changelog</a></div>'
    )
    pages = [_page(f"p{i}", bar, f"Distinct page {i} body text. " * 30) for i in range(3)]
    model = mine_site_chrome(pages, min_pages=3)["docs.example.com/docs"]
    assert model.signatures
    profiles = (
        '<div class="grid-row"><a href="/p1">Cloud Security Community Profile</a> '
        '<a href="/p2">Financial Sector CSF Profile</a></div>'
    )
    html = f"<html><body>{bar}<main><p>Community profiles:</p>{profiles}</main></body></html>"
    md = ChromeRAG(site_chrome=model).extract(html, url="https://docs.example.com/docs/x").markdown
    assert "Financial Sector CSF Profile" in md


# --- 0.1.7: site-template learning in `batch` is opt-in (--learn) ---------------------------


def _batch_outputs(out: Path) -> dict[str, str]:
    return {p.parent.name: p.read_text(encoding="utf-8") for p in sorted(out.glob("*/chromerag.md"))}


def test_batch_default_does_not_learn(tmp_path: Path) -> None:
    out, saved = tmp_path / "default", tmp_path / "saved.json"
    assert main(["batch", str(EXAMPLES), "-o", str(out), "--save-chrome", str(saved)]) == 0
    summary = json.loads((out / "batch_summary.json").read_text(encoding="utf-8"))
    assert len(summary) == 4
    assert not any(row["stce_applied"] for row in summary)
    assert all(row["chrome_group"] is None and row["stce_removed"] == 0 for row in summary)
    assert json.loads(saved.read_text(encoding="utf-8"))["models"] == {}  # nothing mined

    # Same Markdown as extracting each page with no site model.
    outputs = _batch_outputs(out)
    assert len(outputs) == 4
    for meta_path in sorted(EXAMPLES.glob("*.meta.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        single = tmp_path / "single" / f"{meta['id']}.md"
        html = str(EXAMPLES / f"{meta['id']}.html")
        assert main(["extract", html, "-o", str(single), "--url", meta["url"]]) == 0
        assert outputs[meta["id"]] == single.read_text(encoding="utf-8")


def test_batch_default_matches_library_without_model(tmp_path: Path) -> None:
    from chromerag.batch import learn_then_extract
    from chromerag.cli import _load_fixture_dir

    out = tmp_path / "o"
    assert main(["batch", str(EXAMPLES), "-o", str(out)]) == 0
    results, models = learn_then_extract(_load_fixture_dir(EXAMPLES))  # library default: no learning
    assert models == {}
    assert _batch_outputs(out) == {r.page_id: r.result.markdown for r in results}


def test_batch_learn_mines_and_applies_site_model(tmp_path: Path) -> None:
    out, saved = tmp_path / "learn", tmp_path / "saved.json"
    assert main(["batch", str(EXAMPLES), "-o", str(out), "--learn", "--save-chrome", str(saved)]) == 0
    models = json.loads(saved.read_text(encoding="utf-8"))["models"]
    assert models["docs.example.com/docs"]["n_pages"] == 4  # a site model was mined


def test_batch_learn_applies_learned_signatures(tmp_path: Path) -> None:
    # With the default min_pages (5) the four example pages form no signatures, so check
    # the learn path on a site with enough pages: a repeated promo block is removed.
    site = tmp_path / "site"
    site.mkdir()
    for i in range(6):
        url, html = _page(f"p{i}", PROMO, f"Distinct page {i} body text about topic {i}. " * 30)
        (site / f"p{i}.html").write_text(html, encoding="utf-8")
        (site / f"p{i}.meta.json").write_text(json.dumps({"id": f"p{i}", "url": url}), encoding="utf-8")
    learned, plain = tmp_path / "learned", tmp_path / "plain"
    assert main(["batch", str(site), "-o", str(learned), "--learn"]) == 0
    assert main(["batch", str(site), "-o", str(plain)]) == 0
    s_learn = json.loads((learned / "batch_summary.json").read_text(encoding="utf-8"))
    s_plain = json.loads((plain / "batch_summary.json").read_text(encoding="utf-8"))
    assert all(row["stce_applied"] for row in s_learn)
    assert not any(row["stce_applied"] for row in s_plain)


def test_batch_no_learn_is_accepted_deprecated_no_op(tmp_path: Path, capsys) -> None:
    default, legacy = tmp_path / "default", tmp_path / "legacy"
    assert main(["batch", str(EXAMPLES), "-o", str(default)]) == 0
    capsys.readouterr()
    assert main(["batch", str(EXAMPLES), "-o", str(legacy), "--no-learn"]) == 0
    assert "deprecated" in capsys.readouterr().err
    assert _batch_outputs(legacy) == _batch_outputs(default)


def test_batch_learn_with_chrome_model_is_an_error(tmp_path: Path, capsys) -> None:
    model = tmp_path / "site.json"
    assert main(["learn", str(EXAMPLES), "-o", str(model), "--min-pages", "3"]) == 0
    capsys.readouterr()
    out = tmp_path / "o"
    rc = main(["batch", str(EXAMPLES), "-o", str(out), "--learn", "--chrome-model", str(model)])
    assert rc == 2
    assert "--learn and --chrome-model cannot be combined" in capsys.readouterr().err
    assert not out.exists()
