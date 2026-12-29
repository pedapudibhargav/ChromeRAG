# Release checks for 0.1.9

Made on 2026-12-28 with the version number at 0.1.9. The `commit` and `src_sha256` fields name the exact code. Only counts,
hashes, page ids and text written for the checks are stored here: no third-party HTML or Markdown.

| File | What it shows | How it was made |
|---|---|---|
| `version_identity.json` | `chromerag extract` gives byte-identical Markdown in 0.1.8 and 0.1.9 on the 511 WCXB test pages and the 75 human-set pages, and `chromerag batch` (no site model) on the 511: no page differs | `python scripts/version_identity_019.py --wcxb-root data/wcxb --human-bundle <bundle_full.json> --out ...` |
| `page_compare.json` | Thin-page flag and Markdown of 0.1.8 and 0.1.9 on all 511 test and 1,497 development pages: no flag changes on either split, no Markdown changes on the test pages, and 4 development pages give more text | `python scripts/page_compare_019.py --wcxb-root data/wcxb --out ...` |
| `nonlatin_0.1.8.json`, `nonlatin_0.1.9.json` | Which paragraphs, list items and short forum posts of small synthetic pages (non-Latin-script languages and English) survive, before and after the change to the micro-leaf pass | `PYTHONPATH=<src of the version> python scripts/nonlatin_check.py --out ...` |
| `chunk_sizes.json` | Words per chunk of `chunks()` on the 511 WCXB test pages | `PYTHONPATH=src python scripts/chunk_sizes_019.py --wcxb-root data/wcxb --out ...` |
| `FORUMS.md`, `forum_comparison.json` | The 51 WCXB forum pages: ChromeRAG 0.1.5 against Trafilatura with comments on, overall and by platform (losses included), and against rs-trafilatura. Post hoc, from published per-page rows; the test split was consulted during development | `python scripts/forum_comparison.py --out-dir ...` |

## Kept characters on the synthetic pages

Four pages per language: long paragraphs, one-sentence paragraphs, a list, and a mix of all three with a menu and footer.

| Language | 0.1.8 | 0.1.9 |
|---|---:|---:|
| Chinese | 12% | 100% |
| Japanese | 0% | 100% |
| Korean | 12% | 100% |
| Russian | 11% | 100% |
| Hindi | 11% | 100% |
| Arabic | 11% | 100% |
| Thai | 13% | 99% |
| English (control) | 96% | 96% |

What 0.1.8 kept in these languages is mainly the one long paragraph of the list page: the pass never drops an element that
holds more than 40% of the page's words. This explains why a simple page with a few long paragraphs can come through
intact while others lose almost everything.

## Short forum posts

Synthetic threads whose posts have 3 to 8 words (3 to 12 characters in Chinese, Japanese and Thai), in five page shapes with 22
posts in all per language. In four of the shapes the post text sits in a `<p>` (17 posts); in the fifth it sits directly
in a `<div>` (5 posts), which the pass never touched.

| Language | Posts kept, 0.1.8 | Posts kept, 0.1.9 |
|---|---:|---:|
| Chinese, Japanese, Korean, Russian, Hindi, Arabic (each) | 5 of 22 | 22 of 22 |
| Greek | 5 of 22 | 21 of 22 |
| Thai | 5 of 22 | 18 of 22 |
| English (control) | 22 of 22 | 22 of 22 |

With 0.1.8 no post in a `<p>` is kept in any of the eight languages, and on the `forum-plain` page the English copyright
line is the only page text left below the title. With 0.1.9 no page in the check ends that way. Posts still lost: the Thai
post "วัดโซ่" (6 letters and marks; the limit is 8, in every script, so English "Thanks!" is dropped too), and one Greek
post in the two-post thread, which the learned filter drops, not this pass.

This is a behavior check on constructed pages. The text was not reviewed by native speakers, and the pages say nothing
about real sites. There is no labelled non-English evaluation. Unlinked menu, share and
footer text in these languages is now often kept as well, because the rules that remove it look for English words; the pages
here do not measure that. `chunks()` still counts words by spaces.

## Thin-page flag

Every five non-ASCII letters count as one word, and a Chinese, Japanese or Korean character counts as three letters. With 0.1.8
every non-Latin page of the check was flagged as thin. With 0.1.9 the longer pages are not, and very short ones still are, as
in English. Six pages just under the limits are still flagged although the same page in English is not: the Chinese, Arabic and
Thai list pages and three Thai forum threads (`thin_input_flag` in the `nonlatin_*.json` files; tests in `tests/test_input_quality.py` cover a real page and an
empty shell in Chinese, Russian, Hindi and Thai).

## Checks run on 2026-12-28

On commit `42786af`, whose source code is the source code of this release. macOS, Python 3.14.7 unless stated.

| Check | Result |
|---|---|
| Tests (`pytest`), in five parts | 463 passed, 5 skipped |
| Tests on Python 3.12.15, wheel installed with its dependencies from a package mirror, without `tests/test_robustness.py` | 428 passed, 27 skipped |
| `ruff check .` | no findings |
| `python -m build` | `chromerag-0.1.9.tar.gz` and `chromerag-0.1.9-py3-none-any.whl` |
| `twine check` | both files pass |
| `scripts/readme_smoke.sh` on that wheel | passes; dependencies came from an existing environment, not a fresh download |
| Identity with 0.1.8 | 511 of 511 (`extract`), 75 of 75 (human set), 511 of 511 (`batch`) |

In one of the parallel test runs, one part passed all its tests and Python then aborted while shutting down
(`libc++abi: ... recursive_mutex lock failed`). It did not happen in six repeats of that part, three alone and three in parallel.
The cause is not known.

The results in the SoftwareX paper are for version 0.1.5 (`evaluations/2026-11-final/`).
