"""Forum-page scores of ChromeRAG, Trafilatura (comments on) and rs-trafilatura, from the published per-page rows.

Post hoc summary for the README; nothing is extracted or scored again. Rows: 0.1.5 evaluation,
`evaluations/2026-11-final/results/round2_checks/trafilatura_comments_wcxb.json` (51 forum pages of the WCXB test
split), and `revision_rows/p03_extra_rows.json` for rs-trafilatura 0.1.1. Intervals: paired difference per page, sites resampled with replacement, 5,000 draws, as in
poc/revision_rows.py. The F1 row must equal the published one, which checks the recomputation.

    python scripts/forum_recall.py --out evaluations/2026-12-release-0.1.9/forum_recall.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from poc.revision_rows import paired  # noqa: E402

RESULTS = "evaluations/2026-11-final/results/"
SOURCE = RESULTS + "round2_checks/trafilatura_comments_wcxb.json"
SOURCE_RS = RESULTS + "revision_rows/p03_extra_rows.json"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    data = json.loads((ROOT / SOURCE).read_text(encoding="utf-8"))
    rows = [r for r in data["rows"] if r["type"] == "forum"]
    p03 = json.loads((ROOT / SOURCE_RS).read_text(encoding="utf-8"))
    rows_rs = [r for r in p03["rows"] if r["type"] == "forum"]
    assert [r["id"] for r in rows_rs] == [r["id"] for r in rows]
    tools = ("chromerag_balanced", "trafilatura_comments")
    keys = ("r", "p", "f1")
    result = {
        "check": "Recall and precision on the 51 WCXB test forum pages, ChromeRAG 0.1.5 balanced (front matter removed) "
        "against Trafilatura 2.2.0 with comments and rs-trafilatura 0.1.1",
        "script": "scripts/forum_recall.py",
        "sources": [SOURCE, SOURCE_RS],
        "limits": "post hoc; the test split was consulted during development; the gain is shown mainly on forum software "
        "seen in training",
        "n_pages": len(rows),
        "mean": {t: {k: round(sum(r[t][k] for r in rows) / len(rows), 4) for k in ("p", "r", "f1")} for t in tools},
        "chromerag_minus_trafilatura_comments": paired(rows, *tools, keys=keys),
        "chromerag_minus_rs_trafilatura": paired(rows_rs, "chromerag_balanced", "rs_trafilatura", keys=keys),
    }
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
