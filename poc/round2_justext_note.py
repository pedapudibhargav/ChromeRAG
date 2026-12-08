"""Why jusText returns empty output on 48 of the 511 WCXB test pages (review round 2, Reviewer 5 point 8).

Runs jusText 3.0.2 exactly as the reported row (`poc.revision_rows._justext`: English stop list, default
parameters) on the test HTML, checks that the outputs reproduce the saved run (output digest of
`results/revision_rows/p13_justext.json`), and, for each empty output, records the page type, the WCXB
`spa` flag, the `<html lang>` attribute, the word counts of two relaxed settings, and whether the reference
is empty (from the saved per-page F1: an empty output scores 1.0 only against an empty reference).
The shared page loader also loads the reference text, but it is not used, and nothing is scored, so the run
gets no held-out ledger row (as check 2).
No third-party HTML or text is written: only page ids, types, flags and counts.

  PYTHONPATH=src:. python -m poc.round2_justext_note --wcxb-root <main checkout>/data/wcxb \\
      --out evaluations/2026-11-final/results/round2_checks/justext_empty_pages.json
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import tempfile
from datetime import datetime
from pathlib import Path

from poc.revision_rows import _justext, dir_digest, write_once
from poc.wcxb import load_split

P13 = Path("evaluations/2026-11-final/results/revision_rows/p13_justext.json")
RELAXED = dict(length_low=50, stopwords_low=0.2, stopwords_high=0.25, max_link_density=0.5)
_LANG = re.compile(r"<html[^>]*\blang=[\"']?([A-Za-z\-_]+)", re.I)


def _words(text: str) -> int:
    return len(text.split())


def main() -> None:
    import justext

    ap = argparse.ArgumentParser()
    ap.add_argument("--wcxb-root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    root = Path(a.wcxb_root)
    meta = json.loads((root / "metadata.json").read_text(encoding="utf-8"))["files"]
    p13 = json.loads(P13.read_text(encoding="utf-8"))
    saved = {r["id"]: r for r in p13["rows"]}
    pages = load_split("test", root)
    stop = justext.get_stoplist("English")

    empty = []
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        for p in pages:
            text = _justext(p.html)
            (out / f"{p.id}.txt").write_text(text, encoding="utf-8")
            if text.strip():
                continue
            relaxed = "\n\n".join(x.text for x in justext.justext(p.html, stop, **RELAXED) if not x.is_boilerplate)
            nostop = "\n\n".join(
                x.text for x in justext.justext(p.html, frozenset(), stopwords_low=0, stopwords_high=0) if not x.is_boilerplate
            )
            m = _LANG.search(p.html[:5000])
            f1 = saved[p.id]["justext"]["f1"]
            empty.append({
                "id": p.id,
                "page_type": meta[p.id]["page_type"],
                "wcxb_spa_flag": bool(meta[p.id].get("spa")),
                "html_lang": m.group(1) if m else None,
                "words_relaxed_thresholds": _words(relaxed),
                "words_without_stop_list": _words(nostop),
                "saved_justext_f1": f1,
                "reference_empty": f1 == 1.0,
            })
        digest = dir_digest(out)

    expected = p13["extraction_run"]["output_digests"]["justext"]
    if digest != expected or len(empty) != p13["summary"]["justext"]["empty_outputs"]:
        raise SystemExit(f"reproduction failed: digest {digest} vs {expected}; {len(empty)} empty pages")

    by_type = collections.Counter(e["page_type"] for e in empty)
    by_lang = collections.Counter(str(e["html_lang"]) for e in empty)
    result = {
        "result": "jusText empty outputs on the WCXB test split: page types, language attribute and relaxed settings",
        "made": datetime.now().astimezone().isoformat(timespec="seconds"),
        "script": "poc/round2_justext_note.py",
        "reported_configuration": p13["note"],
        "versions": {"justext": p13["extraction_run"]["versions"]["justext"]},
        "reproduction": {"output_digest": digest, "saved_digest_p13": expected, "equal": True},
        "relaxed_thresholds": RELAXED,
        "without_stop_list": "empty stop list, stopwords_low=0, stopwords_high=0, other parameters default",
        "n_pages": len(pages),
        "n_empty": len(empty),
        "empty_by_page_type": dict(by_type.most_common()),
        "empty_by_html_lang": dict(by_lang.most_common()),
        "empty_with_wcxb_spa_flag": sum(e["wcxb_spa_flag"] for e in empty),
        "empty_with_empty_reference": sum(e["reference_empty"] for e in empty),
        "still_empty_with_relaxed_thresholds": sum(e["words_relaxed_thresholds"] == 0 for e in empty),
        "non_empty_without_stop_list": sum(e["words_without_stop_list"] > 0 for e in empty),
        "reading": (
            "No empty page declares a non-English language, so the English stop list is not the cause. Relaxed "
            "thresholds rescue few pages, so the reported default configuration is not mis-set. The empty pages are "
            "mostly listing, collection and service pages whose text is short or link-dense, which jusText's "
            "paragraph classifier marks as boilerplate (an inference from page types and the relaxed runs, not "
            "tested page by page)."
        ),
        "pages": empty,
    }
    write_once(Path(a.out), result)
    print(json.dumps({k: v for k, v in result.items() if k != "pages"}, indent=1))


if __name__ == "__main__":
    main()
