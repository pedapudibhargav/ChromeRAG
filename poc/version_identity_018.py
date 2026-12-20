"""Release check for 0.1.8: Markdown of tags v0.1.5 and v0.1.7 and of the working tree compared byte for byte.

Reuses the worker of poc/version_identity.py (each version in its own process, tags checked out into the scratch
folder and removed afterwards). Only hashes and counts are written.

    python poc/version_identity_018.py . /tmp/identity evaluations/2026-12-release-0.1.8/version_identity.json \\
        data/wcxb path/to/bundle_full.json

Arguments: repository root, scratch folder, output file, WCXB root, human-set bundle (bundle_full.json).
"""
import json, subprocess, sys, shutil, argparse
from pathlib import Path
ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT / "poc")); sys.path.insert(0, str(ROOT))
import version_identity as vi
scratch = Path(sys.argv[2]).resolve(); out = Path(sys.argv[3])
scratch.mkdir(parents=True, exist_ok=True)
args = argparse.Namespace(wcxb_root=sys.argv[4], human_bundle=sys.argv[5])
info = vi.write_pages(args, scratch / "pages")
reports, wts = {}, []
try:
    for tag in ("v0.1.5", "v0.1.7"):
        wt = scratch / f"wt-{tag}"
        subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "--detach", str(wt), tag], check=True, capture_output=True)
        wts.append(wt)
        modes = ["no-learn"] if tag == "v0.1.5" else ["default"]
        reports[tag] = vi.run_version(tag, wt / "src", scratch / "pages", scratch, modes)
    reports["current"] = vi.run_version("current", ROOT / "src", scratch / "pages", scratch, ["default"])
finally:
    for wt in wts:
        subprocess.run(["git", "-C", str(ROOT), "worktree", "remove", "--force", str(wt)], check=False)
v5, v7, cur = reports["v0.1.5"], reports["v0.1.7"], reports["current"]
comp = {
  "extract_wcxb": {"0.1.7_vs_0.1.8": vi.compare(v7, cur, "extract_wcxb", "extract_wcxb"),
                   "0.1.5_vs_0.1.8": vi.compare(v5, cur, "extract_wcxb", "extract_wcxb")},
  "batch_no_model_wcxb": {"0.1.7_vs_0.1.8": vi.compare(v7, cur, "batch_default", "batch_default"),
                          "0.1.5_vs_0.1.8": vi.compare(v5, cur, "batch_no-learn", "batch_default")},
  "extract_human": {"0.1.7_vs_0.1.8": vi.compare(v7, cur, "extract_human", "extract_human"),
                    "0.1.5_vs_0.1.8": vi.compare(v5, cur, "extract_human", "extract_human")},
}
for p in comp["extract_human"].values():
    p["differing_ids"] = len(p["differing_ids"])
head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
res = {"check": "Output identity, 0.1.8 against 0.1.7 and 0.1.5 (Markdown from the command line, byte for byte)",
       "commit": head, "versions": {k: r["version"] for k, r in reports.items()}, "pages": info, "comparisons": comp}
out.write_text(json.dumps(res, indent=1) + "\n")
for g, pairs in comp.items():
    for n, p in pairs.items():
        print(g, n, "compared", p["pages_compared"], "identical", p["identical"], "differ", p["differ"])
shutil.rmtree(scratch, ignore_errors=True)
