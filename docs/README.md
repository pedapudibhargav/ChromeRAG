# Older results and notes

The website is built from [`site/`](../site/README.md). This folder keeps what the site still serves at its old
addresses, and notes.

| File | Content |
|---|---|
| [`results-v0.1.4.html`](results-v0.1.4.html) | The former one-page site, reduced to the version 0.1.4 results. They are superseded, kept for the record and not indexed by search engines. The page reads its tables from `data/`. |
| `data/` | Result files of version 0.1.4 |
| [`trafilatura_notes.md`](trafilatura_notes.md) | Notes on ideas adapted from Trafilatura |

| File in `data/` | Written by |
|---|---|
| `corpus_comparison_report.json`, `corpus_comparison_summary.md` | `python -m poc.run_corpus_comparison` |
| `leaderboard.json` | `python -m poc.export_site_results` (compact copy of the report summary) |
| `final_results.json` | `python -m poc.export_final_results` |
| `corpus_revalidation.json` | `python scripts/revalidate_corpus.py` |
| `retrieval_eval_report.json` | `python -m poc.run_retrieval_eval` |
| `stce_eval_report.json`, `stce_eval_stce_crawl_report.json` | `python -m poc.run_stce_eval [--raw data/stce_crawl]` |
| `stce_summary.json` | `python -m poc.export_site_results` (the STCE reports without per-page rows) |
| `test_report.json` | saved pytest report, no longer updated |

The current results are in `evaluations/2026-11-final/`.
