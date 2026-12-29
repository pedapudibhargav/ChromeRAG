"""ChromeRAG on the 51 WCXB test forum pages, by forum platform, from per-page rows that are already published.

Computed after the fact; nothing is extracted or scored again. Rows (ChromeRAG 0.1.5 balanced, front matter removed):

  results/round2_checks/trafilatura_comments_wcxb.json   ChromeRAG and Trafilatura 2.2.0 with comments on
  results/revision_rows/p03_extra_rows.json              ChromeRAG and rs-trafilatura 0.1.1
  results/posthoc_round2/round2_posthoc.json             platform of each page, from the project's own detector

Intervals: paired difference per page, sites (registrable domains) resampled with replacement, SEED and DRAWS below,
2.5 and 97.5 percentiles (poc/revision_rows.py). A group with fewer than MIN_SITES sites gets no interval. The script
stops when its overall F1 difference, interval included, is not the one already published with the rows.

    python scripts/forum_comparison.py --out-dir evaluations/2026-12-release-0.1.9
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from poc.revision_rows import site_boot  # noqa: E402

RESULTS = "evaluations/2026-11-final/results/"
SRC_COMMENTS = RESULTS + "round2_checks/trafilatura_comments_wcxb.json"
SRC_RS = RESULTS + "revision_rows/p03_extra_rows.json"
SRC_PLATFORM = RESULTS + "posthoc_round2/round2_posthoc.json"
SEED, DRAWS = 0, 5000  # fixed inside poc.revision_rows.site_boot
MIN_SITES = 5
CR, TR, RS = "chromerag_balanced", "trafilatura_comments", "rs_trafilatura"
METRICS = {"f1": "F1", "r": "recall", "p": "precision"}
LIMITS = [
    "Computed after the fact (post hoc) from saved per-page scores of the 0.1.5 evaluation; no new scoring.",
    "The WCXB test split was consulted while ChromeRAG was developed, so this is not clean held-out evidence.",
    "Platforms come from the project's own detector, whose rule was reordered after a first look (SUPPLEMENT.md, Table S4).",
    "On the one Discourse page both tools return nothing useful (F1 0.000), so its difference of zero says nothing.",
    "Most platforms have one to three pages: read those rows as single cases, not as results about the platform.",
]


def _load(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def compare(rows: list[dict], a: str, b: str, metrics: tuple[str, ...] = ("f1",)) -> dict:
    sites = [r["site"] for r in rows]
    out: dict = {"n_pages": len(rows), "n_sites": len(set(sites))}
    for m in metrics:
        boot = site_boot([r[a][m] - r[b][m] for r in rows], sites)
        out[METRICS[m]] = {
            a: round(sum(r[a][m] for r in rows) / len(rows), 4),
            b: round(sum(r[b][m] for r in rows) / len(rows), 4),
            "difference": round(boot["mean"], 4),
            "ci95": [round(x, 4) for x in boot["ci95"]] if out["n_sites"] >= MIN_SITES else None,
        }
    return out


def _signed(x: float) -> str:
    return f"{x:+.3f}".replace("-", "−")


def _interval(cell: dict) -> str:
    return "[" + ", ".join(_signed(x) for x in cell["ci95"]) + "]" if cell["ci95"] else "none (under 5 sites)"


def _markdown(result: dict) -> str:
    lines = ["# WCXB forum pages by platform (51 test pages)", "", "Made by `scripts/forum_comparison.py`; do not edit.", ""]
    lines += [f"- {x}" for x in result["limits"]]
    lines += [
        f"- Word-level scores. Intervals: 95%, sites resampled, {DRAWS:,} draws, seed {SEED}; none below {MIN_SITES} sites.",
        "",
        "## All 51 pages",
        "",
        "| Metric | ChromeRAG 0.1.5 | Other tool | Difference | 95% interval |",
        "|---|---:|---:|---:|---|",
    ]
    for key, tool, label in (
        ("against_trafilatura_comments", TR, "Trafilatura 2.2.0, comments on"),
        ("against_rs_trafilatura", RS, "rs-trafilatura 0.1.1"),
    ):
        for metric in METRICS.values():
            c = result[key][metric]
            lines.append(
                f"| {metric} against {label} | {c[CR]:.3f} | {c[tool]:.3f} | {_signed(c['difference'])} | {_interval(c)} |"
            )
    header = [
        "| Pages, sites | ChromeRAG F1 | Trafilatura F1 | Difference | 95% interval |",
        "---|---:|---:|---:|---:|---|",
    ]
    for title, key, first in (
        ("Platforms, against Trafilatura with comments on", "by_platform", "Platform"),
        ("Platform seen in training or not", "by_training_status", "Group"),
    ):
        lines += ["", f"## {title}", "", f"| {first} {header[0]}", f"|{header[1]}"]
        for name, row in result[key].items():
            c = row["F1"]
            lines.append(
                f"| {name} | {row['n_pages']}, {row['n_sites']} | {c[CR]:.3f} | {c[TR]:.3f} | "
                f"{_signed(c['difference'])} | {_interval(c)} |"
            )
    lines += ["", "ChromeRAG scores lower on: " + ", ".join(result["platforms_where_chromerag_loses"]) + "."]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    comments = _load(SRC_COMMENTS)
    rows = [r for r in comments["rows"] if r["type"] == "forum"]
    rows_rs = [r for r in _load(SRC_RS)["rows"] if r["type"] == "forum"]
    pages = {p["id"]: p for p in _load(SRC_PLATFORM)["wcxb_forum_platforms"]["pages"]}
    if not ({r["id"] for r in rows} == {r["id"] for r in rows_rs} == set(pages)):
        raise SystemExit("the three sources do not list the same forum pages")
    if any(abs(a[CR][m] - b[CR][m]) > 1e-6 for a, b in zip(rows, rows_rs) for m in METRICS):
        raise SystemExit("the two sources disagree on ChromeRAG's scores")

    overall = compare(rows, CR, TR, tuple(METRICS))
    published = comments["per_type"]["forum"]["paired"]["balanced_stripped_minus_trafilatura_comments"]["f1"]
    here = [overall["F1"]["difference"], *overall["F1"]["ci95"]]
    if any(abs(x - y) > 1e-4 for x, y in zip(here, [published["mean"], *published["ci95"]])):
        raise SystemExit(f"overall F1 difference {here} is not the published {published}")

    def grouped(field: str) -> dict:
        groups: dict[str, list[dict]] = {}
        for r in rows:
            groups.setdefault(pages[r["id"]][field], []).append(r)
        return {k: compare(v, CR, TR) for k, v in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))}

    by_platform = grouped("platform")
    result = {
        "check": "ChromeRAG 0.1.5 balanced (front matter removed) on the 51 forum pages of the WCXB test split",
        "script": "scripts/forum_comparison.py",
        "sources": [SRC_COMMENTS, SRC_RS, SRC_PLATFORM],
        "limits": LIMITS,
        "bootstrap": {"unit": "site (registrable domain)", "draws": DRAWS, "seed": SEED, "min_sites_for_interval": MIN_SITES},
        "against_trafilatura_comments": overall,
        "against_rs_trafilatura": compare(rows_rs, CR, RS, tuple(METRICS)),
        "by_platform": by_platform,
        "platforms_where_chromerag_loses": [k for k, v in by_platform.items() if v["F1"]["difference"] < 0],
        "by_training_status": grouped("status"),
    }
    out = Path(args.out_dir)
    (out / "forum_comparison.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    (out / "FORUMS.md").write_text(_markdown(result), encoding="utf-8")
    print((out / "FORUMS.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
