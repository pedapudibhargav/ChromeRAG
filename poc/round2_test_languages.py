"""Languages of the 511 WCXB test pages (review round 2, Reviewer 5, point 8): declared and by script.

For each test page, records the primary subtag of `<html lang>` (or none) and the share of non-Latin letters
among all letters of the visible text (BeautifulSoup text with script, style, noscript and template removed;
a letter is any character for which `str.isalpha()` is true; Latin = Unicode name starting "LATIN").
Only counts and page ids are written; no page text, no reference text, and nothing is scored, so the run gets
no held-out ledger row.

  PYTHONPATH=src:. python -m poc.round2_test_languages --wcxb-root <main checkout>/data/wcxb \\
      --out evaluations/2026-11-final/results/round2_checks/test_languages.json
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

from poc.revision_rows import write_once
from poc.wcxb import load_split

_LANG = re.compile(r"<html[^>]*\blang=[\"']?([A-Za-z\-_]+)", re.I)
THRESHOLD = 0.30


def non_latin_share(html: str) -> tuple[float, int]:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript", "template"]):
        t.decompose()
    letters = [c for c in soup.get_text(" ") if c.isalpha()]
    if not letters:
        return 0.0, 0
    non_latin = sum(1 for c in letters if not unicodedata.name(c, "").startswith("LATIN"))
    return non_latin / len(letters), len(letters)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wcxb-root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    pages = load_split("test", a.wcxb_root)
    langs = collections.Counter()
    shares = {}
    for p in pages:
        m = _LANG.search(p.html[:5000])
        langs[m.group(1).split("-")[0].split("_")[0].lower() if m else "none"] += 1
        share, n = non_latin_share(p.html)
        shares[p.id] = (round(share, 4), n)
    over = sorted(pid for pid, (s, _) in shares.items() if s > THRESHOLD)
    top = sorted(shares.items(), key=lambda kv: -kv[1][0])[:5]
    out = {
        "result": "Declared language and non-Latin letter share of the WCXB test pages",
        "script": "poc/round2_test_languages.py",
        "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n_pages": len(pages),
        "html_lang_primary_subtag": dict(langs.most_common()),
        "non_latin_letter_share_threshold": THRESHOLD,
        "pages_over_threshold": len(over),
        "page_ids_over_threshold": over,
        "largest_shares": [{"id": pid, "share": s, "letters": n} for pid, (s, n) in top],
        "definition": "letters = str.isalpha() characters of the visible text (script, style, noscript, template "
        "removed); non-Latin = Unicode name not starting with LATIN",
    }
    write_once(Path(a.out), out)
    print(json.dumps({k: out[k] for k in ("n_pages", "html_lang_primary_subtag", "pages_over_threshold",
                                          "largest_shares")}, indent=1))


if __name__ == "__main__":
    main()
