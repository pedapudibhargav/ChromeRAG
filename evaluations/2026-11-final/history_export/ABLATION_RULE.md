# Pre-specified ablation decision rule (2026-11-01)

## Rule as first written

The rule was written into the author's private plan file (`private/softwarex/revision-1/03_PLANS.md`,
section "Pre-freeze improvement window (decided 2026-11-01)") by a script run from a Claude Code session.
The inserted section, exactly as it appears in that tool call:

> ## Pre-freeze improvement window (decided 2026-11-01)
>
> Freeze is held until 8 November at the latest. The author asked to improve the tool first if it can change the outcome. Allowed evidence: strict dev CV only. Never WCXB test, the fresh sets, the human set or CRAG.
> Step A: validate every rule group and detector on strict dev CV (`poc/ablation_cv.py`); also test the stacked model. Pre-stated rule: a group is dropped if removing it does not lower mean F1 (delta at or above 0) and does not raise the without-snippet rate. Stacked model ships only if its F1 interval is above zero, with size and speed acceptable.
> Step B: error analysis of the 40 worst dev pages against Trafilatura; residual chrome on articles and products is the known weakness (article precision 0.930 vs 0.939, without-rate 0.053 vs 0.044). Generic fixes only, each kept only by the same CV rule. Stop on 8 November whatever the gain. Then retrain if features changed, reverify, tag.

Timestamp of the tool call: **2026-11-01T07:54:56.238Z** (00:54:56 PDT). Its tool result is recorded at
2026-11-01T07:54:58.595Z and shows the script ran without error.

## Evidence of the date, and its limits

- Source: local Claude Code session log `d809f5a1-49e3-440c-a2fb-79528ece3beb.jsonl`, record 765
  (tool call `toolu_01LPy8zh1ZCEUAPNeck5LRFf`). SHA-256 of that record line as held on 2026-12-07:
  `0cc7ace71d69ed3485dce0e5b4d2b33a5911ef7430cfde3c0f1794a58ec01746`. A second log file
  (`b8f7f6cd-....jsonl`) holds a byte-identical copy of the same record from the same session. It is a copy,
  not independent evidence.
- **A local session log is not tamper-proof.** It is a plain text file on the author's own machine. It is
  not signed or timestamped by any third party, and anyone with access to the machine could edit it. The
  hash above shows only that the record has not changed since this export was prepared.
- **The plan file's own date is not evidence.** The file is git-ignored and was never committed. It was
  edited after the rule was written (see below), and its modification time is 2026-11-20 20:51 local time.
- For ordering only: the first ablation harness commit `7ca7e9e` ("Component validation on strict dev CV
  with site-level bootstrap") is dated 2026-11-01T09:29:11-08:00. The commit that dropped groups, `6629eda`
  ("Drop rule groups and detectors with no benefit on strict dev CV"), is dated 2026-11-01T09:34:12-08:00.
  Both are 9 h 34 min and 9 h 39 min after the logged write. (Daylight saving time ended at 09:00Z that day,
  so the gap is not the 8 h 35 min that the local clock times suggest.) Git author dates are set by the
  author's machine, so they are not independent evidence either.

## Later edits

The same session rewrote the section at **2026-11-01T08:02:50.562Z** (record 798, SHA-256 of the record
line `eb4104a5a26053ebc22109177beb3be122b707cb63d3cc78299951b3cfb105c4`). It came about 8 minutes after the
first write and 1 minute after an author message that set a new priority: hand the tool to human raters as
soon as possible, and ignore the agent-side dates. This was still before both ablation commits above. The
plan file's section, checked on 2026-12-07, is byte-identical to this rewrite. No later write of this
section was found in the local session logs.

What changed:

- **"Pre-stated rule:" was removed.** Step A now begins "A group is dropped if removing it ...". The decision
  criterion itself is word-for-word unchanged: a group is dropped if removing it does not lower mean F1
  (delta at or above 0) and does not raise the without-snippet rate. The stacked-model sentence is also
  unchanged.
- **"Freeze is held until 8 November at the latest" and "Stop on 8 November whatever the gain" were removed.**
  They were replaced by "Our-side dates are ignored; the author adds time as needed. Freeze comes when
  Steps A to C are done."
- **Allowed evidence was widened** from "strict dev CV only ... Never ... CRAG" to "strict dev CV and CRAG
  split 0 only ... Never ... CRAG split 1".
- An "Author's priority" line was added (get the tool to human raters as soon as possible), and a "Goal" line: remove noise without losing useful content.
- **Step B was changed.** The stated known weakness and its dev figures were removed, and so was "Then
  retrain if features changed, reverify, tag". Fixes are now "kept by the same rule" (previously "each kept
  only by the same CV rule"), and the error analysis looks "first at lost content, then residual chrome".
- **A new Step C was added:** an answer-level noise-versus-content test on CRAG split 0 only, which decides
  whether `coverage` should be the default.

## Rule as rewritten

The rewritten section, copied on 2026-12-08 from the private plan file (unchanged since the rewrite; one operational sentence removed and marked in brackets):

> ## Pre-freeze improvement window (decided 2026-11-01)
>
> Author's priority: get the tool to human raters as soon as possible. Our-side dates are ignored; the author adds time as needed. Freeze comes when Steps A to C are done. Allowed evidence: strict dev CV and CRAG split 0 only. Never WCXB test, the fresh sets, the human set or CRAG split 1.
> Goal: remove noise without losing useful content; for RAG, noise that does not change an answer is better than lost content.
> Step A: validate every rule group and detector on strict dev CV (`poc/ablation_cv.py`); also test the stacked model. A group is dropped if removing it does not lower mean F1 (delta at or above 0) and does not raise the without-snippet rate. Stacked model ships only if its F1 interval is above zero, with size and speed acceptable.
> Step B: error analysis of the 40 worst dev pages against Trafilatura, looking first at lost content, then residual chrome. Generic fixes only, kept by the same rule.
> Step C: noise versus content test at answer level on CRAG split 0 only, after confirming the meaning of `split`: same questions and pages through MarkItDown, ChromeRAG precision, balanced and coverage, and Trafilatura. Measures accurate, missing and wrong answers. Decides whether `coverage` should be the default. [One operational sentence removed on 2026-12-08.] Split 1 stays locked for P10.

The editor can inspect the plan file and the session log on request.
