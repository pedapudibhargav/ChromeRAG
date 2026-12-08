# Checks for the second review round

Checks fixed in `../../PROTOCOL.md` (amendment "checks for the second review round", 2026-12-07).

## Check 3

Output identity across versions. Script: `poc/version_identity.py`; result: `version_identity.json` (sha256 hashes
and counts only, no HTML or Markdown). Tags `v0.1.5` and `v0.1.6` and release candidate 0.1.7 (commit `d564007`)
were each run from their own `src/` with the command line on the same inputs: the 511 WCXB test pages and the 75
human-set pages (saved HTML, extracted without a URL).

- `extract` (balanced): Markdown byte-identical across 0.1.5, 0.1.6 and 0.1.7 on all 511 WCXB test pages and all 75
  human-set pages.
- `batch` without a site model on the 511 WCXB test pages (`--no-learn` for 0.1.5 / 0.1.6, the default for 0.1.7):
  byte-identical on all 511, and identical to 0.1.7 `extract`.
- Effect of the default change (0.1.5 / 0.1.6 default `batch`, which learns a site model, against the 0.1.7 default):
  0 of 511 pages differ. On this set the old default never applied a site model (0 pages with a learned model,
  0 STCE removals): the test pages come from many sites with too few pages per site group (STCE needs at least 5),
  so this set cannot show what the change does on multi-page crawls of one site.
- 0.1.7 `batch --no-learn` (deprecated, no effect) equals its default, and 0.1.7 `batch --learn` equals the 0.1.6
  default, on all 511 pages.
