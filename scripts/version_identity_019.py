"""Release gate for 0.1.9: Markdown of tag v0.1.8 and of the working tree compared byte for byte.

Same pages, commands and hashes as poc/version_identity.py, whose worker is reused: `chromerag extract` on the 511 WCXB
test pages and the 75 human-set pages, and `chromerag batch` (no site model) on the WCXB pages. Each version runs in
its own processes on its own src/ (the tag is unpacked with `git archive`). Pages are independent without a site
model, so they are split into shards that run at the same time (`--jobs` processes in total). Only hashes and counts
are written: no HTML and no Markdown. Exit code 1 when any page differs.

    python scripts/version_identity_019.py --wcxb-root data/wcxb --human-bundle path/to/bundle_full.json \\
        --out evaluations/2026-12-release-0.1.9/version_identity.json

`--src PATH` (repeatable) also compares other source trees, for example an experiment.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "poc"), str(ROOT)]

import version_identity as vi  # noqa: E402

TAG = "v0.1.8"
RUNS = ("extract_wcxb", "extract_human", "batch_default")
SHARDS = 5


def _git(*argv: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *argv], check=True, capture_output=True, text=True).stdout.strip()


def _src_digest(src: Path) -> str:
    """Hash of the package sources, so the record names the exact code even before it is committed."""
    files = sorted(p for p in (src / "chromerag").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    lines = "".join(f"{p.relative_to(src)}\t{hashlib.sha256(p.read_bytes()).hexdigest()}\n" for p in files)
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def _shard(pages: Path, scratch: Path) -> list[Path]:
    """Spread the page files over SHARDS folders with the same wcxb/ and human/ layout."""
    shards = [scratch / f"shard{i}" for i in range(SHARDS)]
    for name in ("wcxb", "human"):
        for shard in shards:
            (shard / name).mkdir(parents=True)
        for i, html in enumerate(sorted((pages / name).glob("*.html"))):
            target = shards[i % SHARDS] / name
            for path in (html, html.with_name(f"{html.stem}.meta.json")):
                if path.exists():
                    path.rename(target / path.name)
    return shards


def _run_tree(pool: ThreadPoolExecutor, label: str, src: Path, shards: list[Path], scratch: Path) -> list[Future]:
    return [pool.submit(vi.run_version, f"{label}-{i}", src, s, scratch, ["default"]) for i, s in enumerate(shards)]


def _merge(reports: list[dict]) -> dict:
    merged = {"version": reports[0]["version"], "runs": {run: {"hashes": {}} for run in RUNS}}
    for report in reports:
        for run in RUNS:
            merged["runs"][run]["hashes"] |= report["runs"][run]["hashes"]
    return merged


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wcxb-root", default=str(ROOT / "data" / "wcxb"))
    ap.add_argument("--human-bundle", required=True)
    ap.add_argument("--src", action="append", default=[], help="another src/ folder to compare with the tag")
    ap.add_argument("--jobs", type=int, default=max(1, min(10, (os.cpu_count() or 2) - 4)))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with tempfile.TemporaryDirectory(prefix="identity-") as tmp:
        scratch = Path(tmp).resolve()
        pages = scratch / "pages"
        info = vi.write_pages(args, pages)
        old = scratch / "old"
        old.mkdir()
        archive = scratch / "old.tar"
        _git("archive", "-o", str(archive), TAG, "src")
        subprocess.run(["tar", "-xf", str(archive), "-C", str(old)], check=True)
        trees = {TAG: old / "src", "current": ROOT / "src"}
        trees |= {f"extra{i}": Path(p).resolve() for i, p in enumerate(args.src)}
        digests = {label: _src_digest(src) for label, src in trees.items()}
        shards = _shard(pages, scratch)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            jobs = {label: _run_tree(pool, label, src, shards, scratch) for label, src in trees.items()}
            reports = {label: _merge([job.result() for job in parts]) for label, parts in jobs.items()}

    comparisons = {}
    for label in trees:
        if label == TAG:
            continue
        for run in RUNS:
            pair = vi.compare(reports[TAG], reports[label], run, run)
            if run == "extract_human":
                pair["differing_ids"] = len(pair["differing_ids"])  # blinded item ids are not listed
                pair["only_in_a"], pair["only_in_b"] = len(pair["only_in_a"]), len(pair["only_in_b"])
            comparisons[f"{run}: {TAG} vs {label}"] = pair
    result = {
        "check": f"Output identity, working tree (0.1.9) against {TAG} (Markdown from the command line, byte for byte)",
        "script": "scripts/version_identity_019.py",
        "commit": _git("rev-parse", "HEAD"),
        "src_uncommitted_changes": bool(_git("status", "--porcelain", "src")),
        "src_sha256": digests,
        "python": sys.version.split()[0],
        "versions": {label: r["version"] for label, r in reports.items()},
        "pages": info,
        "comparisons": comparisons,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    failed = 0
    for name, pair in comparisons.items():
        expected = info["human_set_pages"] if name.startswith("extract_human") else info["wcxb_test_pages"]
        bad = pair["differ"] or pair["pages_compared"] != expected
        failed += bool(bad)
        print(f"{name:40s} compared {pair['pages_compared']} identical {pair['identical']} differ {pair['differ']}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
