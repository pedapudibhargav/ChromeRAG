"""Check 3 of the second review round (evaluations/2026-11-final/PROTOCOL.md): output identity across versions.

Markdown written by the command line of tags v0.1.5 and v0.1.6 and of the working tree (0.1.7) is compared byte for
byte on the same pages:

  extract_wcxb      `chromerag extract <page> --url <url>` (balanced, the default) on the 511 WCXB test pages
  extract_human     `chromerag extract <page>` on the 75 human-set pages (sanitized rater copies; no URL is stored with them)
  batch_no_model    `chromerag batch` without a site model on the WCXB test pages: `--no-learn` for 0.1.5 / 0.1.6,
                    the default for 0.1.7
  batch_default     the default `chromerag batch` of each version (0.1.5 / 0.1.6 learn a site model first, 0.1.7
                    does not): how many pages' Markdown the default change alters

Extra rows for 0.1.7: `batch --no-learn` (deprecated no-op) against its default, and `batch --learn` against the old
default.

Each version runs in its own process with PYTHONPATH set to its src/; the tags are checked out with `git worktree add`
into --scratch and removed afterwards. Pages and outputs stay in --scratch; only hashes and counts are written to --out
(no HTML, no Markdown).

    python poc/version_identity.py --wcxb-root ../../data/wcxb \\
        --human-bundle ../../private/softwarex/revision-1/raters/author_only_final/bundle_full.json \\
        --scratch /tmp/identity --out evaluations/2026-11-final/results/round2_checks/version_identity.json
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAGS = ("v0.1.5", "v0.1.6")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ----------------------------------------------------------------------------- worker (one per version)


def _hash_dir_outputs(out: Path, pattern: str) -> dict[str, str]:
    hashes = {}
    for path in sorted(out.glob(pattern)):
        key = path.parent.name if path.name == "chromerag.md" else path.stem
        hashes[key] = _sha(path.read_bytes())
    return hashes


def run_worker(args: argparse.Namespace) -> int:
    import chromerag
    from chromerag.cli import main

    src = Path(args.src).resolve()
    loaded = Path(chromerag.__file__).resolve()
    if src not in loaded.parents:
        raise SystemExit(f"chromerag imported from {loaded}, expected under {src}")

    pages = Path(args.pages)
    work = Path(args.work)
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    report: dict = {"version": chromerag.__version__, "src": str(src), "runs": {}}
    sink = io.StringIO()

    def call(argv: list[str]) -> int:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            return int(main(argv))

    for name in ("wcxb", "human"):
        folder = pages / name
        if not folder.is_dir():
            continue
        out = work / f"extract_{name}"
        out.mkdir()
        t0 = time.perf_counter()
        for html in sorted(folder.glob("*.html")):
            meta = folder / f"{html.stem}.meta.json"
            url = json.loads(meta.read_text(encoding="utf-8")).get("url") if meta.exists() else None
            argv = ["extract", str(html), "-o", str(out / f"{html.stem}.md")]
            if url:
                argv += ["--url", url]
            if call(argv) != 0:
                raise SystemExit(f"extract failed on {html.name}")
        report["runs"][f"extract_{name}"] = {
            "hashes": _hash_dir_outputs(out, "*.md"),
            "seconds": round(time.perf_counter() - t0, 1),
        }

    for mode in args.batch_modes:
        flags = [] if mode == "default" else [f"--{mode}"]
        out = work / f"batch_{mode}"
        t0 = time.perf_counter()
        rc = call(["batch", str(pages / "wcxb"), "-o", str(out), *flags])
        summary = json.loads((out / "batch_summary.json").read_text(encoding="utf-8"))
        report["runs"][f"batch_{mode}"] = {
            "flags": flags,
            "exit_code": rc,
            "hashes": _hash_dir_outputs(out, "*/chromerag.md"),
            "pages_with_site_model": sum(1 for row in summary if row.get("stce_applied")),
            "pages_with_stce_removal": sum(1 for row in summary if row.get("stce_removed")),
            "errors": sum(1 for row in summary if row.get("error")),
            "seconds": round(time.perf_counter() - t0, 1),
        }

    Path(args.report).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0


# ----------------------------------------------------------------------------- driver


def write_pages(args: argparse.Namespace, pages: Path) -> dict:
    sys.path.insert(0, str(ROOT))
    from poc.wcxb import load_split

    shutil.rmtree(pages, ignore_errors=True)
    (pages / "wcxb").mkdir(parents=True)
    wcxb = load_split("test", root=args.wcxb_root)
    for page in wcxb:
        (pages / "wcxb" / f"{page.id}.html").write_text(page.html, encoding="utf-8")
        meta = {"id": page.id, "url": page.url}
        (pages / "wcxb" / f"{page.id}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    info = {"wcxb_test_pages": len(wcxb)}

    if args.human_bundle:
        (pages / "human").mkdir()
        items = json.loads(Path(args.human_bundle).read_text(encoding="utf-8"))["items"]
        seen: set[str] = set()
        for item in items:  # the bundle repeats 5 pages as consistency items; keep each page once
            digest = _sha(item["page_html"].encode("utf-8"))
            if digest in seen:
                continue
            seen.add(digest)
            (pages / "human" / f"{item['item_id']}.html").write_text(item["page_html"], encoding="utf-8")
        info |= {"human_bundle_items": len(items), "human_set_pages": len(seen)}
    return info


def run_version(label: str, src: Path, pages: Path, scratch: Path, modes: list[str]) -> dict:
    report = scratch / f"report_{label}.json"
    env = {**os.environ, "PYTHONPATH": str(src)}
    cmd = [
        sys.executable, str(Path(__file__).resolve()), "--worker",
        "--src", str(src), "--pages", str(pages), "--work", str(scratch / f"out_{label}"),
        "--report", str(report), "--batch-modes", *modes,
    ]
    subprocess.run(cmd, env=env, cwd=scratch, check=True)
    return json.loads(report.read_text(encoding="utf-8"))


def _digest(hashes: dict[str, str]) -> str:
    return _sha("".join(f"{k}\t{v}\n" for k, v in sorted(hashes.items())).encode("utf-8"))


def compare(a: dict, b: dict, run_a: str, run_b: str) -> dict:
    ha, hb = a["runs"][run_a]["hashes"], b["runs"][run_b]["hashes"]
    common = sorted(set(ha) & set(hb))
    differ = [k for k in common if ha[k] != hb[k]]
    return {
        "a": f"{a['version']} {run_a}",
        "b": f"{b['version']} {run_b}",
        "pages_a": len(ha),
        "pages_b": len(hb),
        "pages_compared": len(common),
        "identical": len(common) - len(differ),
        "differ": len(differ),
        "only_in_a": sorted(set(ha) - set(hb)),
        "only_in_b": sorted(set(hb) - set(ha)),
        "differing_ids": differ,
        "digest_a": _digest(ha),
        "digest_b": _digest(hb),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--src", help=argparse.SUPPRESS)
    ap.add_argument("--pages", help=argparse.SUPPRESS)
    ap.add_argument("--work", help=argparse.SUPPRESS)
    ap.add_argument("--report", help=argparse.SUPPRESS)
    ap.add_argument("--batch-modes", nargs="*", default=[], help=argparse.SUPPRESS)
    ap.add_argument("--wcxb-root", default=str(ROOT / "data" / "wcxb"))
    ap.add_argument("--human-bundle", help="bundle_full.json of the human rating set (key items[].page_html)")
    ap.add_argument("--scratch", help="temporary folder for checkouts, pages and outputs (deleted at the end)")
    ap.add_argument("--keep-scratch", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "evaluations/2026-11-final/results/round2_checks/version_identity.json"))
    args = ap.parse_args(argv)
    if args.worker:
        return run_worker(args)
    if not args.scratch:
        ap.error("--scratch is required")

    scratch = Path(args.scratch).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    pages = scratch / "pages"
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    dirty = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--porcelain", "src"], capture_output=True, text=True, check=True
    ).stdout.strip()
    info = write_pages(args, pages)

    reports: dict[str, dict] = {}
    checkouts: list[Path] = []
    try:
        for tag in TAGS:
            wt = scratch / f"wt-{tag}"
            subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "--detach", str(wt), tag],
                           check=True, capture_output=True)
            checkouts.append(wt)
            reports[tag] = run_version(tag, wt / "src", pages, scratch, ["no-learn", "default"])
        reports["current"] = run_version("current", ROOT / "src", pages, scratch, ["default", "no-learn", "learn"])
    finally:
        for wt in checkouts:
            subprocess.run(["git", "-C", str(ROOT), "worktree", "remove", "--force", str(wt)], check=False)
        if not args.keep_scratch:
            shutil.rmtree(scratch, ignore_errors=True)

    v5, v6, cur = reports["v0.1.5"], reports["v0.1.6"], reports["current"]
    comparisons = {
        "extract_wcxb": {
            "0.1.5_vs_0.1.6": compare(v5, v6, "extract_wcxb", "extract_wcxb"),
            "0.1.6_vs_current": compare(v6, cur, "extract_wcxb", "extract_wcxb"),
            "0.1.5_vs_current": compare(v5, cur, "extract_wcxb", "extract_wcxb"),
        },
        "batch_no_model_wcxb": {
            "0.1.5_vs_0.1.6": compare(v5, v6, "batch_no-learn", "batch_no-learn"),
            "0.1.6_vs_current": compare(v6, cur, "batch_no-learn", "batch_default"),
            "0.1.5_vs_current": compare(v5, cur, "batch_no-learn", "batch_default"),
        },
        "batch_default_change_wcxb": {
            "0.1.5_default_vs_current_default": compare(v5, cur, "batch_default", "batch_default"),
            "0.1.6_default_vs_current_default": compare(v6, cur, "batch_default", "batch_default"),
        },
        "current_flags_wcxb": {
            "current_no-learn_vs_current_default": compare(cur, cur, "batch_no-learn", "batch_default"),
            "0.1.6_default_vs_current_learn": compare(v6, cur, "batch_default", "batch_learn"),
            "current_extract_vs_current_batch_default": compare(cur, cur, "extract_wcxb", "batch_default"),
        },
    }
    if "extract_human" in cur["runs"]:
        comparisons["extract_human"] = {
            "0.1.5_vs_0.1.6": compare(v5, v6, "extract_human", "extract_human"),
            "0.1.6_vs_current": compare(v6, cur, "extract_human", "extract_human"),
            "0.1.5_vs_current": compare(v5, cur, "extract_human", "extract_human"),
        }
        for pair in comparisons["extract_human"].values():
            pair["differing_ids"] = len(pair["differing_ids"])  # blinded item ids are not listed

    batch_stats = {
        f"{label} {run}": {k: r["runs"][run][k] for k in
                           ("flags", "exit_code", "pages_with_site_model", "pages_with_stce_removal", "errors")}
        for label, r in reports.items() for run in r["runs"] if run.startswith("batch_")
    }
    result = {
        "check": "Check 3, output identity across versions (PROTOCOL.md, amendment of 2026-12-07)",
        "script": "poc/version_identity.py",
        "current_commit": head.stdout.strip(),
        "current_src_uncommitted_changes": bool(dirty),
        "versions": {label: r["version"] for label, r in reports.items()},
        "inputs": info | {
            "wcxb_extract": "chromerag extract <page>.html -o <page>.md --url <url> (balanced default)",
            "human_extract": "chromerag extract <page>.html -o <page>.md (no URL stored with the human set)",
            "batch": "chromerag batch <511 WCXB test pages> -o <dir> [flags]; Markdown read from <dir>/<id>/chromerag.md",
            "hash": "sha256 of the Markdown file bytes; digest = sha256 over sorted 'id<TAB>hash' lines",
        },
        "batch_runs": batch_stats,
        "comparisons": comparisons,
        "seconds": {label: {run: r["runs"][run]["seconds"] for run in r["runs"]} for label, r in reports.items()},
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for group, pairs in comparisons.items():
        for name, c in pairs.items():
            print(f"{group:28s} {name:42s} compared={c['pages_compared']:4d} identical={c['identical']:4d} differ={c['differ']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
