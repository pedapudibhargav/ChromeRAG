"""Words per chunk of `ExtractResult.chunks()` on the 511 WCXB test pages, for the installed or PYTHONPATH version.

Counts only; no page text is written. Whitespace-split words of `chunk.text`, as in poc/round2_chunk_sizes.py.

    PYTHONPATH=src python scripts/chunk_sizes_019.py --wcxb-root data/wcxb \\
        --out evaluations/2026-12-release-0.1.9/chunk_sizes.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import chromerag
from chromerag import ChromeRAG

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _sizes(page: tuple[str, str]) -> list[int]:
    html, url = page
    return [len(c.text.split()) for c in ChromeRAG().extract(html, url=url).chunks()]


def main() -> int:
    from poc.wcxb import load_split

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wcxb-root", default=str(ROOT / "data" / "wcxb"))
    ap.add_argument("--jobs", type=int, default=max(1, min(10, (os.cpu_count() or 2) - 4)))
    ap.add_argument("--label", default="", help="what was measured, when the version string does not say (unreleased code)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    pages = [(p.html, p.url) for p in load_split("test", root=args.wcxb_root)]
    with ProcessPoolExecutor(args.jobs) as pool:
        per_page = list(pool.map(_sizes, pages, chunksize=8))
    sizes = np.array([n for page in per_page for n in page])
    result = {
        "check": "Words per chunk, default max_words=180 and min_words=50, WCXB test split",
        "script": "scripts/chunk_sizes_019.py",
        "chromerag_version": chromerag.__version__,
        "label": args.label,
        "pages": len(pages),
        "pages_without_chunks": sum(not page for page in per_page),
        "chunks": int(sizes.size),
        "median_words": float(np.median(sizes)),
        "p90_words": float(np.percentile(sizes, 90)),
        "max_words": int(sizes.max()),
        "chunks_over_180_words": int((sizes > 180).sum()),
        "chunks_under_50_words": int((sizes < 50).sum()),
    }
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
