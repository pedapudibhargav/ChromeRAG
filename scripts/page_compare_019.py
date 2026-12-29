"""Thin-page flag and Markdown of tag v0.1.8 and of the working tree, page by page, on both WCXB splits.

All 511 test and 1,497 development pages are used, also the two development pages without a reference. For every page: `is_thin`, `likely_js_shell` and a hash of the Markdown of `ChromeRAG().extract(html, url=...)`. No page
is scored, and only counts and page ids are written. The gate (exit code 1) is the test split: no flag and no Markdown
may change there. On the development split, changed pages are listed.

    python scripts/page_compare_019.py --wcxb-root data/wcxb --out evaluations/2026-12-release-0.1.9/page_compare.json

`--base-src PATH` compares with another src/ folder in place of the tag.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG = "v0.1.8"
SPLITS = ("test", "dev")


def worker(args: argparse.Namespace) -> int:
    import chromerag
    from chromerag import ChromeRAG

    if Path(args.worker).resolve() not in Path(chromerag.__file__).resolve().parents:
        raise SystemExit(f"chromerag imported from {chromerag.__file__}, expected under {args.worker}")
    rag, rows = ChromeRAG(), {}
    part, parts = args.part
    for split in SPLITS:
        folder = Path(args.wcxb_root) / split
        for path in sorted((folder / "html").glob("*.html.gz"))[part::parts]:
            page_id = path.name.split(".")[0]
            meta = json.loads((folder / "ground-truth" / f"{page_id}.json").read_text(encoding="utf-8"))
            with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as fh:
                html = fh.read()
            result = rag.extract(html, url=meta.get("url", ""))
            rows[f"{split}/{page_id}"] = [
                result.input_quality["is_thin"],
                result.input_quality["likely_js_shell"],
                hashlib.sha256(result.markdown.encode("utf-8")).hexdigest(),
            ]
    Path(args.out).write_text(json.dumps({"version": chromerag.__version__, "rows": rows}), encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wcxb-root", default=str(ROOT / "data" / "wcxb"))
    ap.add_argument("--base-src", help="src/ folder to compare with (default: the tag)")
    ap.add_argument("--jobs", type=int, default=max(1, min(10, (os.cpu_count() or 2) - 4)))
    ap.add_argument("--out", required=True)
    ap.add_argument("--worker", help=argparse.SUPPRESS)
    ap.add_argument("--part", type=int, nargs=2, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.worker:
        return worker(args)

    parts = max(1, args.jobs // 2)
    with tempfile.TemporaryDirectory(prefix="compare-") as tmp:
        base = Path(args.base_src).resolve() if args.base_src else Path(tmp) / "src"
        if not args.base_src:
            tar = Path(tmp) / "old.tar"
            subprocess.run(["git", "-C", str(ROOT), "archive", "-o", str(tar), TAG, "src"], check=True)
            subprocess.run(["tar", "-xf", str(tar), "-C", tmp], check=True)

        def run(job: tuple[str, Path, int]) -> dict:
            label, src, part = job
            out = Path(tmp) / f"{label}-{part}.json"
            cmd = [sys.executable, "-W", "ignore", __file__, "--worker", str(src), "--part", str(part), str(parts),
                   "--wcxb-root", args.wcxb_root, "--out", str(out)]
            subprocess.run(cmd, env={**os.environ, "PYTHONPATH": str(src)}, check=True)
            return json.loads(out.read_text(encoding="utf-8"))

        jobs = [(label, src, i) for label, src in (("old", base), ("new", ROOT / "src")) for i in range(parts)]
        with ThreadPoolExecutor(args.jobs) as pool:
            reports = list(pool.map(run, jobs))
    old = {k: v for r in reports[:parts] for k, v in r["rows"].items()}
    new = {k: v for r in reports[parts:] for k, v in r["rows"].items()}
    if set(old) != set(new):
        raise SystemExit("the two versions did not process the same pages")

    splits = {}
    for split in SPLITS:
        keys = sorted(k for k in old if k.startswith(split + "/"))
        splits[split] = {
            "pages": len(keys),
            "thin_old": sum(old[k][0] for k in keys),
            "thin_new": sum(new[k][0] for k in keys),
            "thin_or_shell_flag_changed": [k.split("/")[1] for k in keys if old[k][:2] != new[k][:2]],
            "markdown_changed": [k.split("/")[1] for k in keys if old[k][2] != new[k][2]],
        }
    result = {
        "check": "Thin-page flag and Markdown, page by page (library call with URL, balanced default)",
        "script": "scripts/page_compare_019.py",
        "old": f"{'custom src' if args.base_src else TAG} ({reports[0]['version']})",
        "new": f"working tree ({reports[parts]['version']})",
        "splits": splits,
    }
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(splits, indent=1))
    test = splits["test"]
    return 1 if test["thin_or_shell_flag_changed"] or test["markdown_changed"] or test["pages"] != 511 else 0


if __name__ == "__main__":
    raise SystemExit(main())
