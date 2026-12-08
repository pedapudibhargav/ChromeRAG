# Second review round: checks 1, 2 and 3 (2026-12-07)

Plan: `evaluations/2026-11-final/PROTOCOL.md`, section "Amendment: checks for the second review round (2026-12-07)", committed in `a35d389` before any run. Harness: `poc/round2_checks.py`. Each result file is written once (`write_once`); a rerun refuses to overwrite.

Run on 2026-12-07 (20:22 to 20:23 -08:00) at repository head `a35d389`, with the harness not yet committed; after the runs only the text of the `ledger` subcommand changed. Python 3.14.7, Trafilatura 2.2.0, lxml 6.1.3. ChromeRAG Markdown from `git archive v0.1.5 src` (model sha256 `2e2fecb9…`); the 0.1.6 sample from `git archive v0.1.6 src`. The worktree's own `src/` equals tag v0.1.6 and is not imported.

## Commands

```
M=<main checkout>; R=$M/private/softwarex/revision-1/raters/author_only_final; S=<scratch>
python -m poc.round2_checks trafilatura-wcxb --wcxb-root $M/data/wcxb --outputs-dir $S/traf_wcxb \
    --out evaluations/2026-11-final/results/round2_checks/trafilatura_comments_wcxb.json --workers 8
python -m poc.round2_checks trafilatura-human --bundle $R/bundle_full.json --key $R/key.json --outputs-dir $S/traf_human \
    --out evaluations/2026-11-final/results/round2_checks/trafilatura_comments_human_set.json
python -m poc.round2_checks ledger --result evaluations/2026-11-final/results/round2_checks/trafilatura_comments_wcxb.json
git archive v0.1.5 src | tar -x -C $S/export_v0.1.5     # likewise v0.1.6
PYTHONPATH=$S/export_v0.1.5/src:. python -m poc.round2_checks chromerag-md --expect-src $S/export_v0.1.5/src \
    --expect-version 0.1.5 --src-label "git archive v0.1.5 src (scratch export)" --wcxb-root $M/data/wcxb \
    --bundle $R/bundle_full.json --key $R/key.json --outputs-dir $S/md_015 --workers 8
PYTHONPATH=$S/export_v0.1.6/src:. python -m poc.round2_checks chromerag-md --expect-src $S/export_v0.1.6/src \
    --expect-version 0.1.6 --src-label "git archive v0.1.6 src (scratch export)" --wcxb-root $M/data/wcxb \
    --bundle $R/bundle_full.json --key $R/key.json --outputs-dir $S/md_016_sample --sample 40 --workers 8
python -m poc.round2_checks chunks --md-dir $S/md_015 --md-dir-016 $S/md_016_sample \
    --out evaluations/2026-11-final/results/round2_checks/chunk_integrity.json
```

Intervals: `poc.revision_rows.paired` (sites by registrable domain, 444 on the test split, 5,000 draws, numpy `default_rng(0)`). Sample for the 0.1.6 check: `random.Random(0)`.

## Files

- `trafilatura_comments_wcxb.json` (check 1, 511 test pages). Trafilatura 2.2.0 with the reported arguments except `include_comments=True`. `reproduction_check`: the reported comments-off row, run through `poc.revision_rows._trafilatura` in the same pass, gives F1 0.8596 (unrounded value equal to the saved one), 0 pages different from the saved P07 rows, the same output digest as the 20 November extraction, and the saved balanced minus Trafilatura interval at 4 decimals. The run stops before writing if the F1 or page check fails. Also holds `summary`, `paired` (balanced stripped and raw minus comments-on; comments-on minus comments-off), `per_type`, `context_saved_comments_off_per_type` (from the saved P07 rows only), `forum_platform_groups` and per-page `rows`. ChromeRAG rows are the saved P07 rows (not rerun). Forum groups use the saved page-to-platform assignment of `posthoc_round2/round2_posthoc.json` under the published rule and the first rule version (Vanilla not seen). Both reproduce the recorded comments-off figures exactly (see the `reproduction_*` keys).
- `trafilatura_comments_human_set.json` (check 1, human set). 75 distinct pages: the 80 bundle items without the 5 repeats. Input is the sanitized rater copies (`page_html` of the rating bundle), with the url from `human_set/corpus_pages.json`. The original HTML of the rated pages was not retained. The file gives word counts with comments off and on, and the share of the comments-on words (multiset, `\w+` lower-cased) present in each rated output, for all pages, the 10 forum pages and the rest. There are no verdicts and no text. `harness_check_*` gives the share of the comments-off words found in the rated Trafilatura output, which shows how close the sanitized rater copies come to the rated run.
- `chunk_integrity.json` (check 2). `chunk_markdown` of tags v0.1.5 and v0.1.6, loaded from `git show <tag>:src/chromerag/chunking.py`, applied to the 0.1.5 balanced Markdown (url given) of the 511 test pages and the 75 human-set pages (made from the sanitized rater copies). The 0.1.5 test Markdown has the same digest as the saved P07 extraction. 0.1.6 Markdown is byte-identical to 0.1.5 on the seeded sample (40 test and 10 human pages). For each version the file gives pages and words lost, extra or out of order against the non-heading words of the chunker's own block parser. That parser is identical in both tags, and the file checks that it drops nothing but heading lines. Affected pages are listed.

