# Release checks for 0.1.8

0.1.8 adds integrations (Open WebUI loader, MCP server, Haystack converter, MarkItDown plugin, `chromerag.fetch`).
These checks show that extraction is unchanged and measure output size. Only hashes, counts and totals are stored
here: no HTML and no Markdown.

| File | What it shows | How it was made |
|---|---|---|
| `version_identity.json` | `chromerag extract` and `chromerag batch` (no site model) give byte-identical Markdown in 0.1.5, 0.1.7 and 0.1.8 on the 511 WCXB test pages; `extract` also on the 75 human-set pages | `poc/version_identity_018.py` (worker of `poc/version_identity.py`), tags `v0.1.5` and `v0.1.7` against the 0.1.8 tree |
| `output_size.json` | Characters and words of ChromeRAG, Trafilatura, MarkItDown, markdownify and html2text output on the 511 WCXB test pages; tokens estimated as characters / 4 | `python poc/output_size.py --wcxb-root data/wcxb` |

The results in the SoftwareX paper are for version 0.1.5 (`evaluations/2026-11-final/`).
