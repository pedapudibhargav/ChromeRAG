# Release checks for 0.1.9

Made on 2026-12-28, before the version number was raised, so `chromerag_version` in these files still reads 0.1.8; the
`label`, `commit` and `src_sha256` fields say what was measured. Only counts, hashes and text written for the checks are
stored here: no third-party HTML or Markdown.

| File | What it shows | How it was made |
|---|---|---|
| `version_identity.json` | `chromerag extract` gives byte-identical Markdown in 0.1.8 and 0.1.9 on the 511 WCXB test pages and the 75 human-set pages, and `chromerag batch` (no site model) on the 511: no page differs | `python scripts/version_identity_019.py --wcxb-root data/wcxb --human-bundle <bundle_full.json> --out ...` |
| `nonlatin_0.1.8.json`, `nonlatin_0.1.9.json` | Which paragraphs and list items of small synthetic pages (seven non-Latin-script languages and English) survive, before and after the change to the micro-leaf pass | `PYTHONPATH=<src of the version> python scripts/nonlatin_check.py --out ...` |
| `chunk_sizes.json` | Words per chunk of `chunks()` on the 511 WCXB test pages | `PYTHONPATH=src python scripts/chunk_sizes_019.py --wcxb-root data/wcxb --out ...` |
| `forum_recall.json` | Recall, precision and F1 on the 51 forum pages, summarized from the published 0.1.5 per-page rows | `python scripts/forum_recall.py --out ...` |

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

This is a behavior check on constructed pages. The text was not reviewed by native speakers, and the pages say nothing
about real sites. There is no labelled non-English evaluation. Known gaps in 0.1.9: the thin-input check still counts ASCII
words, so every non-Latin page here is flagged as thin; and `chunks()` counts words by spaces.

The results in the SoftwareX paper are for version 0.1.5 (`evaluations/2026-11-final/`).