The held-out ledger (`../held_out_runs.jsonl`) has one row for the check-1 run on the test split (run id `6000442f…`). Check 2 reads the test HTML but no reference text, and gets no ledger row.

## jusText empty outputs (Reviewer 5, point 8)

`justext_empty_pages.json` (script `poc/round2_justext_note.py`, run 2026-12-07). jusText 3.0.2 as in the reported row (`poc.revision_rows._justext`: English stop list, default parameters) on the 511 test pages. The outputs reproduce the saved run (`revision_rows/p13_justext.json`, same output digest), and 48 are empty, as reported. For each empty page the file gives the page type, the WCXB `spa` flag, the `<html lang>` attribute, the word counts with relaxed thresholds and without a stop list, and whether the reference is empty (from the saved per-page F1). No reference text is used and nothing is scored, so the run has no ledger row. No page text or HTML is stored.

```
PYTHONPATH=src:. python -m poc.round2_justext_note --wcxb-root $M/data/wcxb \
    --out evaluations/2026-11-final/results/round2_checks/justext_empty_pages.json
```

## Check 3

Output identity across versions. Script: `poc/version_identity.py`; result: `version_identity.json` (sha256 hashes
and counts only, no HTML or Markdown). Tags `v0.1.5` and `v0.1.6` and release candidate 0.1.7 (commit `d564007`)
were each run from their own `src/` with the command line on the same inputs (the released tag `v0.1.7`, commit `5deb9f2`, has the same `src/` and `pyproject.toml` as `d564007`: `git diff d564007 v0.1.7 -- src/ pyproject.toml` is empty): the 511 WCXB test pages and the 75
human-set pages (the sanitized rater copies, `page_html` of the rating bundle, as in check 1, extracted without a URL).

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

## Chunk sizes (Reviewer 6, point 3)

`chunk_sizes.json` (script `poc/round2_chunk_sizes.py`, run 2026-12-08 UTC). Adds chunk counts and words per chunk (mean, median, 10th and 90th percentile, min, max) to check 2. The script extracts the balanced Markdown with the package in `src/` (0.1.7) and stops unless the Markdown digests equal the 0.1.5 digests recorded in `chunk_integrity.json`; it then applies the v0.1.5 and v0.1.6 chunkers (`git show <tag>:src/chromerag/chunking.py`) and stops unless the chunk counts equal those in `chunk_integrity.json`. Human-set pages are the sanitized rater copies. Only counts are stored. Nothing is scored, so there is no ledger row.

```
PYTHONPATH=src:. python -m poc.round2_chunk_sizes --wcxb-root $M/data/wcxb --bundle $R/bundle_full.json --key $R/key.json \
    --out evaluations/2026-11-final/results/round2_checks/chunk_sizes.json
```

## Non-English synthetic pages (Reviewer 5, point 8)

`nonenglish_synthetic.json` (script `poc/round2_nonenglish.py`, run 2026-12-08 UTC with ChromeRAG 0.1.7, whose extraction is byte-identical to 0.1.5 on the test and human sets, check 3). Five synthetic pages (German, Russian, Hindi, Chinese, English control), written for this check and stored in the script, are extracted in `balanced` and `coverage` mode and with the Trafilatura-style rules, only their micro-leaf pass (`trafilatura_micro`, added to the script on 2026-12-08), the YAML rules (CLI `--no-rules`) or the learned filter switched off. The file holds Markdown word counts, Markdown hashes and warnings. It is a behavior check on constructed pages, not an evaluation.

```
PYTHONPATH=src:. python -m poc.round2_nonenglish --out evaluations/2026-11-final/results/round2_checks/nonenglish_synthetic.json
```

## Languages of the test pages (Reviewer 5, point 8)

`test_languages.json` (script `poc/round2_test_languages.py`, run 2026-12-08 UTC). For the 511 WCXB test pages: the primary subtag of `<html lang>` and the share of non-Latin letters in the visible text (script, style, noscript and template removed). Result: `en` 485, no attribute 26; 0 pages above 30% non-Latin letters (largest 1.9%). Only counts and page ids are stored; nothing is scored, so there is no ledger row.

```
PYTHONPATH=src:. python -m poc.round2_test_languages --wcxb-root $M/data/wcxb \
    --out evaluations/2026-11-final/results/round2_checks/test_languages.json
```

## STCE on multi-page crawls with 0.1.7 (Reviewer 5, point 5; Limitation vii)

`stce_crawl_0.1.7.json` (script `poc/run_stce_eval.py`, run 2026-12-08 UTC with ChromeRAG 0.1.7 at commit 024ac54; post hoc, not pre-registered). The 0.1.4 STCE crawl benchmark (`docs/data/stce_eval_stce_crawl_report.json`) rerun unchanged on the same 1,791 locally saved pages from 125 documentation-site groups; no page was fetched. Balanced F on 1,727 scoreable pages: 0.868 without and 0.867 with the site model (0.1.4: 0.866 and 0.867); site-repeated text 1.9% of output in both. Scores are anchor-based proxies, not human-reviewed references. The file wraps the script's report, with the local input path shortened to `data/stce_crawl`.

```
PYTHONPATH=src:. python -m poc.run_stce_eval --raw data/stce_crawl
```
