"""Collect the numbers the site shows from the saved evaluation files (site/src/data/results.json).

No tool is run here. Means come from the saved per-page rows; intervals use the evaluation's own function
(poc.revision_rows.site_boot: paired difference per page, sites resampled, 5,000 draws, seed 0). The script stops
if a value it recomputes differs from the published one.

    PYTHONPATH=src:. python site/scripts/build_results.py
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from poc.revision_rows import site_boot

ROOT = Path(__file__).resolve().parents[2]
RESULTS = "evaluations/2026-11-final/results"
P03 = f"{RESULTS}/revision_rows/p03_extra_rows.json"
COMMENTS = f"{RESULTS}/round2_checks/trafilatura_comments_wcxb.json"
SPEED = f"{RESULTS}/revision_rows/speed.json"
CHUNKS = "evaluations/2026-12-release-0.1.9/chunk_sizes.json"
FORUMS = "evaluations/2026-12-release-0.1.9/forum_comparison.json"
PLATFORMS = f"{RESULTS}/posthoc_round2/round2_posthoc.json"
CRAG = f"{RESULTS}/answer_test_locked_planned/crag_split1.json"
SPLIT = "evaluations/2026-10-v0.1.3/strict_split_manifest.json"
SIZE = "evaluations/2026-12-release-0.1.8/output_size.json"
OUT = ROOT / "site" / "src" / "data" / "results.json"
PAGES_OUT = ROOT / "site" / "src" / "data" / "pages.json"

TYPES = ("forum", "documentation", "article", "service", "listing", "product", "collection")
TOOLS = {
    "chromerag": ("chromerag_balanced", "ChromeRAG 0.1.5"),
    "rs_trafilatura": ("rs_trafilatura", "rs-trafilatura 0.1.1"),
    "trafilatura": ("trafilatura", "Trafilatura 2.2.0"),
    "trafilatura_comments": ("trafilatura_comments", "Trafilatura 2.2.0, comments on"),
    "readability": ("readability", "Readability 0.9"),
    "boilerpy3": ("boilerpy3_default", "BoilerPy3 1.0.7"),
    "justext": ("justext", "jusText 3.0.2"),
    "markitdown": ("markitdown", "MarkItDown 0.1.7"),
}
RIVALS = [key for key in TOOLS if key != "chromerag"]


def load(path: str) -> dict:
    if not (ROOT / path).exists():
        raise SystemExit(f"{path} is missing. The 0.1.9 release checks must be in this checkout.")
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def mean(rows: list[dict], tool: str, key: str) -> float:
    return round(statistics.fmean(r[tool][key] for r in rows), 6)


def diff(rows: list[dict], rival: str, key: str) -> dict:
    d = site_boot([r["chromerag"][key] - r[rival][key] for r in rows], [r["site"] for r in rows])
    return {"mean": round(d["mean"], 6), "low": round(d["ci95"][0], 6), "high": round(d["ci95"][1], 6)}


def check(name: str, got: float, want: float, tolerance: float = 0.0006) -> None:
    if abs(got - want) > tolerance:
        raise SystemExit(f"{name}: recomputed {got}, published {want}")


def main() -> None:
    p03, comments = load(P03), load(COMMENTS)
    with_comments = {r["id"]: r for r in comments["rows"]}
    rows = []
    for r in p03["rows"]:
        source = {**r, "trafilatura_comments": with_comments[r["id"]]["trafilatura_comments"]}
        rows.append({"id": r["id"], "type": r["type"], "site": r["site"], **{k: source[c] for k, (c, _) in TOOLS.items()}})

    groups = []
    for kind in ("all", *TYPES):
        subset = rows if kind == "all" else [r for r in rows if r["type"] == kind]
        groups.append(
            {
                "type": kind,
                "pages": len(subset),
                "sites": len({r["site"] for r in subset}),
                "scores": {
                    k: {m: mean(subset, k, m) for m in ("f1", "p", "r", "with", "without")} for k in TOOLS
                },
                "f1Diff": {k: diff(subset, k, "f1") for k in RIVALS},
            }
        )
    by_type = {g["type"]: g for g in groups}
    forum_rows = [r for r in rows if r["type"] == "forum"]

    # Published values, as printed in README.md and SUPPLEMENT.md Tables S3, S4 and S10.
    check("F1 all", by_type["all"]["scores"]["chromerag"]["f1"], 0.8839)
    check("F1 Trafilatura", by_type["all"]["scores"]["trafilatura"]["f1"], 0.8596)
    for name, got, want in (
        ("all, comments off", by_type["all"]["f1Diff"]["trafilatura"], (0.0243, 0.0075, 0.0422)),
        ("all, comments on", by_type["all"]["f1Diff"]["trafilatura_comments"], (0.0267, 0.0109, 0.0431)),
        ("forum, comments on", by_type["forum"]["f1Diff"]["trafilatura_comments"], (0.1029, 0.0530, 0.1647)),
        ("article, comments off", by_type["article"]["f1Diff"]["trafilatura"], (-0.012, -0.024, -0.001)),
    ):
        for key, value in zip(("mean", "low", "high"), want, strict=True):
            check(f"{name} {key}", got[key], value)
    rs = p03["all_511"]["paired"]["rs_trafilatura_minus_chromerag_balanced"]["f1"]
    check("rs-trafilatura", -by_type["all"]["f1Diff"]["rs_trafilatura"]["mean"], rs["mean"])

    forums = load(FORUMS)
    for rival, key in (("trafilatura_comments", "against_trafilatura_comments"), ("rs_trafilatura", "against_rs_trafilatura")):
        want = forums[key]["F1"]
        got = by_type["forum"]["f1Diff"][rival]
        for name, value in zip(("mean", "low", "high"), (want["difference"], *want["ci95"]), strict=True):
            check(f"forum, {rival} {name}", got[name], value)

    saved = forums["against_rs_trafilatura"]["precision"]
    rs_precision = diff(forum_rows, "rs_trafilatura", "p")
    for name, value in zip(("mean", "low", "high"), (saved["difference"], *saved["ci95"]), strict=True):
        check(f"forum precision, rs_trafilatura {name}", rs_precision[name], value)

    platforms = comments["forum_platform_groups"]["published_rule"]

    def platform(key: str) -> dict:
        g = platforms[key]
        d = g["balanced_minus_trafilatura_comments_f1"]
        return {
            "pages": g["n_pages"],
            "sites": g["n_sites"],
            "chromerag": round(g["mean_f1"]["chromerag_balanced"], 6),
            "trafilatura_comments": round(g["mean_f1"]["trafilatura_comments"], 6),
            "diff": {"mean": round(d["mean"], 6), "low": round(d["ci95"][0], 6), "high": round(d["ci95"][1], 6)},
        }

    saved_platforms = load(PLATFORMS)["wcxb_forum_platforms"]
    trained_on = saved_platforms["strict_training_forum_pages_by_platform"]
    platform_of = {p["id"]: p["platform"] for p in saved_platforms["pages"]}
    by_platform = []
    for name, saved in forums["by_platform"].items():
        subset = [r for r in forum_rows if platform_of[r["id"]] == name]
        f1 = saved["F1"]
        check(f"pages on {name}", len(subset), saved["n_pages"])
        check(f"ChromeRAG on {name}", mean(subset, "chromerag", "f1"), f1["chromerag_balanced"])
        check(f"Trafilatura on {name}", mean(subset, "trafilatura_comments", "f1"), f1["trafilatura_comments"])
        by_platform.append(
            {
                "platform": name,
                "pages": saved["n_pages"],
                "sites": saved["n_sites"],
                "trainingPages": trained_on.get(name, 0),
                "chromerag": f1["chromerag_balanced"],
                "trafilatura_comments": f1["trafilatura_comments"],
                "difference": f1["difference"],
                "interval": f1["ci95"],
            }
        )
    check("pages by platform", sum(p["pages"] for p in by_platform), len(forum_rows))

    def as_printed(node: dict) -> dict:
        """ChromeRAG with its metadata block, against Trafilatura with comments on."""
        d = node["paired"]["balanced_raw_minus_trafilatura_comments"]["f1"]
        return {
            "f1": round(node["summary"]["chromerag_balanced_raw"]["f1"], 6),
            "diff": {"mean": round(d["mean"], 6), "low": round(d["ci95"][0], 6), "high": round(d["ci95"][1], 6)},
        }

    crag = load(CRAG)
    answers = {
        "questions": crag["n_scored"],
        "tools": {
            k: {
                "accurate": v["accurate"],
                "missing": v["missing"],
                "incorrect": v["incorrect"],
                "score": round(v["crag_score"], 3),
                "tokensPerPage": round(v["mean_words_indexed_per_page"]),
                "emptyPages": v["n_pages_empty"],
            }
            for k, v in crag["tools"].items()
        },
        "diffs": {
            d["comparison"]: {"mean": d["mean_diff"], "low": d["ci95"][0], "high": d["ci95"][1]}
            for d in crag["paired_bootstrap_crag"]
        },
    }

    size, speed, chunks = load(SIZE), load(SPEED), load(CHUNKS)
    data = {
        "made_by": "site/scripts/build_results.py",
        "sources": {"scores": P03, "comments": COMMENTS, "speed": SPEED, "size": SIZE, "chunks": CHUNKS, "forums": FORUMS, "platforms": PLATFORMS, "answers": CRAG},
        "tools": {k: label for k, (_, label) in TOOLS.items()},
        "groups": groups,
        "forumRecallDiff": diff(forum_rows, "trafilatura_comments", "r"),
        "forumPrecisionDiffRs": rs_precision,
        "forumPlatforms": {"seen": platform("seen_in_training_forum_pages"), "unseen": platform("not_seen_in_training")},
        "requiredTextDiff": {
            k: round(v, 6) if isinstance(v, float) else v
            for k, v in (
                ("mean", p03["all_511"]["paired"]["rs_trafilatura_minus_chromerag_balanced"]["with"]["mean"]),
                ("low", p03["all_511"]["paired"]["rs_trafilatura_minus_chromerag_balanced"]["with"]["ci95"][0]),
                ("high", p03["all_511"]["paired"]["rs_trafilatura_minus_chromerag_balanced"]["with"]["ci95"][1]),
            )
        },
        "tokensPerPage": {
            k: round(v["tokens_estimate"] / size["pages"]) for k, v in size["totals"].items()
        },
        "tokensChange": {
            "vsMarkitdown": round(size["totals"]["chromerag"]["characters"] / size["totals"]["markitdown"]["characters"] - 1, 6),
            "vsTrafilatura": round(size["totals"]["chromerag"]["characters"] / size["totals"]["trafilatura"]["characters"] - 1, 6),
        },
        "forumByPlatform": by_platform,
        "asPrinted": {"all": as_printed(comments), "forum": as_printed(comments["per_type"]["forum"])},
        "answers": answers,
        "trainingCounts": load(SPLIT)["counts"],
        "speed": {
            k: {"median": round(v["median_ms"], 1), "mean": round(v["mean_ms"], 1), "p90": round(v["p90_ms"], 1)} for k, v in speed["tools"].items()
        },
        "speedMachine": speed["machine"],
        "chunkSizes": {k: chunks[k] for k in ("chunks", "chunks_over_180_words", "max_words")},
    }
    OUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")

    # One compact row per page for the page explorer: id, type, site, then word F1 per tool.
    order = list(TOOLS)
    compact = [[r["id"], r["type"], r["site"], *(round(r[k]["f1"], 3) for k in order)] for r in rows]
    PAGES_OUT.write_text(
        json.dumps({"columns": ["id", "type", "site", *order], "rows": compact}, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT.relative_to(ROOT)} and {PAGES_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
