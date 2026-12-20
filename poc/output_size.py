"""Output size on the WCXB test split: how much text each converter hands to an LLM.

Runs ChromeRAG (balanced, the default) and four other converters on the stored HTML of the 511 WCXB test pages and
counts characters and words of each output. No network. Tokens are estimated as characters / 4; the script needs no
tokenizer file, so the token figures are an estimate, not a count for any one model.

Converters and settings:
  chromerag    ChromeRAG().extract(html, url=url).markdown, front matter included (what a pipeline stores)
  trafilatura  trafilatura.extract(html, url=url, output_format="markdown", include_tables=True), default comments
  markitdown   MarkItDown().convert(<page saved as .html>).text_content
  markdownify  markdownify.markdownify() after removing script, style, noscript and template elements
  html2text    html2text.HTML2Text() with body_width = 0

Only totals, medians and counts are written (no HTML, no Markdown):

    python poc/output_size.py --wcxb-root data/wcxb --out evaluations/2026-12-release-0.1.8/output_size.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import tempfile
import time
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ("chromerag", "trafilatura", "markitdown", "markdownify", "html2text")


def _words(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def _version(dist: str) -> str:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return "not installed"


def make_converters() -> dict:
    import html2text
    import markdownify
    import trafilatura
    from bs4 import BeautifulSoup
    from markitdown import MarkItDown

    from chromerag import ChromeRAG

    crag = ChromeRAG()
    mid = MarkItDown()

    def run_markitdown(html: str, url: str) -> str:
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as handle:
            handle.write(html)
            path = handle.name
        try:
            return mid.convert(path).text_content
        finally:
            os.unlink(path)

    def run_markdownify(html: str, url: str) -> str:
        soup = BeautifulSoup(html, "lxml")
        for tag in soup(["script", "style", "noscript", "template"]):
            tag.decompose()
        return markdownify.markdownify(str(soup))

    def run_html2text(html: str, url: str) -> str:
        conv = html2text.HTML2Text()
        conv.body_width = 0
        return conv.handle(html)

    return {
        "chromerag": lambda html, url: crag.extract(html, url=url).markdown,
        "trafilatura": lambda html, url: trafilatura.extract(
            html, url=url, output_format="markdown", include_tables=True
        ) or "",
        "markitdown": run_markitdown,
        "markdownify": run_markdownify,
        "html2text": run_html2text,
    }


def summarize(rows: list[dict]) -> dict:
    ok = [r for r in rows if not any(f"{t}_error" in r for t in TOOLS)]
    totals = {t: sum(r[f"{t}_chars"] for r in rows) for t in TOOLS}
    totals |= {"raw_html": sum(r["html_chars"] for r in rows), "ground_truth": sum(r["gt_chars"] for r in rows)}
    base = totals["markitdown"]
    table = {
        name: {
            "characters": chars,
            "tokens_estimate": round(chars / 4),
            "vs_markitdown": round(chars / base - 1, 3) if base else None,
        }
        for name, chars in totals.items()
    }

    def per_page(a: str, b: str) -> dict:
        pairs = [(r[f"{a}_chars"], r[f"{b}_chars"]) for r in ok if r[f"{b}_chars"] > 0]
        ratios = [x / y - 1 for x, y in pairs]
        return {
            "pages": len(pairs),
            "median_change": round(statistics.median(ratios), 3) if ratios else None,
            "pages_smaller": sum(1 for x, y in pairs if x < y),
            "pages_larger": sum(1 for x, y in pairs if x > y),
        }

    by_type: dict[str, dict] = {}
    for ptype in sorted({r["page_type"] for r in ok}):
        sub = [r for r in ok if r["page_type"] == ptype]
        mid = sum(r["markitdown_chars"] for r in sub)
        by_type[ptype] = {
            "pages": len(sub),
            "chromerag_vs_markitdown": round(sum(r["chromerag_chars"] for r in sub) / mid - 1, 3) if mid else None,
            "chromerag_vs_trafilatura": round(
                sum(r["chromerag_chars"] for r in sub) / max(1, sum(r["trafilatura_chars"] for r in sub)) - 1, 3
            ),
        }
    return {
        "pages": len(rows),
        "pages_without_errors": len(ok),
        "errors": {t: sum(1 for r in rows if f"{t}_error" in r) for t in TOOLS},
        "totals": table,
        "per_page": {
            "chromerag_vs_markitdown": per_page("chromerag", "markitdown"),
            "chromerag_vs_trafilatura": per_page("chromerag", "trafilatura"),
            "chromerag_vs_ground_truth": per_page("chromerag", "gt"),
        },
        "by_page_type": by_type,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wcxb-root", default=str(ROOT / "data" / "wcxb"))
    ap.add_argument("--split", default="test")
    ap.add_argument("--out", default=str(ROOT / "evaluations/2026-12-release-0.1.8/output_size.json"))
    args = ap.parse_args(argv)

    sys.path.insert(0, str(ROOT))
    from poc.wcxb import load_split

    pages = load_split(args.split, root=args.wcxb_root)
    converters = make_converters()
    rows = []
    t0 = time.perf_counter()
    for page in pages:
        row = {
            "page_type": page.page_type,
            "html_chars": len(page.html),
            "gt_chars": len(page.main_content or ""),
        }
        for name, convert in converters.items():
            try:
                text = convert(page.html, page.url)
            except Exception as exc:  # noqa: BLE001 - a converter failure counts as empty output
                text = ""
                row[f"{name}_error"] = type(exc).__name__
            row[f"{name}_chars"], row[f"{name}_words"] = len(text), _words(text)
        rows.append(row)

    import chromerag

    report = {
        "check": "Output size per converter on the WCXB test split; tokens estimated as characters / 4",
        "split": args.split,
        "versions": {
            "chromerag": chromerag.__version__,
            "trafilatura": _version("trafilatura"),
            "markitdown": _version("markitdown"),
            "markdownify": _version("markdownify"),
            "html2text": _version("html2text"),
        },
        "seconds": round(time.perf_counter() - t0, 1),
        **summarize(rows),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    t = report["totals"]
    for name in ("raw_html", "html2text", "markdownify", "markitdown", "chromerag", "trafilatura", "ground_truth"):
        row = t[name]
        print(f"{name:13s} {row['characters']:>11,d} chars  ~{row['tokens_estimate']:>10,d} tokens  {row['vs_markitdown']:+.1%}")
    print(json.dumps(report["per_page"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
