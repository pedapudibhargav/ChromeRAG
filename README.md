# ChromeRAG

[![PyPI](https://img.shields.io/pypi/v/chromerag.svg)](https://pypi.org/project/chromerag/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE.txt)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![ci](https://github.com/pedapudibhargav/ChromeRAG/actions/workflows/ci.yml/badge.svg)](https://github.com/pedapudibhargav/ChromeRAG/actions/workflows/ci.yml)
[![Results](https://img.shields.io/badge/results-0.1.5%20evaluation-2a78d6.svg)](evaluations/2026-11-final/)
[![DOI](https://zenodo.org/badge/1378773845.svg)](https://doi.org/10.5281/zenodo.22970289)

**ChromeRAG turns web pages into clean, RAG-ready Markdown and heading-aware chunks.**
It removes most navigation, footers, cookie banners, share strips and other site chrome, and aims to keep the main
content.
It is a Python library and command-line tool (HTML in, Markdown out), **not a Chrome extension**.

```bash
pip install chromerag
```

This runs as it is, with no file to download first:

```python
from chromerag import ChromeRAG

html = """<html><head><title>Backup guide</title></head><body>
<nav><a href="/">Home</a> <a href="/pricing">Pricing</a> <a href="/login">Log in</a></nav>
<div class="cookie-banner">We use cookies. <button>Accept all</button></div>
<main><h1>Backup guide</h1>
<p>The backup tool copies your project folder to a second disk every night and keeps the last thirty copies.</p>
<h2>Restore a file</h2>
<p>Open the backup list, choose a date, and press Restore. The file returns to its original folder.</p>
<table><tr><th>Plan</th><th>Copies kept</th></tr><tr><td>Team</td><td>30</td></tr></table>
</main><footer>Example Inc. <a href="/privacy">Privacy policy</a></footer></body></html>"""

result = ChromeRAG().extract(html, url="https://example.com/backup")
print(result.markdown)   # front matter, both paragraphs and the table; no menu, cookie banner or footer
print(result.chunks())   # chunks with heading paths, ready to embed
```

For a page of your own, save it first (ChromeRAG does not download pages in `extract`), then run the command line:

```bash
curl -L -o page.html "https://example.com/page"
chromerag extract page.html --url "https://example.com/page" -o page.md
```

**What to expect**

* **Forum threads are where it helps most.** On the 51 forum pages of the WCXB test split, ChromeRAG 0.1.5 keeps 93% of
  the reference words and Trafilatura 2.2.0 with comments keeps 78%; F1 is higher by 0.103 (95% CI
  [+0.053, +0.165]). Limits: the gain is shown mainly on forum software seen in training, the test split was consulted during development, and
  rs-trafilatura is level on F1 on these pages (+0.029 [−0.042, +0.126]) with higher precision. ChromeRAG scores lower than
  Trafilatura on the few Vanilla, wpForo, inSided, Invision and Khoros pages (one or two each)
  ([by platform](evaluations/2026-12-release-0.1.9/FORUMS.md)).
* **On other pages, do not expect a gain over Trafilatura.** Trafilatura is slightly ahead on articles and about 2.8
  times faster (median 14 ms against 40 ms per page); see [How it compares](#how-it-compares-wcxb-test-split-511-pages).
* **English only, as far as anything is measured.** The model was trained mostly on English pages and there is no labelled
  evaluation in any other language. Up to 0.1.8, most text in non-Latin scripts was deleted by default; 0.1.9 keeps it on
  small synthetic pages (see [Frequently asked](#frequently-asked)).
* **Output size:** about 60% fewer tokens than MarkItDown and about 4% more than Trafilatura on the same 511 pages (estimated
  as characters / 4).
* **CPU only:** NumPy inference, no GPU, no API key, no model download, and no network access in the library call.
* **Chunks** aim at 180 words at most, but a paragraph, code block or table is never cut and short sections are merged in:
  533 of 6,007 chunks on those pages are longer, the longest 5,190 words (516 up to 0.1.8,
  as in the paper; kept heading lines add words) ([data](evaluations/2026-12-release-0.1.9/chunk_sizes.json)).

Integrations: [LangChain, LlamaIndex](#use-it-in-a-rag-pipeline), [Haystack](#haystack),
[Open WebUI](#open-webui-external-web-loader), [MCP](#mcp-server-chromerag-mcp) and
[MarkItDown](markitdown-chromerag/) (plugin).

**Using ChromeRAG? [Tell us](https://github.com/pedapudibhargav/ChromeRAG/issues/new?template=using-chromerag.yml)**
(a two-minute form), or add your organisation to [`ADOPTERS.md`](ADOPTERS.md).

### Before and after, on a public page

The [Read the Docs tutorial](https://docs.readthedocs.com/platform/latest/tutorial/index.html) (stored snapshot,
page 5446 of the WCXB test split, which ChromeRAG was not trained on; Read the Docs documentation, MIT licence).
A plain converter such as MarkItDown 0.1.7 keeps the whole page, so its Markdown has more than 100 lines of logo and
sidebar menu before the first heading:

```markdown
[![Logo](../_static/logo.svg)](../index.html)

Getting started

* Tutorial
  + [Preparing your repository on GitHub](#preparing-your-repository-on-github)
  + [Creating a Read the Docs account](#creating-a-read-the-docs-account)
  + [Importing the project to Read the Docs](#importing-the-project-to-read-the-docs)
  ...
```

ChromeRAG 0.1.6 (`balanced`) starts with the page's metadata as YAML front matter and then the tutorial itself:

```markdown
---
url: https://docs.readthedocs.com/platform/latest/tutorial/index.html
title: Read the Docs tutorial — Read the Docs user documentation
type: Article
---

# Read the Docs tutorial

In this tutorial you will learn how to host a public documentation project on Read the Docs Community.
```

Word counts on this page: MarkItDown 4,205, ChromeRAG 2,674, Trafilatura 2.2.0 2,622. The page shows what a plain
converter leaves in; it does not show a lead over other extractors. Word F1 here is 1.000 for rs-trafilatura, 0.993 for
Trafilatura, 0.975 for ChromeRAG and 0.762 for MarkItDown.

### How it compares (WCXB test split, 511 pages)

Word-level F1 against WCXB's human-reviewed main content, all from
[`evaluations/2026-11-final/`](evaluations/2026-11-final/) (details and confidence intervals in
[Results](#results-version-015)). Trafilatura 2.2.0 and rs-trafilatura 0.1.1 were scored in the same harness on the
same HTML.

| Tool | F1 |
|---|---:|
| rs-trafilatura 0.1.1 | 0.891 |
| **ChromeRAG 0.1.5 balanced** (front matter removed before scoring) | **0.884** |
| ChromeRAG 0.1.5 balanced, raw default output | 0.853 |
| Trafilatura 2.2.0 | 0.860 |
| MarkItDown 0.1.7 | 0.540 |

* **Ties:** ChromeRAG and rs-trafilatura tie (difference +0.007 to rs-trafilatura, 95% CI [−0.013, +0.025]).
  The raw default output ties Trafilatura (−0.006 [−0.022, +0.010]).
* **By page type against Trafilatura:** ChromeRAG is ahead on forums (+0.149 [+0.092, +0.230]; +0.103
  [+0.053, +0.165] against Trafilatura with comments), shown mainly on forum software seen in training; documentation,
  service, listing, product and collection pages are ties (intervals include zero); Trafilatura is ahead on
  articles (−0.012 [−0.024, −0.001]).
* **Output size (0.1.8, same 511 pages):** ChromeRAG's Markdown, front matter included, is about 60% smaller than
  MarkItDown's (median −61% per page, smaller on 505 of 508 pages) and about 4% larger than Trafilatura's; tokens
  estimated as characters / 4 ([`poc/output_size.py`](poc/output_size.py),
  [results](evaluations/2026-12-release-0.1.8/output_size.json)). Smaller is not shown to be better: a GPT judge slightly
  preferred MarkItDown's output on 296 other pages (143 wins for ChromeRAG, 151 losses, 2 ties; net −0.027
  [−0.139, +0.081]).
* **Caveats:** the WCXB test split was consulted while versions 0.1.3 and 0.1.4 were developed, so it is not clean
  held-out evidence. These scores come from ChromeRAG's harness; do not compare them with the figures in WCXB's own
  README, which used a different Trafilatura version.
<!-- TODO(benchmark): the gap between this harness's Trafilatura score (0.860, version 2.2.0) and the figure in
WCXB's README is not fully reconciled yet (baseline reconciliation work in progress). Do not add a cross-harness
comparison or a "beats" headline here until that work is finished and committed. -->

ChromeRAG's own strengths beyond F1: heading-path chunks with `embed_text`, Schema.org front matter, Markdown tables,
warnings for JavaScript shells, and loaders for common RAG frameworks.

**Paper:** B. C. Peddapudi, ChromeRAG: A learned boilerplate filter for web RAG ingestion, *SoftwareX* 37 (2027) 103360, [doi:10.1016/j.softx.2026.103360](https://doi.org/10.1016/j.softx.2026.103360)  
**Release:** [`v0.1.10`](https://github.com/pedapudibhargav/ChromeRAG/tree/v0.1.10) (evaluated code: [`v0.1.5`](https://github.com/pedapudibhargav/ChromeRAG/tree/v0.1.5); 0.1.6 only fixes `chunks()`; 0.1.7 makes site-template learning in `batch` opt-in; 0.1.8 adds integrations; 0.1.9 keeps non-Latin text and section headings in chunks; 0.1.10 fixes the address check of the servers; Markdown is byte-identical from 0.1.5 to 0.1.10 on the 511 test pages, so the 0.1.5 results apply) · DOI (all versions) [10.5281/zenodo.22970289](https://doi.org/10.5281/zenodo.22970289)  
**Author:** [Bhargava Chary Peddapudi](https://orcid.org/0009-0002-8523-8415)

---

## Install

Requires **Python 3.11+**. CPU only; no model downloads. Four direct dependencies (BeautifulSoup, lxml, PyYAML, NumPy).

```bash
pip install chromerag==0.1.10
chromerag --version          # chromerag 0.1.10
```

From source (adds tests and the benchmark baselines):

```bash
git clone https://github.com/pedapudibhargav/ChromeRAG.git
cd ChromeRAG
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev,baselines]"
ruff check .
pytest -q
```

The `ci` workflow runs `ruff check .` and `pytest -q` on Linux and Windows with Python 3.11 and 3.13 on every pull
request and on `main`; tests that need the WCXB data or optional integrations are skipped there. The `macos` workflow
runs them on macOS every week. The `pypi-smoke` workflow installs each release from PyPI on Linux and Windows and runs [`scripts/readme_smoke.sh`](scripts/readme_smoke.sh),
which follows the quick start below.

---

## Quick start

```python
from chromerag import ChromeRAG

result = ChromeRAG().extract(open("page.html", encoding="utf-8").read(), url="https://example.com/page")
print(result.markdown)              # RAG-ready Markdown with YAML front matter (always written; Schema.org fields when present)
for chunk in result.chunks():       # heading-aware chunks for a vector database
    vector_db.upsert(text=chunk.embed_text, metadata=chunk.to_dict())
```

The repository ships a small synthetic documentation site in [`examples/site/`](examples/): four pages that share a
header menu, cookie banner, sales call to action, footer and a repeated event paragraph inside `<main>`. Run these from
the repository root:

```bash
# 1) One page → Markdown (JSON-LD becomes YAML front matter, the plan table becomes a Markdown table;
#    --json-meta prints front matter, warnings, input quality and diagnostics as JSON on stderr)
chromerag extract examples/site/pricing.html -o out/pricing.md --priority balanced --json-meta

# 2) Chunks as JSON lines, each with heading_path and embed_text
chromerag extract examples/site/pricing.html --chunks

# 3) Optional: learn the site's repeated blocks from ≥3 pages, then batch-extract with the site model
chromerag learn examples/site -o out/site_chrome.json --min-pages 3
chromerag batch examples/site -o out/batch --chrome-model out/site_chrome.json
```

`out/pricing.md` starts with the front matter (`title: Plans and pricing`, `type: TechArticle`, …), then the page
title, the intro paragraph and the plan table (`| Team | 20,000 | 49 |`); the menu, cookie banner, call to action,
event paragraph and footer are gone. The pricing page gives one chunk with `heading_path`
`["Plans and pricing"]`: the short intro and the "Reference table" section are merged, and `## Reference table` stays
in the chunk's text. (Up to 0.1.8, and in the paper's Section 3.1, the path is `["Plans and pricing", "Reference table"]`
and the heading line is missing from the text.)

`learn` finds six chrome signatures in one site group (`docs.example.com/docs`); `batch` writes
`out/batch/<page>/chromerag.md` plus `out/batch/batch_summary.json`. In version 0.1.4 the learned filter kept the
repeated event paragraph and only the site model removed it. The 0.1.5 filter already removes it from every page, so
`batch` gives byte-identical Markdown with and without the site model on this example. The site model (STCE) helps
only when a template block reads like content to the filter; it is optional and off unless a site model is given
(`--chrome-model`) or `batch --learn` learns one from the input pages (five or more pages per site group). It showed
no measured benefit with version 0.1.4 (see [Earlier evaluations](#earlier-evaluations-v014-superseded)) and again in
a rerun of the same crawl benchmark with 0.1.7 (supplement Table S11), so since 0.1.7 `batch` no longer learns by default; `--no-learn` is still accepted, prints a deprecation warning and does nothing.

Priorities: `precision` (strip more) · `balanced` (default) · `coverage` (keep more).

### Thin / JavaScript-shell input

ChromeRAG does not execute JavaScript. Unrendered single-page-application shells produce a warning on stderr (and in
`result.warnings`); render them with Playwright/Puppeteer first.

```bash
echo '<html><body><div id="root"></div><script src="app.js"></script></body></html>' > spa.html
chromerag extract spa.html -o out/spa.md                  # prints WARNING, exits 0
chromerag extract spa.html -o out/spa.md --fail-on-thin   # prints WARNING, exits 3
```

### Python options

```python
from chromerag import ChromeRAG, PipelineConfig, ContentPriority

cfg = PipelineConfig.from_priority(ContentPriority.BALANCED)
result = ChromeRAG(config=cfg).extract(html, url="https://docs.example.com/docs/pricing")

print(result.front_matter)    # dict
print(result.tokens_estimate)
print(result.warnings)        # e.g. JS shell → render with Playwright first
print(result.diagnostics)     # rules that fired, tables rescued, per-page confidence estimate
```

Learn-then-extract from Python: `chromerag.learn_then_extract([BatchPage(html=..., url=..., page_id=...)], learn=True)`
(`from chromerag.batch import BatchPage`; without `learn=True`, the default since 0.1.7, no site model is learned), or `models = load_chrome_models(path)` and
`ChromeRAG(site_chrome=models["docs.example.com/docs"])`. Command-line switches: `--no-rules`, `--no-schema`, `--no-tables` (drop tables), `--no-stce`,
`--links` (keep link targets), `--table-format linearized` (key-value rows instead of Markdown tables). Every stage
can be switched off in `PipelineConfig` (`enable_lbc`, `enable_rules`, `enable_generic_chrome`, `enable_chrome_prune`,
`enable_trafilatura_rules`, `enable_lbc_structure_rules`, `enable_lbc_stage2`, `lbc_rescue_tables`,
`lbc_rich_collapsed_retry`), and every generic chrome detector has its own flag (`chrome_drop_toc`,
`chrome_drop_comments`, `chrome_drop_cta`, `chrome_drop_share`, `chrome_drop_newsletter`, `chrome_drop_author_bio`,
`chrome_drop_nav_misc`, `chrome_trim_tail`, `chrome_drop_attr_junk`; `chrome_drop_pager` and `chrome_drop_related`
are off by default since 0.1.5).

### Use it in a RAG pipeline

```python
# LangChain:  pip install "chromerag[langchain]"
from chromerag.integrations.langchain import ChromeRAGLoader
docs = ChromeRAGLoader(["pages/pricing.html"], urls={"pages/pricing.html": "https://example.com/pricing"}).load()

# LlamaIndex: pip install "chromerag[llamaindex]"
from chromerag.integrations.llamaindex import ChromeRAGReader
docs = ChromeRAGReader().load_data(["pages/pricing.html"])
```

Front matter (title, type, lastUpdated, breadcrumb) becomes document metadata, so a text splitter copies it onto every chunk.

#### Haystack

`ChromeRAGToDocument` is a Haystack 2 component (`@component`, serializable with `to_dict`/`from_dict`), so it can
be added to any Haystack pipeline in place of Haystack's `HTMLToDocument` (which runs Trafilatura). It takes the
same inputs and gives the same output: `sources` (file paths or `ByteStream`), an optional `meta`, and `documents`.
One difference: the default `mode="chunks"` returns several `Document`s per page (heading-aware chunks), while
`mode="page"` returns one `Document` per page, as `HTMLToDocument` does.

```python
# pip install "chromerag[haystack]"
from haystack import Pipeline
from haystack.components.writers import DocumentWriter
from haystack.document_stores.in_memory import InMemoryDocumentStore
from chromerag.integrations.haystack import ChromeRAGToDocument

store = InMemoryDocumentStore()
pipeline = Pipeline()
pipeline.add_component("converter", ChromeRAGToDocument())          # one Document per heading-aware chunk
pipeline.add_component("writer", DocumentWriter(document_store=store))
pipeline.connect("converter.documents", "writer.documents")
pipeline.run({"converter": {"sources": ["pages/pricing.html"], "meta": {"url": "https://example.com/pricing"}}})
```

By default each `Document` is one chunk (about 180 words at most, unless a single paragraph, code block or table is longer)
whose content starts with its heading path, with `meta["heading_path"]` (a list), `meta["heading_path_text"]`,
`meta["chunk_index"]` and the page's front matter. `ChromeRAGToDocument(mode="page")` gives one `Document` per
page for your own splitter; `priority`, `embed_heading_path`, `max_words` and `skip_thin` are the other options.
As in `HTMLToDocument`, `meta["file_path"]` holds only the file name unless `store_full_path=True`, and empty or
unreadable sources are skipped with a warning.

### Open WebUI (External Web Loader)

[Open WebUI](https://github.com/open-webui/open-webui) can hand web pages to an external loader: it sends
`POST {"urls": [...]}` with `Authorization: Bearer <key>` and indexes the `[{"page_content", "metadata"}]` list it
gets back. `chromerag serve --openwebui` speaks that protocol: it fetches each URL, keeps the main content as
Markdown, and puts the title, description, page type and `source` URL in `metadata`. A URL that fails (timeout,
HTTP error, not HTML, no main content) is left out and logged; the other URLs in the request are still returned.

```bash
pip install "chromerag[ui,fetch]"
CHROMERAG_API_KEY=change-me chromerag serve --openwebui --host 0.0.0.0 --port 8080
```

Or with Docker, no local Python needed:

```bash
docker run -d --name chromerag -p 8080:8080 -e CHROMERAG_API_KEY=change-me python:3.12-slim sh -c 'pip install --no-cache-dir "chromerag[ui,fetch]" && chromerag serve --openwebui --host 0.0.0.0 --port 8080'
```

Then in Open WebUI, go to **Admin Panel → Settings → Web Search**, set **Web Loader Engine** to `external`, and fill
in the two settings:

| Open WebUI setting | Value | Environment variable |
|---|---|---|
| **External Web Loader URL** | `http://host.docker.internal:8080/` (Open WebUI in Docker) or `http://localhost:8080/` | `EXTERNAL_WEB_LOADER_URL` |
| **External Web Loader API Key** | the value of `CHROMERAG_API_KEY` | `EXTERNAL_WEB_LOADER_API_KEY` |

(`WEB_LOADER_ENGINE=external` selects the engine from the environment.) By default the server refuses URLs whose
host resolves to a private, loopback or link-local address, so it cannot be used to read internal services; add
`--allow-private-hosts` to load intranet pages. Proxy settings are ignored unless that option is given, because a
proxy would get around the check; the option turns the check off. Other options: `--priority`, `--timeout` (seconds to
wait for each connection attempt and each read, default 20; a whole page may take about three times as long),
`--max-urls` (per request); `GET /health` returns the version.

### MCP server (`chromerag-mcp`)

<!-- mcp-name: io.github.pedapudibhargav/chromerag -->

An MCP server on stdio with one tool, `fetch_clean`: give it a URL and it returns the page's main content as
Markdown (front matter first), with most navigation, footers, cookie banners and article comment sections removed. Use it in
place of a plain fetch tool when an agent reads documentation, forum threads or product pages. It needs no extra
package (it uses httpx when installed and the standard library otherwise).

```json
{
  "mcpServers": {
    "chromerag": { "command": "uvx", "args": ["chromerag", "mcp"] }
  }
}
```

After `pip install chromerag` the same server is `chromerag-mcp` (or `chromerag mcp`). Tool arguments: `url`,
optional `priority` (`precision`, `balanced`, `coverage`) and `max_chars` (default 40,000; 0 for no limit). Hosts
on private, loopback or link-local addresses are refused unless the server runs with `--allow-private-hosts` or
`CHROMERAG_ALLOW_PRIVATE_HOSTS=1`; proxy settings are ignored without it. JavaScript is not run, so single-page-application shells return a warning.

### Chunks for vector databases

`result.chunks()` splits the Markdown into chunks of about 180 words at most inside heading sections, but never cuts a
paragraph, code block or table, so a long one becomes one long chunk (and merging can add a few words): on the 511 WCXB test pages 533 of 6,007 chunks
(8.9%) exceed 180 words and the longest has 5,190 (516 chunks up to 0.1.8, as in the paper). Split those again if your embedding model has a length limit. The
effect of `chunks()` on retrieval has not been tested. A short section is merged into a neighbouring chunk; the merged chunk keeps each
section's heading as a Markdown heading line and its heading path names the section that holds all of them (before
0.1.9 the headings were dropped and the path named only one of the merged sections). In 0.1.5 a short section with no
neighbour to merge with is dropped and a merge can reorder text (both fixed in 0.1.6). Each chunk has the heading path
(page title → h2 → h3), its depth and `embed_text`, the body preceded by that path.

```python
for chunk in ChromeRAG().extract(html).chunks():
    # chunk.embed_text == "Page Title > Section > Subsection\n<body markdown>"
    vector_db.upsert(text=chunk.embed_text, metadata=chunk.to_dict())
```

### Frequently asked

**Does it need a model download or a GPU?** No. The model is a 152 KB array file inside the wheel.
**Does it run JavaScript?** No; it warns on unrendered shells. Render with Playwright first.
**When should I pick Trafilatura instead?** For plain news or blog articles Trafilatura is slightly better on WCXB
(0.952 against 0.940 word F1) and about 2.8 times faster. ChromeRAG's gain is largest on forums
(shown mainly on forum software seen in training), and it adds front matter, Markdown tables, chunks and input warnings.
**Does it handle non-English pages?** Not in any way we can vouch for: the training data are mostly English, several
cleaning rules look for English words, there is no language detection, and no labelled non-English evaluation exists.
Up to 0.1.8 a cleaning pass also deleted paragraphs and list items with fewer than 8 ASCII letters or digits, which is most
non-Latin text. Since 0.1.9 it counts letters of any script. On small synthetic pages in Chinese, Japanese, Korean, Russian,
Hindi, Arabic and Thai (four pages each), 0.1.8 kept 0–13% of the characters and 0.1.9 keeps 99–100%. On synthetic forum
threads with posts of 3 to 8 words (3 to 12 characters in Chinese, Japanese and Thai), in the same languages and Greek, 0.1.8 kept no post written in a `<p>`; 0.1.9
keeps all of them except the shortest Thai post and one Greek post in a two-post thread. As in English, a `<p>` with fewer
than 8 letters ("Thanks!") is still dropped (three characters are enough in Chinese, Japanese and Korean)
([0.1.8](evaluations/2026-12-release-0.1.9/nonlatin_0.1.8.json), [0.1.9](evaluations/2026-12-release-0.1.9/nonlatin_0.1.9.json)).
That shows the text is no longer deleted there; it says nothing about extraction quality on real pages. **Unlinked menu, share and footer text in these languages is now often kept too**, because the rules that remove it look for
English words. The paper describes the old ASCII rule. The thin-page check (`--fail-on-thin`, `skip_thin`) also works in any script
since 0.1.9: every five non-ASCII letters count as one word, and a Chinese, Japanese or Korean character counts as three letters.
Known gap: `chunks()` counts words by spaces, so Chinese, Japanese and Thai chunks can be long.
**How do I keep link URLs?** `PipelineConfig(include_links=True)` or `--links`.
**Can I trust the numbers?** The 0.1.5 numbers below come from a frozen tag (`freeze-0.1.5`) and the result files in
[`evaluations/2026-11-final/`](evaluations/2026-11-final/), with a ledger of the held-out runs. The WCXB test split
was consulted during earlier development and is reported as such.

---

## How it works

Six stages: input-quality gate → schema harvest → cleaning (YAML rules, generic chrome detectors, optional site
model) → chrome pruning → learned block filter → tables and Markdown. The learned filter splits the page into
*blocks* (paragraphs, headings, list items, tables, preformatted or loose text) and scores each with gradient-boosted
trees (300 trees of depth 6) over 535 features: its text, its position, its tree context, feature-hashed class and id
words of its ancestors and the heading above it. A block is kept when its score reaches the threshold of the chosen
priority: `coverage` 0.30, `balanced` 0.50, `precision` 0.70. The page title, headings above kept content and the lead
paragraph are kept; a table rescue keeps data tables under kept headings, and a retry in coverage mode handles
collapsed output (the richer collapse signal follows a design described for rs-trafilatura). 13 YAML rules (3 consent
managers, 2 share/related blocks, 8 rules adapted from Trafilatura's discard patterns, credited in `NOTICE`) and
generic detectors target in-page tables of contents, comment sections of articles, call-to-action buttons, share
strips, newsletter blocks, author boxes and footer-like page tails. A per-page F1 estimate below 0.70 raises a warning.

* The model is a 152,432-byte array file (`src/chromerag/assets/lbc_stage1.npz`) evaluated with NumPy only;
  scikit-learn is needed to retrain, not to run. Version 0.1.5 is trained on a strict subset of the public WCXB
  development folder: of its 1,473 pages with at least 30 reference words, the 139 that duplicate test pages and the 96
  whose registrable domain (Public Suffix List) occurs in the test split are removed, leaving 1,238 pages. A test asserts that no training domain is a test domain.
* A five-fold, domain-grouped ablation on those 1,238 pages
  ([`evaluations/2026-10-v0.1.3/strict_ablation_cv.json`](evaluations/2026-10-v0.1.3/strict_ablation_cv.json)) decided
  which components to drop: five Trafilatura-derived rule groups and 16 documentation-framework rules were dropped and
  the pager and related-post detectors switched off. Structure rules, table rescue and a few switches without a
  measured benefit (among them the consent rules) were kept and are listed in Table S5 of the supplement.
* Output keeps headings, bold and italic, inline code, fenced code blocks with their lines, ordered and nested lists
  and GitHub Markdown tables (up to 200 rows and 12 columns; larger tables become key-value rows, and a table is never
  split across chunks, so one large table forms one large chunk); link targets are omitted unless requested.

Retrain the shipped strict model (needs `pip install -e ".[train]"` and WCXB in `data/wcxb/`). From the repository root
with `PYTHONPATH=src:.`:

```bash
bash poc/rebuild_strict.sh          # full sequence: ids, feature table, 5 fold models, fit-all verify (byte-identical
                                    # to the shipped model), strict_dev_cv.json, ablation_cv, golden (long)
# Or step by step:
python -m poc.strict_split --write  # refreshes poc/wcxb_strict_train_ids.json
python -m poc.lbc_data --split dev  # -> data/outputs/lbc/lbc_strict.npz (default strict ids)
for k in 0 1 2 3 4; do
  python -m poc.train_lbc --data data/outputs/lbc/lbc_strict.npz --holdout-fold "$k" \
    --out-dir "data/outputs/lbc/cv/fold_$k"
done
python -m poc.train_lbc --data data/outputs/lbc/lbc_strict.npz --fit-all --out-dir data/outputs/lbc/verify_a
cmp data/outputs/lbc/verify_a/lbc_stage1.npz src/chromerag/assets/lbc_stage1.npz
python -m poc.update_strict_manifest --verify-npz data/outputs/lbc/verify_a/lbc_stage1.npz
python -m poc.run_strict_dev_cv --jobs 6
python -m poc.ablation_cv --no-cache --train-stack --jobs 6
python -m poc.golden --write
```

**WCXB data.** Get WCXB v1.0 (CC-BY-4.0, https://arxiv.org/abs/2605.21097) into
`data/wcxb/{dev,test}/{ground-truth/*.json,html/*.html.gz}`. Scores are computed on the Markdown body with ChromeRAG's
YAML front matter removed unless a row says "raw"; the front matter counts against precision because the reference
holds body text only.

---

## Results (version 0.1.5)

All numbers are read from the files in [`evaluations/2026-11-final/`](evaluations/2026-11-final/); supplementary
tables S1–S14 are in [`evaluations/2026-11-final/SUPPLEMENT.md`](evaluations/2026-11-final/SUPPLEMENT.md). The code
was frozen (tag `freeze-0.1.5`) before any held-out run of 0.1.5 code; the protocol, page list and rubric were tagged before the runs
they govern (`protocol-2026-11`, `protocol-2026-11a`, `pages-2026-11`, `rubric-2026-11`); the human page list changed
before rating (Table S6). Scripted runs are listed in
[`results/held_out_runs.jsonl`](evaluations/2026-11-final/results/held_out_runs.jsonl), and runs without a ledger row
(author records) in Table S1b of the supplement.

### WCXB test split (511 pages, human-reviewed main content)

Word-level F1, "without" = share of listed chrome snippets left in (lower is better), "with" = share of required
snippets kept. All tools receive the same HTML and no site model; Trafilatura 2.2.0 runs without metadata and, as
planned, without comments (a run with comments was added in the second review round).

| Tool | F1 | Without | With |
|---|---:|---:|---:|
| **ChromeRAG 0.1.5 balanced** | **0.884** | 0.070 | 0.759 |
| ChromeRAG balanced, raw default output (front matter kept) | 0.853 | 0.092 | 0.761 |
| ChromeRAG coverage / precision | 0.882 / 0.872 | 0.083 / 0.060 | 0.781 / 0.725 |
| Trafilatura 2.2.0 | 0.860 | 0.083 | 0.720 |
| Trafilatura 2.2.0 with comments | 0.857 | 0.085 | 0.731 |
| rs-trafilatura 0.1.1 | 0.891 | 0.111 | 0.864 |
| Readability | 0.763 | 0.089 | 0.552 |
| BoilerPy3 1.0.7 Default / Article | 0.753 / 0.686 | 0.150 / 0.099 | 0.695 / 0.545 |
| jusText 3.0.2 | 0.713 | 0.058 | 0.593 |
| MarkItDown 0.1.7 | 0.540 | 0.967 | 0.768 |

Balanced ChromeRAG minus Trafilatura (both without metadata): **+0.024** [+0.008, +0.042] (paired, 5,000 resamples of
444 sites). Raw default output against Trafilatura's default: −0.006 [−0.022, +0.010], a tie; with metadata on both
sides: +0.022 [+0.007, +0.037]. rs-trafilatura ties with ChromeRAG on F1 (+0.007 [−0.013, +0.025]); it keeps more of the required snippets
(0.864 against 0.759, +0.105 [+0.075, +0.134]) and leaves more listed chrome (+0.041 [+0.025, +0.059]). It was developed against the same development folder, and no superiority is claimed. Against
Trafilatura with comments, ChromeRAG gains +0.027 [+0.011, +0.043] overall and +0.103 [+0.053, +0.165] on forums
(Table S10). The freeze-0.1.3
code with the 0.1.5 model scores 0.885, so later rule changes did not raise F1 here.

| Page type (n) | ChromeRAG | Trafilatura | Difference [95% CI] | rs-trafilatura |
|---|---:|---:|---|---:|
| Article (257) | 0.940 | 0.952 | −0.012 [−0.024, −0.001] | 0.951 |
| Documentation (42) | 0.954 | 0.934 | +0.020 [−0.022, +0.070] | 0.973 |
| Service (59) | 0.849 | 0.817 | +0.031 [−0.008, +0.071] | 0.832 |
| Forum (51) | 0.866 | 0.717 | +0.149 [+0.092, +0.230] | 0.836 |
| Listing (40) | 0.732 | 0.722 | +0.010 [−0.113, +0.140] | 0.748 |
| Product (28) | 0.805 | 0.724 | +0.081 [+0.000, +0.181] | 0.777 |
| Collection (34) | 0.704 | 0.626 | +0.078 [−0.002, +0.152] | 0.775 |

The gain comes from forums and, less certainly, products and collections; Trafilatura leads on articles. The
forum gain is shown mainly on forum software seen in training: +0.157 [+0.099, +0.249] on 34 such forum pages,
+0.059 [−0.071, +0.187] on 13 pages of other forum software (post hoc, Table S4). **The WCXB
test split was consulted during development of versions 0.1.3 and 0.1.4**, so it is not clean held-out evidence (Table
S1). On the 1,238 strict development pages (five folds grouped by registrable domain) balanced F1 is 0.859 against
0.828 for Trafilatura.

### Human raters and AI judges (75 new pages)

Five volunteer raters compared ChromeRAG (balanced), Trafilatura and Readability blind on 75 pages from 48 sites, mostly three
raters per page, with an analysis plan fixed before rating. The rated set replaced the protocol's planned random
draw before rating, and the replacement favored ChromeRAG (GPT net +0.03 on the planned draw, +0.20 on the new set before the swaps). Net = share of pages won minus share lost (majority
verdict per page), 95% site-bootstrap interval:

| Judge | vs Trafilatura, all 75 | Forums (10) | Without forums (65) | vs Readability, all 75 |
|---|---|---|---|---|
| Human majority | +0.23 [+0.01, +0.42] | +0.80 [+0.60, +1.00] | +0.14 [−0.09, +0.35] | +0.33 [+0.13, +0.52] |
| GPT gpt-5.6-luna | +0.21 [−0.03, +0.44] | +0.60 [+0.00, +1.00] | +0.15 [−0.09, +0.39] | +0.35 [+0.12, +0.56] |
| Grok 4.5 (supporting) | +0.25 [+0.03, +0.48] | +1.00 [+1.00, +1.00] | +0.14 [−0.09, +0.37] | +0.32 [+0.08, +0.54] |
| Gemini (supporting) | +0.25 [+0.01, +0.48] | +1.00 [+1.00, +1.00] | +0.14 [−0.11, +0.39] | +0.33 [+0.10, +0.55] |

The result rests mainly on the 10 forum pages; outside forums the interval against Trafilatura includes zero.
Agreement among raters is low (Krippendorff's α 0.42), so the result is fragile. Grok and Gemini ran through a
third-party tool whose settings could not be verified; they are supporting evidence only. Pseudonymized ratings: [`evaluations/2026-11-final/human_set_ratings/`](evaluations/2026-11-final/human_set_ratings/);
the analysis is [`poc/human_set_analysis.py`](poc/human_set_analysis.py); the rating app is in [`evaluators/`](evaluators/).
On 296 further new pages a GPT judge preferred ChromeRAG to Trafilatura (158–114–24), but longer outputs won 65% of
decided pairs and a fixed-order check ties 74–74, so this is weak evidence (Table S8). The same judge slightly preferred
MarkItDown to ChromeRAG (143 wins, 151 losses, 2 ties; net −0.027 [−0.139, +0.081]); MarkItDown's output is always longer.

### Answers on CRAG (500 questions, split 1, run once)

Each tool's output is cut into chunks of up to 200 BM25 tokens (not with `chunks()`), BM25 retrieves the top five from
the question's own pages, and gpt-5.6-luna answers from them and grades the answers (score = accurate − incorrect). Balanced ChromeRAG 0.306, Trafilatura 0.298: +0.008
[−0.040, +0.054], no measurable difference in answer accuracy, with approximately 17% fewer indexed BM25 tokens
per page (1,948 against 2,335). Dense retrieval, chrome repeated across a shared corpus and `chunks()` were not
tested. The fewer tokens are a measured fact, not a shown benefit: whether the removed tokens were chrome was not
measured, and the share of short gold answers in the top five chunks is similar (95 and 96 of 175 questions; no interval).

### Speed

Median time per page on the 511 WCXB test pages, one process, one timed pass after a warm-up, Apple M4 Pro, Python
3.14, with other processes running on the machine
([`revision_rows/speed.json`](evaluations/2026-11-final/results/revision_rows/speed.json)):

| Tool | Median ms | 90th percentile ms |
|---|---:|---:|
| ChromeRAG 0.1.5 balanced | 39.6 | 86.3 |
| Trafilatura 2.2.0 | 14.2 | 41.1 |
| Readability | 15.8 | 38.2 |
| jusText | 8.1 | 17.0 |

ChromeRAG is about 2.8 times slower than Trafilatura here, about 20–25 pages per second per process. Timings depend
on the page set, Python version and machine load: the v0.1.4 measurement on 200 other stored pages gave 52 ms against
32 ms (1.6 times). Repeat the measurement from a `v0.1.5` checkout (see below; the script runs on macOS) with `python -m poc.revision_rows speed --wcxb-root data/wcxb --out out/speed.json`; on your
own pages, time `ChromeRAG().extract`.

### Earlier evaluations (v0.1.4, superseded)

The v0.1.4 README reported 0.907 F1 on 372 WCXB test pages, 52 ms per page, blinded LLM-judge panels on 328 fresh
pages (Claude, GPT, Gemini), a structural-anchor benchmark, BM25 retrieval, a heading-path retrieval study with
questions written by Claude, and the site-template (STCE) study. Those results came from a model trained with test
domains present, from pages and judge rounds used while the code was still changing, and partly from Claude-judged
rounds; they are superseded and not used for claims. The files stay in
[`evaluations/2026-10-v0.1.3/`](evaluations/2026-10-v0.1.3/) and [`docs/data/`](docs/data/) for the record. The last
STCE measurement (version 0.1.4) changed a structural score by 0.001 or less on 1,727 crawled pages.

---

## Use ChromeRAG as a baseline

`chromerag baseline` runs ChromeRAG over a benchmark folder and writes predictions in the format the benchmark's
scorer reads (standard library only, no site model; since 0.1.9):

```bash
# WCXB: a split folder (html/*.html.gz + ground-truth/*.json, used only for page URLs) -> {file_id: text}
chromerag baseline data/wcxb/test --format wcxb -o chromerag_wcxb_test.json --workers 8
python data/wcxb/evaluate.py --split test --results chromerag_wcxb_test.json   # F1 0.8839, as in the paper

# ScrapingHub article-extraction-benchmark: html/*.html(.gz) -> {id: {"articleBody": plain text}}
chromerag baseline article-extraction-benchmark --format article-extraction-benchmark -o output/chromerag.json

# Any other harness (e.g. CleanEval): one <stem>.md per page, or <stem>.txt with --plain
chromerag baseline pages/ --format files -o chromerag_out/ --plain
```

* `--mode precision|coverage|balanced` (default balanced) are the presets of `chromerag extract --priority`.
* `--strip-front-matter` is on by default for `wcxb` and `article-extraction-benchmark`: the paper's 0.884 is scored
  with the JSON-LD front matter removed (raw output scores 0.853). `--no-strip-front-matter` keeps it.
* Plain text (`--plain`, always on for `article-extraction-benchmark`) drops Markdown marks: heading `#`, list
  bullets, `>` quotes, code fences, `**`/`*` emphasis, link and image targets (text and alt text kept), and table
  pipes (cells joined by tabs). `wcxb` output is Markdown, as scored in the paper.
* Pages run in sorted order and the output does not depend on `--workers`. A manifest
  (`<output stem>.manifest.json`: version, options, page count, errors, timestamp) is written next to the output;
  report it with your results.

If you report ChromeRAG as a baseline, please cite the paper and the DOI of the software version you ran (see
[Citation](#citation)).

## Reproduce the evaluation

The evaluation scripts check that `src/` matches tag `freeze-0.1.5` and stop otherwise, so run them from the
evaluated release (0.1.6 changes only `chunks()`; 0.1.7 only the `batch` default, see the changelog):

```bash
git checkout v0.1.5
pip install -e ".[dev,baselines]"
# baseline versions used in the paper (the extras pin only minimums)
pip install "trafilatura==2.2.0" "readability-lxml==0.9" "markitdown==0.1.7" "justext==3.0.2" "boilerpy3==1.0.7"
export PYTHONPATH=src:.

# WCXB test split: the protocol run and the revision rows (need WCXB in data/wcxb/)
python -m poc.final_wcxb --wcxb-root data/wcxb --outputs-dir out/wcxb_outputs --out out/wcxb_test.json
python -m poc.revision_rows --help             # extract, p07, p03, justext, boilerpy3, speed, gt-manifest

# Strict development cross-validation and the component ablation
python -m poc.run_strict_dev_cv --jobs 6
python -m poc.ablation_cv --no-cache --jobs 6

# Human rating set: analysis fixed in advance, from the pseudonymized ratings and the label key
python -m poc.human_set_analysis --out out/human_set

# AI page judge and CRAG answer test (need OPENAI_API_KEY; CRAG data from its authors). The 296-page judge run cannot
# be repeated (raw HTML not retained); its verdicts are in evaluations/2026-11-final/results/new_pages/.
python -m poc.final_page_judge --help
python -m poc.crag_answer_eval --help

# Held-out ledgers: scripted 0.1.5 runs are in evaluations/2026-11-final/results/held_out_runs.jsonl (others: Table S1b).
# evaluations/2026-10-v0.1.3/HELD_OUT_LEDGER.csv was built once from the original checkout's file times;
# do not regenerate it from a clone (poc.held_out_ledger overwrites it only with --write).
```

Third-party HTML pages are not redistributed; page lists, URLs and hashes are in `evaluations/2026-11-final/`.

---

## Project layout

```
src/chromerag/     # library (HTML in → Markdown and chunks out)
examples/          # small synthetic site for the quick start
space/             # source of a static before/after demo (not hosted yet)
markitdown-chromerag/  # MarkItDown plugin (separate package)
server.json        # MCP Registry entry for chromerag-mcp
evaluators/        # blind human-rating kit (stdlib app + author build/analyse); see evaluators/README.md
tests/             # unit, CLI, rule-fixture and golden-output tests
poc/               # training, baselines, benchmarks, judging and analysis scripts (not needed at runtime)
evaluations/       # protocols, page lists, per-page results, ratings and the held-out ledger behind the paper
docs/              # one-page GitHub Pages site (v0.1.4 results, marked superseded) + data
scripts/           # README smoke test, docs build, paper figures and template filling
papers/softwarex/  # SoftwareX manuscript sources
```

---

## Citation

If you use ChromeRAG, please cite the paper (see also [`CITATION.cff`](CITATION.cff)):

> B. C. Peddapudi, ChromeRAG: A learned boilerplate filter for web RAG ingestion, SoftwareX 37 (2027) 103360. https://doi.org/10.1016/j.softx.2026.103360

```bibtex
@article{peddapudi2027chromerag,
  author  = {Peddapudi, Bhargava Chary},
  title   = {{ChromeRAG}: A learned boilerplate filter for web {RAG} ingestion},
  journal = {SoftwareX},
  volume  = {37},
  pages   = {103360},
  year    = {2027},
  doi     = {10.1016/j.softx.2026.103360}
}
```

To cite the exact code, add the software record of the version you used. Version 0.1.5 is the version evaluated in
the paper: https://doi.org/10.5281/zenodo.24411402. Versions 0.1.7 and 0.1.8 give the same extraction output
(0.1.7: https://doi.org/10.5281/zenodo.24986717; 0.1.8: https://doi.org/10.5281/zenodo.25464800). Version 0.1.9
(https://doi.org/10.5281/zenodo.25744983) gives the same output on the 511 test pages, but can keep more text on pages with non-ASCII letters.
Version 0.1.10 (https://doi.org/10.5281/zenodo.25782731) changes only how the servers fetch pages; its extraction is the same as in 0.1.9.

The all-versions DOI always resolves to the latest version; each version's own DOI is listed on that record:
[10.5281/zenodo.22970289](https://doi.org/10.5281/zenodo.22970289).

## License

MIT — see [LICENSE.txt](LICENSE.txt). Discard patterns adapted from Trafilatura (Apache-2.0) are credited in
[NOTICE](NOTICE).
