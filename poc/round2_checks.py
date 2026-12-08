"""Second review round, checks 1 and 2 of the amendment of 2026-12-07 (evaluations/2026-11-final/PROTOCOL.md).

Check 1, Trafilatura with comments. Trafilatura 2.2.0 with the arguments of ``poc.revision_rows._trafilatura(meta=False)``
(the reported row: Markdown, tables, no links, no metadata, url given) except ``include_comments=True``.

  trafilatura-wcxb   511 WCXB test pages. The reported configuration is extracted in the same pass through the
                     reported function itself; its F1 must be 0.8596 and match the saved P07 rows page by page,
                     otherwise nothing is written. Scorer, paired site bootstrap (444 sites, 5,000 draws, numpy
                     default_rng(0)) and row layout from ``poc.revision_rows``. ChromeRAG 0.1.5 balanced (front matter
                     stripped, and raw) is read from the saved P07 rows; it is not run again. Forum platform groups:
                     page-to-platform assignment of results/posthoc_round2/round2_posthoc.json (not re-derived), under
                     the published rule and the first version of the rule (see ``forum_groups``).
  trafilatura-human  75 distinct human-set pages (sanitised page_html of the rating bundle, url from
                     human_set/corpus_pages.json): word counts with comments off and on, and the share of the
                     comments-on words also present in each rated output. No reference text, no verdicts.
  ledger             appends the held-out ledger row for trafilatura-wcxb.

Check 2, chunk integrity.

  chromerag-md       ChromeRAG balanced Markdown (as emitted, url given) of the 511 test pages and the 75 human-set
                     pages; run with PYTHONPATH=<git archive of a tag>/src:<repo>; --sample restricts to a seeded sample
                     (used for the 0.1.6 identity check).
  chunks             ``chunk_markdown`` (what ``ExtractResult.chunks()`` calls) of tags v0.1.5 and v0.1.6, loaded from
                     ``git show <tag>:src/chromerag/chunking.py``, applied to the 0.1.5 Markdown. Reference: the words of
                     the non-heading blocks of the chunker's own block parser (the same in both tags; checked to drop
                     nothing but heading lines), in order. Reported per version: pages and words lost, extra, and out
                     of order (words of the chunks not in the longest common subsequence with the reference).

  python -m poc.round2_checks trafilatura-wcxb --wcxb-root <dir> --outputs-dir <scratch> --out <json>
  python -m poc.round2_checks trafilatura-human --bundle <bundle_full.json> --key <key.json> --outputs-dir <scratch> \
      --out <json>
  python -m poc.round2_checks ledger --result <json>
  PYTHONPATH=<export>/src:. python -m poc.round2_checks chromerag-md --expect-src <export>/src --expect-version 0.1.5 \
      --wcxb-root <dir> --bundle <bundle_full.json> --key <key.json> --outputs-dir <scratch> [--sample 40]
  python -m poc.round2_checks chunks --md-dir <0.1.5 outputs> --md-dir-016 <0.1.6 sample outputs> --out <json>
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as md
import importlib.util
import json
import platform
import random
import subprocess
import sys
import tempfile
import time
import uuid
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from poc.revision_rows import (
    ROOT,
    _trafilatura,
    compact,
    dir_digest,
    git_head,
    load_gt,
    now,
    paired,
    score_text,
    sha256_file,
    site_boot,
    summarize,
    write_once,
)
from poc.wcxb import load_split, tokenize

RESULTS = ROOT / "evaluations" / "2026-11-final" / "results"
P07_JSON = RESULTS / "revision_rows" / "p07_front_matter.json"
POSTHOC_JSON = RESULTS / "posthoc_round2" / "round2_posthoc.json"
LEDGER = RESULTS / "held_out_runs.jsonl"
CORPUS_PAGES = ROOT / "evaluations" / "2026-11-final" / "human_set" / "corpus_pages.json"
EXPECTED_F1 = 0.8596  # Table S3, Trafilatura 2.2.0 (no metadata); 0.860 in the manuscript
EXPECTED_BALANCED_F1 = 0.8839
# Arguments of poc.revision_rows._trafilatura(html, url, meta=False); checked against the function at run time.
REPORTED_KWARGS = {
    "include_tables": True,
    "include_comments": False,
    "include_links": False,
    "output_format": "markdown",
    "with_metadata": False,
}
COMMENTS_KWARGS = REPORTED_KWARGS | {"include_comments": True}
PURPOSE = "reviewer-requested (round 2, Reviewer 6 point 2)"
HUMAN_TOOLS = ("chromerag", "trafilatura", "readability")


# ---------------------------------------------------------------- check 1: WCXB test


def reported_kwargs_seen() -> dict:
    """Call the reported function once with trafilatura.extract replaced, and return the keyword arguments it passes."""
    import trafilatura

    seen: dict = {}
    real = trafilatura.extract

    def spy(html, **kw):
        seen.update(kw)
        return ""

    trafilatura.extract = spy
    try:
        _trafilatura("<html></html>", "https://example.org/", False)
    finally:
        trafilatura.extract = real
    return seen


def traf_comments(html: str, url: str | None) -> str:
    import trafilatura

    return trafilatura.extract(html, url=url, **COMMENTS_KWARGS) or ""


def _traf_page(args: tuple) -> tuple[str, dict[str, str]]:
    pid, html, url, out_root = args
    errors: dict[str, str] = {}
    for name, fn in (("trafilatura_repro", lambda: _trafilatura(html, url, False)), ("trafilatura_comments", None)):
        try:
            text = fn() if fn else traf_comments(html, url)
        except Exception as exc:  # recorded, scored as empty output
            errors[name] = f"{type(exc).__name__}: {str(exc)[:120]}"
            text = ""
        (Path(out_root) / name / f"{pid}.txt").write_text(text, encoding="utf-8")
    return pid, errors


def r4(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, list):
        return [r4(v) for v in x]
    if isinstance(x, dict):
        return {k: r4(v) for k, v in x.items()}
    return x


def forum_groups(rows: list[dict]) -> dict:
    """Forum platform groups of Table S4 under both rule versions, from the saved page-to-platform assignment.

    Published rule: status as saved in round2_posthoc.json. First version: the saved platform of every test page is
    kept; per the recorded rule history it classed the single Vanilla training forum page as Flarum (and one XenForo
    training page as vBulletin, which leaves both seen), so Vanilla is not seen in training. The reconstruction must
    give the recorded first-version figures (15 pages, +0.111 [-0.014, +0.246]) with the saved comments-off rows.
    """
    post = json.loads(POSTHOC_JSON.read_text(encoding="utf-8"))["wcxb_forum_platforms"]
    pages = post["pages"]
    by_id = {r["id"]: r for r in rows}
    v1_unseen = {"vanilla"}

    def status_v1(p: dict) -> str:
        if p["status"] == "seen_in_training_forum_pages" and p["platform"] in v1_unseen:
            return "not_seen_in_training"
        return p["status"]

    def groups(status_of) -> dict:
        st = {p["id"]: status_of(p) for p in pages}
        return {
            "all_forum_pages": pages,
            "seen_in_training_forum_pages": [p for p in pages if st[p["id"]] == "seen_in_training_forum_pages"],
            "not_seen_in_training": [p for p in pages if st[p["id"]] == "not_seen_in_training"],
            "not_identified": [p for p in pages if st[p["id"]] == "not_identified"],
            "not_seen_or_not_identified": [p for p in pages if st[p["id"]] != "seen_in_training_forum_pages"],
            "seen_without_stackexchange": [
                p for p in pages if st[p["id"]] == "seen_in_training_forum_pages" and p["platform"] != "stackexchange"
            ],
        }

    def block(sel: list[dict]) -> dict:
        rs = [by_id[p["id"]] for p in sel]
        sites = [p["site"] for p in sel]
        out = {
            "n_pages": len(rs),
            "n_sites": len(set(sites)),
            "mean_f1": {
                t: float(np.mean([r[t]["f1"] for r in rs]))
                for t in ("chromerag_balanced", "trafilatura_comments", "trafilatura_saved")
            },
            "balanced_minus_trafilatura_comments_f1": site_boot(
                [r["chromerag_balanced"]["f1"] - r["trafilatura_comments"]["f1"] for r in rs], sites
            ),
            "reproduction_balanced_minus_trafilatura_saved_f1": site_boot(
                [r["chromerag_balanced"]["f1"] - r["trafilatura_saved"]["f1"] for r in rs], sites
            ),
        }
        return out

    published = {k: block(v) for k, v in groups(lambda p: p["status"]).items()}
    first = {k: block(v) for k, v in groups(status_v1).items()}
    saved = post["balanced_minus_trafilatura_f1"]
    repro_published = {
        k: {
            "saved": [saved[k]["mean"], *saved[k]["ci95"], saved[k]["n_pages"]],
            "here": [
                round(published[k]["reproduction_balanced_minus_trafilatura_saved_f1"]["mean"], 4),
                *[round(x, 4) for x in published[k]["reproduction_balanced_minus_trafilatura_saved_f1"]["ci95"]],
                published[k]["n_pages"],
            ],
        }
        for k in saved
    }
    for v in repro_published.values():
        v["equal"] = v["saved"] == v["here"]
    f1ns = first["not_seen_in_training"]["reproduction_balanced_minus_trafilatura_saved_f1"]
    repro_first = {
        "recorded": "15 pages, +0.111 [-0.014, +0.246] (rule_history in round2_posthoc.json)",
        "here": [
            first["not_seen_in_training"]["n_pages"],
            round(f1ns["mean"], 3),
            *[round(x, 3) for x in f1ns["ci95"]],
        ],
    }
    repro_first["equal"] = repro_first["here"] == [15, 0.111, -0.014, 0.246]
    return {
        "source": "results/posthoc_round2/round2_posthoc.json, key wcxb_forum_platforms.pages (platform and status "
        "per page; not re-derived)",
        "published_rule": published,
        "first_rule_version": first,
        "first_rule_version_definition": "saved platform per test page; Vanilla treated as not seen in training "
        "(the first rule classed the only Vanilla training forum page as Flarum); every other status as saved",
        "reproduction_published_rule_vs_saved": repro_published,
        "reproduction_first_rule_vs_recorded": repro_first,
        "rows_used": "chromerag_balanced = saved P07 stripped row; trafilatura_saved = saved P07 comments-off row; "
        "trafilatura_comments = new row",
    }


def cmd_trafilatura_wcxb(args: argparse.Namespace) -> None:
    import trafilatura

    if md.version("trafilatura") != "2.2.0":
        raise SystemExit(f"trafilatura {md.version('trafilatura')} installed, 2.2.0 required")
    seen = reported_kwargs_seen()
    if seen != {"url": "https://example.org/", **REPORTED_KWARGS}:
        raise SystemExit(f"reported function passes {seen}, expected {REPORTED_KWARGS}")
    out = Path(args.outputs_dir)
    if out.exists():
        raise SystemExit(f"{out} exists: outputs are produced once")
    gt = load_gt(args.wcxb_root)
    if len(gt) != 511:
        raise SystemExit(f"{len(gt)} pages, expected 511")
    names = ("trafilatura_repro", "trafilatura_comments")
    for n in names:
        (out / n).mkdir(parents=True)
    pages = load_split("test", root=args.wcxb_root)
    started = now()
    t0 = time.time()
    with Pool(args.workers) as pool:
        res = pool.map(_traf_page, [(p.id, p.html, p.url, str(out)) for p in pages], chunksize=4)
    seconds = round(time.time() - t0, 1)
    errors = {pid: e for pid, e in res if e}
    err_counts = {n: sum(n in e for e in errors.values()) for n in names}

    p07 = json.loads(P07_JSON.read_text(encoding="utf-8"))
    saved = {r["id"]: r for r in p07["rows"]}
    keep = ("p", "r", "f1", "without", "with")
    rows = []
    for page in gt:
        row = {"id": page["id"], "type": page["type"], "site": page["site"]}
        for n in names:
            row[n] = score_text((out / n / f"{page['id']}.txt").read_text(encoding="utf-8"), page)
        s = saved[page["id"]]
        for mine, theirs in (
            ("chromerag_balanced", "chromerag_balanced"),
            ("chromerag_balanced_raw", "chromerag_balanced_raw"),
            ("trafilatura_saved", "trafilatura"),
        ):
            row[mine] = {k: s[theirs][k] for k in keep} | {"empty": False}
        rows.append(row)

    tools = (
        "trafilatura_comments",
        "trafilatura_repro",
        "trafilatura_saved",
        "chromerag_balanced",
        "chromerag_balanced_raw",
    )
    summary = {t: summarize(rows, t) for t in tools}
    # saved rows carry no empty flag: empty-output counts come from the saved P07 summary
    for mine, theirs in (
        ("chromerag_balanced", "chromerag_balanced"),
        ("chromerag_balanced_raw", "chromerag_balanced_raw"),
        ("trafilatura_saved", "trafilatura"),
    ):
        summary[mine]["empty_outputs"] = p07["summary"][theirs]["empty_outputs"]

    saved_pair = p07["paired"]["balanced_stripped_minus_trafilatura (primary, both without metadata)"]
    repro_pair = paired(rows, "chromerag_balanced", "trafilatura_repro")
    gate = {
        "comments_off_f1_here": round(summary["trafilatura_repro"]["f1"], 4),
        "comments_off_f1_expected": EXPECTED_F1,
        "comments_off_f1_here_unrounded": summary["trafilatura_repro"]["f1"],
        "comments_off_f1_saved_unrounded": p07["summary"]["trafilatura"]["f1"],
        "pages_differing_from_saved_p07_f1_without_with_gt_1e-5": sum(
            max(abs(r["trafilatura_repro"][k] - r["trafilatura_saved"][k]) for k in ("f1", "without", "with")) > 1e-5
            for r in rows
        ),
        "comments_off_output_digest_equals_saved_extraction": dir_digest(out / "trafilatura_repro")
        == p07["extraction_run"]["output_digests"]["trafilatura"],
        "balanced_f1_saved_rows": round(summary["chromerag_balanced"]["f1"], 4),
        "balanced_minus_comments_off_here": r4(repro_pair),
        "balanced_minus_comments_off_saved": r4(saved_pair),
    }
    gate["paired_equal_to_saved_at_4dp"] = (
        gate["balanced_minus_comments_off_here"] == gate["balanced_minus_comments_off_saved"]
    )
    ok = (
        gate["comments_off_f1_here"] == EXPECTED_F1
        and gate["pages_differing_from_saved_p07_f1_without_with_gt_1e-5"] == 0
        and gate["balanced_f1_saved_rows"] == EXPECTED_BALANCED_F1
    )
    gate["passed"] = ok
    if not ok:
        print(json.dumps({"GATE_FAILED": gate, "seconds": seconds, "errors": err_counts}, indent=1))
        raise SystemExit("reproduction check failed: nothing written")

    pairs = {
        "balanced_stripped_minus_trafilatura_comments": paired(rows, "chromerag_balanced", "trafilatura_comments"),
        "balanced_raw_minus_trafilatura_comments": paired(rows, "chromerag_balanced_raw", "trafilatura_comments"),
        "trafilatura_comments_minus_trafilatura_comments_off": paired(
            rows, "trafilatura_comments", "trafilatura_repro"
        ),
    }
    per_type = {}
    for ty in sorted({r["type"] for r in rows}):
        sub = [r for r in rows if r["type"] == ty]
        per_type[ty] = {
            "n": len(sub),
            "n_sites": len({r["site"] for r in sub}),
            "summary": {t: summarize(sub, t) for t in tools},
            "paired": {
                "balanced_stripped_minus_trafilatura_comments": paired(
                    sub, "chromerag_balanced", "trafilatura_comments"
                ),
                "balanced_raw_minus_trafilatura_comments": paired(
                    sub, "chromerag_balanced_raw", "trafilatura_comments"
                ),
            },
        }
        for t in ("chromerag_balanced", "chromerag_balanced_raw", "trafilatura_saved"):
            del per_type[ty]["summary"][t]["empty_outputs"]  # not available from saved rows
    # context: the existing comments-off row per type, from the saved P07 rows only
    saved_per_type = {
        ty: {
            "n": sum(r["type"] == ty for r in p07["rows"]),
            **{
                k: float(np.mean([r["trafilatura"][k] for r in p07["rows"] if r["type"] == ty]))
                for k in ("p", "r", "f1", "without", "with")
            },
        }
        for ty in sorted({r["type"] for r in p07["rows"]})
    }
    changed = sum(
        (out / "trafilatura_comments" / f"{p['id']}.txt").read_bytes()
        != (out / "trafilatura_repro" / f"{p['id']}.txt").read_bytes()
        for p in gt
    )
    report = {
        "result": "Trafilatura 2.2.0 with include_comments=True on the WCXB test split (reviewer-requested, round 2)",
        "protocol": "evaluations/2026-11-final/PROTOCOL.md, amendment of 2026-12-07, check 1 (commit a35d389)",
        "scored": now(),
        "code_commit": git_head(),
        "set": "WCXB test split, 511 pages (local copy of data/wcxb/test)",
        "scorer": "poc.wcxb.word_f1 and snippet_rate via poc.revision_rows.score_text",
        "interval_method": "poc.revision_rows.paired / site_boot: paired difference per page; sites (registrable "
        "domain) resampled with replacement; 5,000 draws; numpy default_rng(0); 2.5 and 97.5 percentiles",
        "config": {
            "trafilatura_comments": {k: v for k, v in COMMENTS_KWARGS.items()} | {"url": "<page url>"},
            "trafilatura_repro": "poc.revision_rows._trafilatura(html, url, meta=False), the reported row's function; "
            f"keyword arguments seen at run time: {seen}",
            "chromerag_balanced": "ChromeRAG 0.1.5 balanced, front matter stripped, saved P07 rows (not rerun)",
            "chromerag_balanced_raw": "ChromeRAG 0.1.5 balanced as emitted (with front matter), saved P07 rows",
            "trafilatura_saved": "saved P07 rows of the reported comments-off row",
        },
        "versions": {
            "trafilatura": md.version("trafilatura"),
            "trafilatura_module": getattr(trafilatura, "__version__", None),
            "lxml": md.version("lxml"),
            "python": platform.python_version(),
        },
        "extraction": {
            "started": started,
            "seconds_both_configs_one_pass": seconds,
            "workers": args.workers,
            "output_digests": {n: dir_digest(out / n) for n in names},
            "pages_where_comments_on_output_differs_from_comments_off": changed,
        },
        "reproduction_check": gate,
        "n_pages": len(rows),
        "n_sites": len({r["site"] for r in rows}),
        "error_count": err_counts,
        "errors": errors,
        "summary": summary,
        "paired": pairs,
        "per_type": per_type,
        "context_saved_comments_off_per_type": saved_per_type,
        "forum_platform_groups": forum_groups(rows),
        "rows": compact(rows, list(tools)),
    }
    write_once(Path(args.out), report)
    show = {k: r4(report[k]) for k in ("reproduction_check", "error_count", "summary", "paired")}
    print(json.dumps(show, indent=1))


def cmd_ledger(args: argparse.Namespace) -> None:
    res = json.loads(Path(args.result).read_text(encoding="utf-8"))
    row = {
        "run_id": uuid.uuid4().hex,
        "set": "wcxb_test",
        "n": res["n_pages"],
        "date_time": res["extraction"]["started"],
        "purpose": PURPOSE,
        "commit": f"{res['code_commit'][:7]} (harness poc/round2_checks.py, committed after the run); ChromeRAG not "
        "run (saved P07 rows of the frozen 0.1.5 run); Trafilatura 2.2.0 with the reported arguments (Markdown, "
        "tables, links off, no metadata, url given) except include_comments=True; scored once",
        "tools": {"trafilatura": res["versions"]["trafilatura"], "python": res["versions"]["python"]},
        "read_afterwards": "aggregate tables only (means by type, paired interval bounds, forum groups); no page text "
        "read",
        "result_file": "evaluations/2026-11-final/results/round2_checks/trafilatura_comments_wcxb.json",
    }
    if not row["date_time"].startswith("2026-12-07"):
        raise SystemExit(f"run started {row['date_time']}, expected 2026-12-07")
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(row["run_id"])


# ---------------------------------------------------------------- check 1: human set


def human_items(bundle: Path, key: Path) -> list[dict]:
    """The 75 distinct pages of the rating bundle (repeats dropped), with url, type and rated outputs by tool."""
    b = json.loads(Path(bundle).read_text(encoding="utf-8"))
    k = json.loads(Path(key).read_text(encoding="utf-8"))
    urls = {p["id"]: p["url"] for p in json.loads(CORPUS_PAGES.read_text(encoding="utf-8"))}
    out = []
    for it in b["items"]:
        iid = it["item_id"]
        if iid in k["repeat_of"]:
            continue
        pid = k["page_of"][iid]
        out.append(
            {
                "page": pid,
                "url": urls[pid],
                "page_type": k["page_types"][iid],
                "html": it["page_html"],
                "rated": {tool: it["outputs"][lab] for lab, tool in k["key"][iid].items()},
            }
        )
    if len(out) != 75 or len({o["page"] for o in out}) != 75:
        raise SystemExit(f"{len(out)} items, {len({o['page'] for o in out})} distinct pages; expected 75")
    return sorted(out, key=lambda o: o["page"])


def overlap(a: list[str], b: list[str]) -> int:
    return sum((Counter(a) & Counter(b)).values())


def cmd_trafilatura_human(args: argparse.Namespace) -> None:
    if md.version("trafilatura") != "2.2.0":
        raise SystemExit("trafilatura 2.2.0 required")
    out = Path(args.outputs_dir)
    if out.exists():
        raise SystemExit(f"{out} exists: outputs are produced once")
    for n in ("trafilatura_off", "trafilatura_comments"):
        (out / n).mkdir(parents=True)
    items = human_items(args.bundle, args.key)
    started = now()
    pages = []
    for it in items:
        off = _trafilatura(it["html"], it["url"], False)
        on = traf_comments(it["html"], it["url"])
        (out / "trafilatura_off" / f"{it['page']}.txt").write_text(off, encoding="utf-8")
        (out / "trafilatura_comments" / f"{it['page']}.txt").write_text(on, encoding="utf-8")
        t_off, t_on = tokenize(off), tokenize(on)
        rated = {t: tokenize(it["rated"][t]) for t in HUMAN_TOOLS}
        pages.append(
            {
                "page": it["page"],
                "page_type": it["page_type"],
                "forum": it["page_type"] == "forum",
                "words_comments_off": len(t_off),
                "words_comments_on": len(t_on),
                "words_rated": {t: len(v) for t, v in rated.items()},
                "comments_on_words_in_rated": {t: overlap(t_on, v) for t, v in rated.items()},
                "share_comments_on_words_in_rated": {
                    t: (overlap(t_on, v) / len(t_on) if t_on else None) for t, v in rated.items()
                },
                "harness_check_share_comments_off_words_in_rated_trafilatura": (
                    overlap(t_off, rated["trafilatura"]) / len(t_off) if t_off else None
                ),
            }
        )

    def agg(sel: list[dict]) -> dict:
        nonempty = [p for p in sel if p["words_comments_on"]]
        on_total = sum(p["words_comments_on"] for p in sel)
        return {
            "n_pages": len(sel),
            "pages_comments_on_empty": len(sel) - len(nonempty),
            "pages_comments_on_longer": sum(p["words_comments_on"] > p["words_comments_off"] for p in sel),
            "pages_comments_on_shorter": sum(p["words_comments_on"] < p["words_comments_off"] for p in sel),
            "pages_equal_word_count": sum(p["words_comments_on"] == p["words_comments_off"] for p in sel),
            "words_comments_off_total": sum(p["words_comments_off"] for p in sel),
            "words_comments_on_total": on_total,
            "words_rated_total": {t: sum(p["words_rated"][t] for p in sel) for t in HUMAN_TOOLS},
            "share_comments_on_words_in_rated_mean_over_pages": {
                t: float(np.mean([p["share_comments_on_words_in_rated"][t] for p in nonempty])) if nonempty else None
                for t in HUMAN_TOOLS
            },
            "share_comments_on_words_in_rated_pooled": {
                t: (sum(p["comments_on_words_in_rated"][t] for p in sel) / on_total if on_total else None)
                for t in HUMAN_TOOLS
            },
            "harness_check_share_comments_off_words_in_rated_trafilatura_mean": float(
                np.mean(
                    [
                        p["harness_check_share_comments_off_words_in_rated_trafilatura"]
                        for p in sel
                        if p["words_comments_off"]
                    ]
                )
            ),
        }

    report = {
        "result": "Trafilatura 2.2.0 with and without comments on the 75 human-set pages: word counts and word share "
        "in the rated outputs (no reference, no verdicts)",
        "protocol": "evaluations/2026-11-final/PROTOCOL.md, amendment of 2026-12-07, check 1 (human set part)",
        "made": started,
        "code_commit": git_head(),
        "versions": {"trafilatura": md.version("trafilatura"), "python": platform.python_version()},
        "input": "page_html of the 80 items of the rating bundle (bundle_full.json, author-held), the 5 repeat items "
        "dropped (key.json repeat_of); url from evaluations/2026-11-final/human_set/corpus_pages.json. This HTML is the "
        "sanitised copy shown to raters (scripts, styles, meta and link tags, comments and remote addresses removed), "
        "not the page as originally saved, which is not on this machine; the rated outputs were made from the "
        "original pages and then normalised (front matter, images, link targets and emphasis removed).",
        "config": {
            "trafilatura_off": "poc.revision_rows._trafilatura(html, url, meta=False) (the reported arguments)",
            "trafilatura_comments": {k: v for k, v in COMMENTS_KWARGS.items()} | {"url": "<page url>"},
        },
        "word_definition": "poc.wcxb.tokenize (\\w+, lower-cased), as the WCXB scorer. Share = multiset overlap of "
        "the comments-on words with the rated output's words, divided by the comments-on word count (pooled: sums "
        "over pages; mean: over pages with non-empty comments-on output).",
        "harness_check_note": "share of the comments-off words found in the rated Trafilatura output shows how close "
        "the sanitised-HTML run is to the rated run (1.0 = every word found)",
        "output_digests": {n: dir_digest(out / n) for n in ("trafilatura_off", "trafilatura_comments")},
        "all_pages": agg(pages),
        "forum_pages": agg([p for p in pages if p["forum"]]),
        "non_forum_pages": agg([p for p in pages if not p["forum"]]),
        "pages": [r4(p) for p in pages],
    }
    write_once(Path(args.out), report)
    print(json.dumps({k: r4(report[k]) for k in ("all_pages", "forum_pages", "non_forum_pages")}, indent=1))


# ---------------------------------------------------------------- check 2: Markdown and chunks


def _md_page(args: tuple) -> tuple[str, str | None]:
    from chromerag import ChromeRAG
    from chromerag.config import PipelineConfig

    pid, html, url, path = args
    try:
        text = ChromeRAG(config=PipelineConfig.from_priority("balanced")).extract(html, url=url).markdown
        err = None
    except Exception as exc:  # recorded, written as empty
        text, err = "", f"{type(exc).__name__}: {str(exc)[:120]}"
    Path(path).write_text(text, encoding="utf-8")
    return pid, err


def cmd_chromerag_md(args: argparse.Namespace) -> None:
    import chromerag
    import chromerag.lbc as lbc

    src = Path(chromerag.__file__).resolve()
    if Path(args.expect_src).resolve() not in src.parents:
        raise SystemExit(f"chromerag imported from {src}, expected under {args.expect_src}")
    if chromerag.__version__ != args.expect_version:
        raise SystemExit(f"chromerag {chromerag.__version__}, expected {args.expect_version}")
    out = Path(args.outputs_dir)
    if out.exists():
        raise SystemExit(f"{out} exists: outputs are produced once")
    wcxb = [(p.id, p.html, p.url) for p in load_split("test", root=args.wcxb_root)]
    human = [(it["page"], it["html"], it["url"]) for it in human_items(args.bundle, args.key)]
    if args.sample:
        rng = random.Random(0)
        wcxb = sorted(rng.sample(wcxb, args.sample), key=lambda x: x[0])
        human = sorted(rng.sample(human, max(1, args.sample // 4)), key=lambda x: x[0])
    jobs = []
    for name, pages in (("wcxb_test", wcxb), ("human_set", human)):
        (out / name).mkdir(parents=True)
        jobs += [(pid, html, url, str(out / name / f"{pid}.txt")) for pid, html, url in pages]
    started = now()
    t0 = time.time()
    with Pool(args.workers) as pool:
        res = pool.map(_md_page, jobs, chunksize=4)
    meta = {
        "started": started,
        "seconds": round(time.time() - t0, 1),
        "chromerag_version": chromerag.__version__,
        "chromerag_src": args.src_label,
        "model_sha256": sha256_file(Path(lbc.MODEL_PATH)),
        "python": platform.python_version(),
        "lxml": md.version("lxml"),
        "call": "ChromeRAG(config=PipelineConfig.from_priority('balanced')).extract(html, url=url).markdown",
        "sample": args.sample or None,
        "sample_rule": "random.Random(0).sample of the test pages (n) then of the human pages (n // 4)"
        if args.sample
        else None,
        "pages": {name: len(list((out / name).glob("*.txt"))) for name in ("wcxb_test", "human_set")},
        "errors": {pid: e for pid, e in res if e},
        "output_digests": {name: dir_digest(out / name) for name in ("wcxb_test", "human_set")},
    }
    (out / "_run.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps(meta, indent=1))


def load_tag_module(tag: str, path: str, name: str, tmp: Path):
    src = subprocess.run(["git", "show", f"{tag}:{path}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    f = tmp / f"{name}.py"
    f.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod, src


def lcs_len(a: list[int], b: list[int]) -> int:
    """Length of the longest common subsequence (bit-parallel, Hyyroe 2004); exact."""
    if not a or not b:
        return 0
    masks: dict[int, int] = {}
    for i, x in enumerate(b):
        masks[x] = masks.get(x, 0) | (1 << i)
    full = (1 << len(b)) - 1
    v = full
    for x in a:
        u = v & masks.get(x, 0)
        v = ((v + u) | (v - u)) & full
    return len(b) - bin(v).count("1")


def _lcs_dp(a: list[int], b: list[int]) -> int:
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def lcs_self_test() -> int:
    rng = random.Random(0)
    for _ in range(300):
        a = [rng.randrange(5) for _ in range(rng.randrange(0, 40))]
        b = [rng.randrange(5) for _ in range(rng.randrange(0, 40))]
        if lcs_len(a, b) != _lcs_dp(a, b):
            raise SystemExit("LCS self-test failed")
    return 300


def page_check(mod, markdown: str) -> dict:
    body = mod._strip_front_matter(markdown)
    blocks = mod._parse_blocks(body)
    # parser check: heading blocks (as '#'*level + text) and other blocks give back every word of the body, in order
    rebuilt = []
    for kind, payload in blocks:
        if kind == "heading":
            level, text = payload
            rebuilt += ["#" * level, *text.split()]
        else:
            rebuilt += str(payload).split()
    parser_lossless = rebuilt == body.split()
    expected = [w for kind, payload in blocks if kind != "heading" for w in str(payload).split()]
    chunks = mod.chunk_markdown(markdown, title="")
    got = [w for c in chunks for w in c.text.split()]
    lost = sum((Counter(expected) - Counter(got)).values())
    extra = sum((Counter(got) - Counter(expected)).values())
    if expected == got:
        lcs = len(got)
    else:
        ids: dict[str, int] = {}
        lcs = lcs_len([ids.setdefault(w, len(ids)) for w in expected], [ids.setdefault(w, len(ids)) for w in got])
    return {
        "parser_lossless": parser_lossless,
        "expected_words": len(expected),
        "chunk_words": len(got),
        "chunks": len(chunks),
        "identical": expected == got,
        "lost": lost,
        "extra": extra,
        "out_of_order": len(got) - lcs - extra,
    }


def cmd_chunks(args: argparse.Namespace) -> None:
    tmp = Path(tempfile.mkdtemp(prefix="chunking_tags_"))
    mods, srcs = {}, {}
    for tag in ("v0.1.5", "v0.1.6"):
        mods[tag], srcs[tag] = load_tag_module(
            tag, "src/chromerag/chunking.py", f"chunking_{tag.replace('.', '_')}", tmp
        )
    shas = {t: hashlib.sha256(v.encode()).hexdigest() for t, v in srcs.items()}

    def parser_src(tag: str) -> str:
        return srcs[tag].split("def _parse_blocks")[1].split("@dataclass")[0]

    same_parser = parser_src("v0.1.5") == parser_src("v0.1.6")
    freeze_same = subprocess.call(["git", "diff", "--quiet", "freeze-0.1.5", "v0.1.5", "--", "src"], cwd=ROOT) == 0
    src_diff = subprocess.run(
        ["git", "diff", "--stat", "v0.1.5", "v0.1.6", "--", "src"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    lcs_tests = lcs_self_test()

    md_dir = Path(args.md_dir)
    run015 = json.loads((md_dir / "_run.json").read_text(encoding="utf-8"))
    p07 = json.loads(P07_JSON.read_text(encoding="utf-8"))
    digest_match = (
        run015["output_digests"]["wcxb_test"] == p07["extraction_run"]["output_digests"]["chromerag_balanced_raw"]
    )
    # 0.1.6 sample: Markdown identical to 0.1.5 byte for byte?
    md016 = Path(args.md_dir_016)
    run016 = json.loads((md016 / "_run.json").read_text(encoding="utf-8"))
    ident = {}
    for name in ("wcxb_test", "human_set"):
        files = sorted((md016 / name).glob("*.txt"))
        ident[name] = {
            "pages": len(files),
            "identical": sum(f.read_bytes() == (md_dir / name / f.name).read_bytes() for f in files),
            "ids": [f.stem for f in files],
        }

    result_sets = {}
    for name in ("wcxb_test", "human_set"):
        files = sorted((md_dir / name).glob("*.txt"))
        per_page = {}
        for f in files:
            text = f.read_text(encoding="utf-8")
            per_page[f.stem] = {tag: page_check(mods[tag], text) for tag in mods}
        summ = {}
        for tag in mods:
            rs = [v[tag] for v in per_page.values()]
            summ[tag] = {
                "pages": len(rs),
                "parser_lossless_pages": sum(r["parser_lossless"] for r in rs),
                "expected_words": sum(r["expected_words"] for r in rs),
                "chunk_words": sum(r["chunk_words"] for r in rs),
                "chunks": sum(r["chunks"] for r in rs),
                "pages_identical": sum(r["identical"] for r in rs),
                "pages_with_words_lost": sum(r["lost"] > 0 for r in rs),
                "words_lost": sum(r["lost"] for r in rs),
                "pages_with_extra_words": sum(r["extra"] > 0 for r in rs),
                "words_extra": sum(r["extra"] for r in rs),
                "pages_with_words_out_of_order": sum(r["out_of_order"] > 0 for r in rs),
                "words_out_of_order": sum(r["out_of_order"] for r in rs),
                "pages_lost_or_out_of_order": sum(r["lost"] > 0 or r["out_of_order"] > 0 for r in rs),
                "max_share_lost_on_a_page": max(
                    (r["lost"] / r["expected_words"] for r in rs if r["expected_words"]), default=0.0
                ),
            }
        result_sets[name] = {
            "summary": summ,
            "pages_affected": {pid: v for pid, v in per_page.items() if any(not v[t]["identical"] for t in mods)},
        }
    report = {
        "result": "Chunk integrity of chunk_markdown (ExtractResult.chunks) in tags v0.1.5 and v0.1.6 on ChromeRAG "
        "0.1.5 balanced Markdown",
        "protocol": "evaluations/2026-11-final/PROTOCOL.md, amendment of 2026-12-07, check 2",
        "made": now(),
        "code_commit": git_head(),
        "chunker_sources": {t: {"from": f"git show {t}:src/chromerag/chunking.py", "sha256": shas[t]} for t in mods},
        "chunker_call": "chunk_markdown(markdown, title='') with default max_words=180, min_words=50, as "
        "ExtractResult.chunks() calls it; the title only sets heading_path, never chunk text",
        "parse_blocks_identical_in_both_tags": same_parser,
        "src_diff_v0_1_5_to_v0_1_6": src_diff,
        "tag_v0_1_5_src_equals_freeze_0_1_5": freeze_same,
        "lcs_self_test_cases_vs_dynamic_programming": lcs_tests,
        "markdown_0_1_5": {
            "run": run015,
            "wcxb_digest_equals_saved_p07_chromerag_balanced_raw_extraction": digest_match,
        },
        "markdown_identity_0_1_6_sample": {"run": run016, **ident},
        "definitions": {
            "reference": "words (whitespace split, as the chunker counts them) of the non-heading blocks of "
            "_parse_blocks(_strip_front_matter(markdown)) of the same tag, in order. Heading blocks go to "
            "heading_path, not chunk text. A '#' line that continues a paragraph is text, so it is in the reference.",
            "parser_lossless": "heading blocks written back as '#'*level + text, plus all other blocks, give the "
            "body's whitespace-split words in order",
            "chunk_words": "words of chunk.text over all chunks, in chunk order",
            "lost": "multiset difference reference minus chunk words",
            "extra": "multiset difference chunk words minus reference",
            "out_of_order": "chunk words not in the longest common subsequence with the reference, minus extra "
            "words (exact LCS)",
        },
        "sets": result_sets,
    }
    write_once(Path(args.out), report)
    print(
        json.dumps(
            {n: result_sets[n]["summary"] for n in result_sets}
            | {
                "digest_match": digest_match,
                "identity_016": {k: {"pages": v["pages"], "identical": v["identical"]} for k, v in ident.items()},
                "same_parser": same_parser,
            },
            indent=1,
        )
    )


# ---------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("trafilatura-wcxb")
    t.add_argument("--wcxb-root", type=Path, default=ROOT / "data" / "wcxb")
    t.add_argument("--outputs-dir", type=Path, required=True)
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--workers", type=int, default=8)
    h = sub.add_parser("trafilatura-human")
    h.add_argument("--bundle", type=Path, required=True)
    h.add_argument("--key", type=Path, required=True)
    h.add_argument("--outputs-dir", type=Path, required=True)
    h.add_argument("--out", type=Path, required=True)
    g = sub.add_parser("ledger")
    g.add_argument("--result", type=Path, required=True)
    m = sub.add_parser("chromerag-md")
    m.add_argument("--expect-src", type=Path, required=True)
    m.add_argument("--expect-version", required=True)
    m.add_argument("--src-label", required=True, help="e.g. 'git archive v0.1.5 src'")
    m.add_argument("--wcxb-root", type=Path, default=ROOT / "data" / "wcxb")
    m.add_argument("--bundle", type=Path, required=True)
    m.add_argument("--key", type=Path, required=True)
    m.add_argument("--outputs-dir", type=Path, required=True)
    m.add_argument("--sample", type=int, default=0)
    m.add_argument("--workers", type=int, default=8)
    c = sub.add_parser("chunks")
    c.add_argument("--md-dir", type=Path, required=True)
    c.add_argument("--md-dir-016", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    {
        "trafilatura-wcxb": cmd_trafilatura_wcxb,
        "trafilatura-human": cmd_trafilatura_human,
        "ledger": cmd_ledger,
        "chromerag-md": cmd_chromerag_md,
        "chunks": cmd_chunks,
    }[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
