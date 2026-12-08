"""Behaviour of ChromeRAG on small synthetic non-English pages (review round 2, Reviewer 5, point 8).

Builds one synthetic page per language (German, Russian, Hindi, Chinese, English control): a title, a nav
link, an `<h1>`, six copies of one paragraph inside `<main>`, and a footer. The paragraphs are written for
this check and are not third-party text. Each page is extracted with the default `balanced` mode, with
`coverage`, and with the Trafilatura-style rules (`enable_trafilatura_rules`), only their micro-leaf pass
(`trafilatura_micro`), the YAML rules (`enable_rules`, CLI `--no-rules`) or the learned filter (`enable_lbc`)
switched off, to locate the stage that removes the text. The file records Markdown word
counts and warnings. No page is scored, so the run gets no held-out ledger row.

This is a check of behaviour on five constructed pages, not an evaluation of non-English extraction.

  PYTHONPATH=src:. python -m poc.round2_nonenglish \\
      --out evaluations/2026-11-final/results/round2_checks/nonenglish_synthetic.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import warnings
from datetime import datetime, timezone
from pathlib import Path

import chromerag
from chromerag import ChromeRAG, ContentPriority, PipelineConfig

SAMPLES = {
    "de": (
        "Die Entwicklung der Webextraktion hat in den letzten Jahren große Fortschritte gemacht. "
        "Moderne Systeme erkennen den Hauptinhalt einer Seite und entfernen Navigation, Fußzeilen und "
        "Werbung. Dabei spielt die Sprache des Textes häufig eine Rolle, weil viele Verfahren auf "
        "Stoppwörtern beruhen. "
    ),
    "ru": (
        "Разработка методов извлечения содержимого веб-страниц сделала большие успехи за последние годы. "
        "Современные системы определяют основной текст страницы и удаляют навигацию, нижние колонтитулы и "
        "рекламу. При этом язык текста часто имеет значение, поскольку многие методы опираются на списки "
        "стоп-слов. "
    ),
    "zh": (
        "网页内容提取技术近年来取得了很大进展。现代系统可以识别页面的主要内容，并删除导航栏、页脚和广告。"
        "文本的语言往往很重要，因为许多方法依赖于停用词表。这个段落用来测试系统在中文页面上的表现，"
        "包含足够多的字符以通过长度检查。"
    ),
    "hi": (
        "वेब सामग्री निष्कर्षण तकनीक ने हाल के वर्षों में बड़ी प्रगति की है। आधुनिक प्रणालियाँ पृष्ठ की मुख्य "
        "सामग्री को पहचानती हैं और नेविगेशन, फुटर और विज्ञापन हटा देती हैं। पाठ की भाषा अक्सर महत्वपूर्ण होती है "
        "क्योंकि कई विधियाँ स्टॉप शब्दों पर निर्भर करती हैं। "
    ),
    "en": (
        "The development of web extraction has made great progress in recent years. Modern systems "
        "identify the main content of a page and remove navigation, footers and advertising. The language "
        "of the text often matters, because many methods rely on stop words. "
    ),
}

SETTINGS = {
    "balanced (default)": dict(priority=ContentPriority.BALANCED),
    "coverage": dict(priority=ContentPriority.COVERAGE),
    "balanced, Trafilatura-style rules off": dict(
        priority=ContentPriority.BALANCED, enable_trafilatura_rules=False
    ),
    "balanced, learned filter off": dict(priority=ContentPriority.BALANCED, enable_lbc=False),
    # Round 2 (G13): the narrowest switch that keeps the text, and what the CLI offers.
    "balanced, micro-leaf pass off (trafilatura_micro=False)": dict(
        priority=ContentPriority.BALANCED, trafilatura_micro=False
    ),
    "balanced, YAML rules off (CLI --no-rules)": dict(priority=ContentPriority.BALANCED, enable_rules=False),
}


def page(lang: str) -> str:
    body = "".join(f"<p>{SAMPLES[lang]} ({j})</p>" for j in range(6))
    return (
        f'<html lang="{lang}"><head><title>Test</title></head><body><nav><a href="/">Home</a></nav>'
        f"<main><h1>Titel</h1>{body}</main><footer>x</footer></body></html>"
    )


def run(html: str, setting: dict) -> dict:
    kw = dict(setting)
    cfg = PipelineConfig.from_priority(kw.pop("priority"), **kw)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r = ChromeRAG(config=cfg).extract(html, url="https://example.com/a")
    md = r.markdown or ""
    return {
        "markdown_words": len(md.split()),
        "markdown_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        "warnings": list(r.warnings),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rows = {}
    for lang in SAMPLES:
        html = page(lang)
        rows[lang] = {
            "input_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
            "input_words": len(SAMPLES[lang].split()) * 6,
            "settings": {name: run(html, s) for name, s in SETTINGS.items()},
        }
    out = {
        "check": "ChromeRAG on synthetic non-English pages (behaviour check, not an evaluation)",
        "script": "poc/round2_nonenglish.py",
        "chromerag_version": chromerag.__version__,
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "page_template": "title, nav link, <h1>Titel</h1>, six copies of one paragraph in <main>, footer",
        "rows": rows,
    }
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for lang, r in rows.items():
        print(lang, {k: (v["markdown_words"], v["warnings"]) for k, v in r["settings"].items()})


if __name__ == "__main__":
    main()
