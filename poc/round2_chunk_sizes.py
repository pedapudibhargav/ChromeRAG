"""Chunk counts and chunk sizes of `chunks()` in 0.1.5 and 0.1.6 (review round 2, Reviewer 6, point 3).

Adds a size distribution to check 2 (`round2_checks/chunk_integrity.json`). The ChromeRAG balanced Markdown
(url given) of the 511 WCXB test pages, and optionally of the 75 human-set pages (the sanitized rater copies),
is extracted with the package in `src/`. The run stops unless the Markdown digests equal those of the 0.1.5
Markdown recorded in `chunk_integrity.json`, so the input is the 0.1.5 Markdown byte for byte. The chunkers
of tags v0.1.5 and v0.1.6 (`git show <tag>:src/chromerag/chunking.py`) are applied as `chunks()` calls them.
Words per chunk are the whitespace-split words of `chunk.text` (the heading path is not counted), as in
check 2. No page text is written: only counts. Nothing is scored, so the run gets no held-out ledger row.

  PYTHONPATH=src:. python -m poc.round2_chunk_sizes --wcxb-root <main checkout>/data/wcxb \\
      [--bundle <bundle_full.json> --key <key.json>] \\
      --out evaluations/2026-11-final/results/round2_checks/chunk_sizes.json
"""

from __future__ import annotations

import argparse
import json
import tempfile
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from poc.revision_rows import dir_digest, write_once
from poc.round2_checks import _md_page, human_items, load_tag_module
from poc.wcxb import load_split

CI_JSON = Path("evaluations/2026-11-final/results/round2_checks/chunk_integrity.json")


def sizes(mod, md_dir: Path) -> dict:
    words = []
    per_page = []
    for f in sorted(md_dir.glob("*.txt")):
        chunks = mod.chunk_markdown(f.read_text(encoding="utf-8"), title="")
        n = [len(c.text.split()) for c in chunks]
        words += n
        per_page.append(len(n))
    a = np.array(words)
    return {
        "pages": len(per_page),
        "chunks": int(a.size),
        "chunk_words_total": int(a.sum()),
        "words_per_chunk": {
            "mean": round(float(a.mean()), 1),
            "median": float(np.percentile(a, 50)),
            "p10": float(np.percentile(a, 10)),
            "p90": float(np.percentile(a, 90)),
            "min": int(a.min()),
            "max": int(a.max()),
        },
        "chunks_under_50_words": int((a < 50).sum()),
        "chunks_over_180_words": int((a > 180).sum()),
        "pages_without_chunks": sum(1 for x in per_page if x == 0),
        "percentile_method": "numpy.percentile, linear interpolation",
    }


def main() -> None:
    import chromerag

    ap = argparse.ArgumentParser()
    ap.add_argument("--wcxb-root", required=True)
    ap.add_argument("--bundle")
    ap.add_argument("--key")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    ci = json.loads(CI_JSON.read_text(encoding="utf-8"))
    want = ci["markdown_0_1_5"]["run"]["output_digests"]
    sets = {"wcxb_test": [(p.id, p.html, p.url) for p in load_split("test", root=a.wcxb_root)]}
    if a.bundle and a.key:
        sets["human_set"] = [(it["page"], it["html"], it["url"]) for it in human_items(a.bundle, a.key)]

    tmp = Path(tempfile.mkdtemp(prefix="chunk_sizes_"))
    mods = {}
    for tag in ("v0.1.5", "v0.1.6"):
        mods[tag], _ = load_tag_module(tag, "src/chromerag/chunking.py", f"chunking_{tag.replace('.', '_')}", tmp)
    result = {}
    for name, pages in sets.items():
        d = tmp / name
        d.mkdir()
        with Pool(a.workers) as pool:
            errs = [e for _, e in pool.map(_md_page, [(i, h, u, str(d / f"{i}.txt")) for i, h, u in pages]) if e]
        digest = dir_digest(d)
        if errs or digest != want[name]:
            raise SystemExit(f"{name}: Markdown differs from the recorded 0.1.5 Markdown ({len(errs)} errors)")
        result[name] = {"markdown_digest_equals_chunk_integrity_0_1_5": True}
        for tag, mod in mods.items():
            result[name][tag] = sizes(mod, d)
        got = {t: result[name][t]["chunks"] for t in mods}
        rec = {t: ci["sets"][name]["summary"][t]["chunks"] for t in mods}
        if got != rec:
            raise SystemExit(f"{name}: chunk counts {got} differ from chunk_integrity.json {rec}")
        result[name]["chunk_counts_equal_chunk_integrity"] = True

    out = {
        "result": "Chunk counts and words per chunk of chunk_markdown (ExtractResult.chunks) in v0.1.5 and v0.1.6",
        "script": "poc/round2_chunk_sizes.py",
        "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "markdown_from": f"chromerag {chromerag.__version__} in src/, checked equal to the 0.1.5 Markdown digests",
        "chunker_call": ci["chunker_call"],
        "words_per_chunk": "whitespace-split words of chunk.text; heading path not counted",
        "sets": result,
    }
    write_once(Path(a.out), out)
    print(json.dumps(out["sets"], indent=1))


if __name__ == "__main__":
    main()
