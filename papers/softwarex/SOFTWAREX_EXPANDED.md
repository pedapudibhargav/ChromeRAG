# ChromeRAG: A Learned Boilerplate Filter for Web RAG Ingestion

**Target journal:** Elsevier *SoftwareX* (Original Software Publication)  
**Package:** `chromerag` (v0.1.7 for publication; all results for v0.1.5)  
**Draft status:** Revision 2 (manuscript SOFTX-D-26-01378). Source text for `scripts/fill_softwarex_docx.py`, which fills the official SoftwareX OSP Word template (v6, March 2026). Do not submit this Markdown file as-is. Supplementary tables S1–S14: `evaluations/2026-11-final/SUPPLEMENT.md`.

**Authors:** Bhargava Chary Peddapudi (Independent Researcher, Milpitas, California 95035, United States; ORCID: https://orcid.org/0009-0002-8523-8415)  
**Corresponding email:** pedapudibhargav@gmail.com

---

## Abstract

Web pages indexed for retrieval-augmented generation carry site chrome that pollutes chunks. ChromeRAG is an MIT-licensed, CPU-only Python package that converts HTML into Markdown with metadata and heading-aware chunks. Only its learned block model is held out from the WCXB test split, which was consulted while rules were written. On its 511 pages, version 0.1.5 reaches word F1 0.884 against 0.860 for Trafilatura, mainly on forums of platforms seen in training; raw output with front matter ties Trafilatura, and rs-trafilatura ties ChromeRAG. Human raters preferred it to Trafilatura (net +0.23 [+0.01, +0.42]), mainly on 10 forum pages of a set that replaced the planned draw. CRAG answer scores did not measurably differ, with approximately 17% fewer indexed BM25 tokens.

**Keywords:** retrieval-augmented generation; HTML extraction; boilerplate removal; main content extraction; Markdown; Python

---

## Motivation and significance

**Chrome pollutes RAG indexes.** Retrieval-augmented generation grounds a language model in retrieved passages [1], often from web pages never written for machines. Each page mixes its content with site-wide "chrome": navigation, cookie banners, calls to action, related-article lists and footers. Embedded naively, it recurs in every page's chunks and wastes context. We met the problem while preparing web pages for our study of retrieval drift as an index grows (under review; artifacts: https://pedapudibhargav.github.io/vector-drift-study/). Support forums and question-and-answer threads are where extractors tuned for news articles lose most [2].

**Related software.** Learned main-content detectors range from shallow text features with decision trees [3] and tree ensembles over diverse features, including class and id words [4], to neural sequence labeling [5, 6] and small language models [7, 8]. Heuristic extractors include jusText [9], Readability [10] and Trafilatura [11]; a comparison on eight datasets found no extractor best on every page genre [12]. The WCXB benchmark [2] adds forum, service, listing, product and collection pages; its leading system, rs-trafilatura [13], routes pages through a learned page-type classifier. Converters such as MarkItDown [14] and Crawl4AI [15] produce Markdown for language-model pipelines, and HtmlRAG [16] prunes HTML at query time.

**Contribution.** ChromeRAG proposes no new algorithm: its block classifier follows [3, 4] with gradient-boosted trees, and some rules are adapted from Trafilatura. Its contribution is the integration and its checkable deliverables: one offline, CPU-only call returning Markdown, Schema.org front matter, heading-aware chunks and input-quality warnings; three content-priority modes with measured trade-offs; a model trained without any known test-split domain; an ablation after which most components without measured benefit were removed; and public protocols and result files for checking each number. No single feature is new (Table 1).

Table 1. Related software, with WCXB test F1 on the same 511 pages: published [2] and our own run (n/p, not published; ChromeRAG without front matter, raw 0.853).

| Tool | Method | Decision unit | Output | F1 published / own run |
|---|---|---|---|---|
| BoilerPy3 [3, 17] | Learned, shallow features (2010 news model) | Text block | Text | n/p / 0.753 |
| Dragnet [4] | Learned, tree ensemble | Block | Text | n/p / not run |
| Web2Text, BoilerNet [5, 6] | Neural sequence labeling | Block, node | Labels | n/p / not run |
| jusText [9] | Heuristic | Paragraph | Text | n/p / 0.713 |
| Readability [10] | Heuristic | DOM subtree | HTML | 0.736 / 0.763 |
| Trafilatura [11] | Heuristic | DOM element | Text, Markdown, metadata | 0.841 / 0.860 |
| rs-trafilatura [13] | Rules, learned page type | DOM, per page type | Markdown, metadata, confidence | 0.903 / 0.891 |
| Dripper (MinerU-HTML), ReaderLM-v2 [7, 8] | Language model (0.6B, 1.5B) | Block, page | HTML, Markdown | n/p / not run |
| ChromeRAG 0.1.5 | Learned, tree ensemble, rules | Text block | Markdown, front matter, chunks, warnings | n/p / 0.884 |

**What ChromeRAG provides.** A *learned block filter*; switchable *chrome rules* and detectors; optional, experimental *site-template chrome elimination* (STCE), applied only with a site model, which `batch` learns only with `--learn` (since 0.1.7, as STCE has no measured benefit); Schema.org front matter; structured Markdown; heading-aware *chunks*; and input-quality warnings with a per-page confidence estimate, all offline.

---

## Software description

### Software architecture

ChromeRAG is a Python package (`src/chromerag`, about 7,400 lines) built on BeautifulSoup/lxml and NumPy. All results here are for version 0.1.5 [19]. The version for publication is 0.1.7: 0.1.6 fixed `chunks()`, and 0.1.7 makes STCE learning in `batch` opt-in. Extraction is unchanged: `extract` Markdown is byte-identical in 0.1.5, 0.1.6 and 0.1.7 on all 511 WCXB test and 75 human-set pages, as is `batch` without a site model on the 511 test pages (Table S11). Each document passes through six stages (Fig. 1), and each component can be switched off.

<!-- FIG 1 -->

*Stages 1–2: input gate and schema.* Thin or script-heavy inputs produce warnings. JSON-LD and Microdata become YAML front matter (title, type, description, last-updated date, author, breadcrumb).

*Stage 3: cleaning and rules.* Scripts, styles and hidden nodes are removed. Thirteen YAML rules, each with evidence and a fixture, drop consent managers, share bars and patterns adapted from Trafilatura's discard list; Trafilatura-style density passes then drop link-dense blocks and very short leaves. Guarded generic detectors remove tables of contents, comment sections, calls to action, share strips and a footer-like tail. If a site model is supplied, STCE removes blocks whose signature (a hash of tag, id, classes and role) it lists.

*Stage 4: chrome pruning.* Landmark and class-word rules (`nav`, `footer`, cookie, sidebar) remove subtrees unless they hold `<main>` or most of the page's running text.

*Stage 5: learned block filter.* Each text block is described by 535 features: 12 for its tag; 75 numeric features of its text shape, position, ancestor tags, enclosing box, neighbours, repetition and title overlap; and 448 feature-hashed [18] words from the class and id names of the block and its ancestors, its first two words and the headings above it (Table S12). Gradient-boosted trees (300 of depth 6, scikit-learn) give the probability that it is main content; the exported 152,432-byte model runs with NumPy only. A block is kept at probability 0.30 (`coverage`), 0.50 (`balanced`, default) or 0.70 (`precision`); these thresholds were set by hand, not fitted. With the filter off, an older density score decides instead. Structure rules keep the `h1`, headings above kept content and the lead paragraph; a table rescue and a retry handle collapsed output. A per-page F1 estimate below 0.70 raises a warning.

*Stage 6: Markdown.* Tables, headings, lists and fenced code keep their structure.

*Training.* The 0.1.5 model is trained on a strict subset of the public WCXB `dev/` folder: of its 1,473 pages with at least 30 reference words, the 139 that duplicate test pages and the 96 whose registrable domain (Public Suffix List) occurs in the test split are removed, leaving 1,238 (1,233 yield features). A block from the `coverage` pipeline is labelled main content if at least half of its word trigrams occur in the reference; blocks matching annotated chrome are negatives of double weight. Block weights are word counts, capped at 120. A local test asserts that no training domain is a test domain; three training pages and one test page have no URL and could not be checked. `poc/rebuild_strict.sh` reproduces the model byte for byte.

*Testing.* The 0.1.5 pytest suite has 366 tests; tests needing WCXB data, crawled pages, LlamaIndex or the `freeze-0.1.5` tag skip without them. `ci.yml` runs ruff and pytest on every push and pull request on Linux, macOS and Windows (Python 3.11 and 3.13).


### Software functionalities

`ChromeRAG(config=..., site_chrome=...)` is the main API, and `PipelineConfig.from_priority()` selects the mode. `extract(html, url=None)` returns an `ExtractResult` with `markdown`, `front_matter`, `warnings`, `input_quality` and `diagnostics`. `result.chunks()` splits the Markdown into chunks of up to about 180 words inside heading sections, never cutting a paragraph, code block or table; a short section merges into its neighbour. Each chunk has a heading path and `embed_text`, the body preceded by that path. In 0.1.5 a short section without a merge partner was dropped and a merge could reorder text: on the 511 WCXB test pages the 0.1.5 chunker loses 7,445 of 743,901 words (about 1.0%) on 137 pages and reorders words on 4. The 0.1.6 chunker loses and reorders none, and tests added in 0.1.6 check every word and its order (Table S11); `chunks()` has not been evaluated in a retrieval test. Table 2 lists the command-line tasks. The package needs Python 3.11 or later, installs with `pip install chromerag` [19] and has four direct dependencies.

Table 2. ChromeRAG command-line interface.

| Task | Command | Output |
|---|---|---|
| One page | chromerag extract page.html -o page.md --priority balanced | Markdown; --explain lists fired rules; --chunks writes JSON lines; --fail-on-thin exits with code 3 |
| Learn site chrome (experimental) | chromerag learn pages/ -o site.json --min-pages 3 | JSON site model grouped by host and path prefix |
| Batch | chromerag batch pages/ -o out/ --chrome-model site.json | One Markdown file per page and a summary flagging thin pages; --learn mines a site model first (off by default since 0.1.7) |

---

## Illustrative examples

### Pages to Markdown and chunks

`examples/site/` in the repository holds four synthetic pages of a documentation site with a header menu, cookie banner, sales call to action, footer and a repeated event paragraph inside `<main>`.

```bash
pip install chromerag
chromerag extract examples/site/pricing.html -o pricing.md
chromerag extract examples/site/pricing.html --chunks
```

`--chunks` writes JSON lines with `heading_path` (["Plans and pricing", "Reference table"]) and `embed_text`. A JavaScript shell produces a warning; with `--fail-on-thin` the command exits with code 3, so pipelines can route it to a headless browser.

`chromerag learn examples/site -o site.json --min-pages 3` finds six chrome signatures. With 0.1.4 only the site model removed the repeated event paragraph; the 0.1.5 filter removes it, so `chromerag batch` Markdown is byte-identical with and without the site model, and STCE was not re-evaluated with 0.1.5. Site-template detection is long established [20, 21]. STCE only stores per-site block patterns; nothing evaluates or changes the classifier or rules, so ChromeRAG is not self-improving.

### Evaluation design

Five evaluations each answer one question. (1) *WCXB test split* [2]: does the output match human-reviewed main content? Only the learned model is held out; rules, detectors and thresholds were written while this split was consulted (Table S1a), so the full pipeline has not been validated on a benchmark never consulted. (2) *Ablation* on development pages: which components matter? (3) *Human rating* of 75 pages: do people prefer the output? The set replaced the planned random draw, and its result rests mainly on 10 forum pages; AI judges there are supporting evidence. (4) *GPT judging of 296 new pages*: weak evidence, as the judge favors longer output. (5) *CRAG answer test*, supporting evidence: does cleaner input change answers? Version 0.1.5 was frozen (tag `freeze-0.1.5`) before any held-out run, and no ChromeRAG code, model or rule changed afterwards. An earlier manuscript version wrongly stated that the fresh pages were used once and that rules were never tuned on judged pages (Table S14).

### WCXB test split

WCXB [2] has human-reviewed main content for pages of seven types. Word F1 compares an output's bag of words with the reference; "with" and "without" snippet rates test that required text is present and listed chrome absent. All tools receive the same HTML and no site model. Trafilatura 2.2.0 runs as planned without metadata and without comments (tables on); a run with comments was added in review. jusText 3.0.2 uses its English stop list; its 48 empty outputs are short or link-dense English pages, not a configuration error (Table S3). BoilerPy3 1.0.7 [17] and rs-trafilatura 0.1.1 ran once in CI on a copy of the split. Paired percentile intervals use 5,000 resamples of 444 sites.

Table 3. WCXB test split, all 511 pages (ChromeRAG front matter removed unless "raw"; lower without-rate is better).

| Tool | F1 | Without | With |
|---|---|---|---|
| ChromeRAG balanced | 0.884 | 0.070 | 0.759 |
| ChromeRAG balanced, raw default output | 0.853 | 0.092 | 0.761 |
| ChromeRAG coverage / precision | 0.882 / 0.872 | 0.083 / 0.060 | 0.781 / 0.725 |
| Trafilatura 2.2.0 | 0.860 | 0.083 | 0.720 |
| Trafilatura 2.2.0 with comments | 0.857 | 0.085 | 0.731 |
| Trafilatura 2.2.0 with metadata, raw | 0.832 | 0.110 | 0.725 |
| rs-trafilatura 0.1.1 | 0.891 | 0.111 | 0.864 |
| Readability | 0.763 | 0.089 | 0.552 |
| BoilerPy3 Default / Article | 0.753 / 0.686 | 0.150 / 0.099 | 0.695 / 0.545 |
| jusText | 0.713 | 0.058 | 0.593 |
| MarkItDown | 0.540 | 0.967 | 0.768 |

Against Trafilatura (the protocol's primary comparison), balanced ChromeRAG gains +0.024 [+0.008, +0.042]; on 311 pages whose domain is not in `dev/` it is +0.030 [+0.011, +0.050] (Table S3). The raw default output, with front matter (42 words on average), ties Trafilatura (−0.006 [−0.022, +0.010]); pipelines passing front matter as chunk metadata get the stripped figure. Trafilatura with comments scores higher on forums (F1 0.763 instead of 0.717) but lower on articles (0.936 instead of 0.952). Against it, ChromeRAG gains +0.027 [+0.011, +0.043] overall and +0.103 [+0.053, +0.165] on forums: smaller on forums, but above zero (Table S10). rs-trafilatura ties ChromeRAG in F1 (+0.007 [−0.013, +0.025]) and keeps more required text (with-rate +0.105 [+0.075, +0.134]) and more listed chrome (without-rate +0.041 [+0.025, +0.059]); like ChromeRAG, it was developed on the development set [2]. Rules added while the split was consulted left F1 unchanged but lowered both snippet rates, so ChromeRAG's without-rate is the figure most exposed to that use (old-code control, Table S3).

Table 4. WCXB test F1 by page type (difference: balanced ChromeRAG minus Trafilatura without comments, 95% site-bootstrap interval).

| Page type (n) | ChromeRAG | Trafilatura | Difference | Trafilatura with comments | rs-trafilatura |
|---|---|---|---|---|---|
| Article (257) | 0.940 | 0.952 | −0.012 [−0.024, −0.001] | 0.936 | 0.951 |
| Documentation (42) | 0.954 | 0.934 | +0.020 [−0.022, +0.070] | 0.934 | 0.973 |
| Service (59) | 0.849 | 0.817 | +0.031 [−0.008, +0.071] | 0.817 | 0.832 |
| Forum (51) | 0.866 | 0.717 | +0.149 [+0.092, +0.230] | 0.763 | 0.836 |
| Listing (40) | 0.732 | 0.722 | +0.010 [−0.113, +0.140] | 0.741 | 0.748 |
| Product (28) | 0.805 | 0.724 | +0.081 [+0.000, +0.181] | 0.720 | 0.777 |
| Collection (34) | 0.704 | 0.626 | +0.078 [−0.002, +0.152] | 0.626 | 0.775 |

The gain comes from forums (Fig. 2) and, less certainly, products and collections. The split holds out domains, not forum software. In a post hoc check with a mechanical platform detector (revised after a first look; Table S4), the gain is +0.157 [+0.099, +0.249] on 34 forum pages whose platform occurs among training forum pages and +0.059 [−0.071, +0.187] on 13 whose platform does not; against Trafilatura with comments, +0.106 [+0.054, +0.185] and the same +0.059. The forum gain is thus shown mainly on platforms seen in training. Median time per page (Fig. 3) is 39.6 ms for ChromeRAG (90th percentile 86.3) and 14.2 ms for Trafilatura.

<!-- FIG 2 -->

<!-- FIG 3 -->

### Component ablation

The ablation uses five-fold cross-validation grouped by registrable domain on the 1,238 strict development pages (Tables 5, S5). Only the learned model is cross-validated; rules, detectors and thresholds were developed on the full `dev/` folder, test duplicates included, which favors the full pipeline. A rule fixed beforehand dropped any component whose removal neither lowered F1 nor raised the without-snippet rate: five Trafilatura-derived rule groups, 16 documentation-framework rules and two detectors; structure rules and table rescue were kept as disclosed exceptions (Table S5). The learned filter carries the gain: without it F1 falls by 0.030, to 0.830. Trees trained only on 22 shallow block and neighbour features modelled on [3] lose 0.016 F1; adding position, DOM and heading context recovers most of it (Table S5b).

Table 5. Ablation on strict development pages (balanced; change against the full pipeline: F1 0.859, without-rate 0.055; component rows reuse the trained fold models, the shallow row retrains; all intervals in Tables S5 and S5b).

| Removed or changed | ΔF1 | ΔWithout |
|---|---|---|
| Learned filter (density score instead) | −0.0296 [−0.0363, −0.0234] | +0.0210 |
| Rules, detectors, density passes and pruning (filter only) | −0.0188 [−0.0252, −0.0125] | +0.1491 |
| Chrome pruning | −0.0062 [−0.0105, −0.0019] | +0.0470 |
| Structure rules (kept) | +0.0003 [−0.0006, +0.0010] | −0.0069 |
| Shallow features only (22) | −0.0157 [−0.0206, −0.0113] | +0.0321 |

### Human rating with AI judges

Five unpaid volunteers from the author's professional network, not authors, rated 75 pages from 48 sites on an author-approved list of mainstream sites. A blind offline app showed the saved page text and three outputs labelled A, B and C in random order (ChromeRAG balanced, Trafilatura, Readability), with difference highlighting on by default. Raters ticked the best output and scored content kept and noise left in (1–5) under a written rubric (Table S9). The analysis was fixed in commits before any rating. Forums were fixed at 10 of 75 pages, knowing that forums suit ChromeRAG. GPT, Grok and Gemini judged the same outputs in pairs; their verdicts were saved before any rating was read (Table S2).

*Set replacement.* Before any rater saw it, this set replaced the protocol's random draw from the 296 new pages, for rater safety. The replacement favored ChromeRAG: GPT's net against Trafilatura was +0.03 (34–32–9, totalled post hoc) on the planned draw and +0.20 (42–27–6) on the new set before the swaps. After the AI judges' totals were seen, two tool-blind length rules swapped 5 pages (Table S6). rs-trafilatura was not run on this set or the 296 new pages. On the sanitized page copies given to raters, Trafilatura with comments gives the same output as without (Table S10).

Table 6. Net preference for ChromeRAG (share of pages won minus share lost; 95% site-bootstrap interval). AI judges: gpt-5.6-luna (OpenAI API); grok-4.5 and gemini-4-argon-medium (third-party tool; supporting evidence only).

| Judge | vs Trafilatura, all 75 | Forums (10) | Without forums (65) | vs Readability, all 75 |
|---|---|---|---|---|
| Humans | +0.23 [+0.01, +0.42] | +0.80 [+0.60, +1.00] | +0.14 [−0.09, +0.35] | +0.33 [+0.13, +0.52] |
| GPT | +0.21 [−0.03, +0.44] | +0.60 [+0.00, +1.00] | +0.15 [−0.09, +0.39] | +0.35 [+0.12, +0.56] |
| Grok (supporting) | +0.25 [+0.03, +0.48] | +1.00 [+1.00, +1.00] | +0.14 [−0.09, +0.37] | +0.32 [+0.08, +0.54] |
| Gemini (supporting) | +0.25 [+0.01, +0.48] | +1.00 [+1.00, +1.00] | +0.14 [−0.11, +0.39] | +0.33 [+0.10, +0.55] |

The primary outcome (Fig. 4), the overall net against Trafilatura, is above zero (32 wins, 15 losses, 28 ties), mainly from the 10 forum pages; outside forums the interval includes zero. Like the AI judges, humans favored the longer output; on 25 pages of similar length the net is +0.12 [−0.16, +0.40]. Agreement among raters is low (Krippendorff's α 0.42). Post hoc, 34 pages share registrable domains with WCXB pages, though no URL; without them the net is +0.22 [−0.05, +0.46]. Other post hoc checks agree in direction, but some intervals include zero (Tables S6, S14). With a replaced set, low agreement and intervals near zero, this result is fragile.

<!-- FIG 4 -->

On the 296 new pages the protocol's primary GPT net against Trafilatura is +0.15 [+0.04, +0.25], but longer outputs won 65% of decided pairs and a fixed-order check from the same scores ties 74–74, so this is weak evidence (Table S8).

### Answer-level test on CRAG (supporting evidence)

CRAG [22] supplies independently written questions with up to five web pages each. The harness cuts each tool's output into 200-word chunks (not with `chunks()`), BM25 retrieves the top five from that question's own pages, and gpt-5.6-luna answers from them; the same model grades its own answers (score: accurate minus incorrect). BM25 was chosen because it is deterministic, CPU-only and cheap, with no embedding model to choose or tune. Questions with a non-empty popularity field (582 of 1,335 in split 1) were excluded as knowledge-graph questions, keeping questions answered from web pages [[R5-3e]]. Split 0 was used during development; split 1 (500 questions) was run once on the frozen code. Balanced ChromeRAG scores 0.306 and Trafilatura 0.298 (+0.008 [−0.040, +0.054]), with approximately 17% fewer indexed BM25 tokens per page (1,948 against 2,335): answer scores did not measurably differ, which is not a claim of equivalence. Answers and per-question labels were not kept, so the intervals cannot be recomputed (Table S7). Dense or hybrid retrieval, chrome repeated across a shared corpus and `chunks()` were not tested, so we make no claim for them.

---

## Impact

**Improving an existing workflow.** ChromeRAG replaces per-site chrome expressions with one tested, offline step that reports which rules and detectors fired. Its measured advantage is on forums and question-and-answer pages, shown mainly on forum platforms seen in training: +0.149 F1 on WCXB (+0.103 against Trafilatura with comments) and a human net of +0.80 on 10 forum pages from 6 sites. It trails Trafilatura on WCXB articles by 0.012, and slightly on development-set products (Table S4).

**When to use ChromeRAG.** ChromeRAG fits pipelines that want Markdown with front matter and heading paths from one CPU-only Python call, and corpora rich in forums and question-and-answer threads. Trafilatura is about 2.8 times faster and slightly better on articles, so it suits large article or news crawls. rs-trafilatura ties ChromeRAG in F1 and keeps more required text, with more chrome; users who value recall may prefer it. We claim no superiority over either.

**Integration pathways.** Optional LangChain and LlamaIndex components put the front matter into document metadata, so every chunk carries title, type and breadcrumb.

**Research artifacts.** The strict split, ablation switches, held-out ledger, locked protocol and rubric, and the blind rating app with its analyzer (`evaluators/`) are reusable for other extractors.

**Adoption.** ChromeRAG was released on PyPI and GitHub in September 2026, so usage figures are not yet meaningful.

**Limitations.** (i) No JavaScript is run; shells are flagged, not recovered. (ii) Training data are one mostly English benchmark, features include English stop words, and there is no language detection. A cleaning pass drops short paragraphs by counting ASCII letters and digits, which removes most non-Latin-script text; on small synthetic Russian, Hindi and Chinese pages a thin-input or thin-output warning fires, while a German page passes (Table S12). The WCXB test split has no non-English page. (iii) Only the learned model is held out from the WCXB test split, so the full pipeline is not validated on a benchmark never consulted; the forum gain rests mainly on platforms seen in training, and product and collection results rest on 28 and 34 pages. (iv) The human set replaced the planned draw, which moved GPT's net from +0.03 to +0.20 in ChromeRAG's favor, and 5 pages were swapped after AI totals were seen. Its pages (34 on WCXB domains, 10 forums) were read as offline text with a highlighting aid the AI judges lacked; agreement is low, rs-trafilatura was not rated, and written consent followed rating. (v) AI judges and humans favor longer outputs. Grok and Gemini settings and blinding could not be verified. GPT repeatedly, and an earlier Gemini model twice, also judged in v0.1.4 development, where their reasons may have guided fixes; Grok and Gemini models also wrote or reviewed code, and Grok reviewed the raters' practice notes. (vi) In the CRAG test one model grades its own answers, labels were lost, and retrieval is BM25 over each question's pages. (vii) ChromeRAG is about 2.8 times slower than Trafilatura. (viii) STCE, opt-in since 0.1.7, was last benchmarked with 0.1.4. (ix) Dragnet, Web2Text, BoilerNet and language-model extractors were not run (unmaintained dependencies or a GPU); an approximation of the shallow features of [3] was trained only within ChromeRAG's harness (Table S5b). (x) The benchmark's author also develops a competing extractor; we use the public data, a scorer following its F1 definition, and independent pages and raters.

---

## Conclusions

ChromeRAG is a small, installable component for the ingest step of web RAG pipelines. With its model retrained without any known WCXB test-split domain, it gains 0.024 F1 over Trafilatura on the previously consulted test split, mostly on forums of platforms seen in training; against Trafilatura with comments the forum gain is smaller but above zero. Its raw output ties Trafilatura, rs-trafilatura ties it, and it trails slightly on articles. Human raters preferred it, mainly on 10 forum threads; CRAG answer accuracy did not measurably differ. A benchmark never consulted remains to be run. Planned work: multilingual training, a retrieval test of `chunks()`, and a smaller, faster feature set, since removing class and id words or heading context did not measurably change F1 (Table S5b).

---

## CRediT author contribution statement

**Bhargava Chary Peddapudi:** Conceptualization, Methodology, Software, Validation, Formal analysis, Investigation, Data curation, Visualization, Writing — original draft, Writing — review & editing.

---

## Declaration of competing interest

The author declares that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.

---

## Funding

This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.

---

## Data availability

The software, the model, the training, evaluation and rating code and all aggregate and per-page results are openly available at https://github.com/pedapudibhargav/ChromeRAG under the MIT license. Version 0.1.5, the evaluated version, is archived at Zenodo (doi: 10.5281/zenodo.24411402); version 0.1.7, the version for publication, is archived at [[DOI-0.1.7]]. Evaluation folders: `evaluations/2026-11-final/` (protocol, rubric, page lists, results for the WCXB test split, CRAG, the 296 new pages, AI judges on the human set, revision rows, held-out ledger, post hoc analyses, the second-round checks in `results/round2_checks/`, and supplementary tables S1–S14 in `SUPPLEMENT.md`) and `evaluations/2026-10-v0.1.3/` (strict split manifest, strict cross-validation and ablation, the v0.1.3–v0.1.4 held-out ledger and round hashes). The rating app and analyzer are in `evaluators/`; pseudonymized human ratings and the label key are in `evaluations/2026-11-final/human_set_ratings/`, and post hoc analyses in `evaluations/2026-11-final/results/human_set_analysis/` and `results/posthoc_round2/`. WCXB (CC-BY-4.0) and CRAG (CC BY-NC 4.0) are obtained from their authors' releases. Third-party HTML pages are not redistributed. The order of protocol, pages, rubric, code freeze and the human-set analysis plan is shown by the commit dates of the public tags `protocol-2026-11`, `protocol-2026-11a`, `pages-2026-11`, `rubric-2026-11`, `freeze-0.1.5`, `human-set-plan-2026-11` and `rater-kit-2026-11`.

What cannot be re-run independently (details in Table S13): (a) extraction on the 296 new pages, because their raw HTML was not retained; their URLs, HTML and output hashes and the judgments are published, and a new fetch would return different pages; (b) the CRAG answers and per-question labels, which were lost, so the CRAG intervals are quoted from the result files and cannot be recomputed, and a rerun would produce new answers; (c) later commits cited in the supplement (the AI verdicts on the human set, six protocol amendments made before rating, and harness commits), which are in the author's private development history [[D8]]; (d) the ablation decision rule, which was written in the author's private notes before the runs [[D8]]; (e) the human ratings, which cannot be repeated with the same raters, although their analysis can be re-run from the published files; and (f) the Grok and Gemini page judgments, whose third-party tool settings cannot be reproduced. All other results can be re-run from the public code and data.

---

## Ethics statement

The human rating study involved five adult unpaid volunteers, recruited from the author's professional network, who rated text extracted from public web pages. Each rating package contained a study note, to be read first, which explained the task, that participation was voluntary and could be withdrawn, and that ratings would be published under a neutral code. Each rater confirmed by email that they agreed to take part and to be named in the acknowledgments. The note asked raters to confirm by email before starting; instead, each confirmation was recorded only after that rater had finished rating, so consent was not recorded in writing before rating. No rater withdrew. Raters are not authors. Raters were asked about their background and experience; the answers are kept private and are not published. Published rating files use neutral codes and hold no names and no start or end times. Pages shown to raters were saved offline with links, images and scripts removed. The author is an independent researcher without an institutional review board, and no formal ethics review was sought; the task involved no risk beyond ordinary computer work. All five raters stated, by email or text message, that they used no AI tool while rating.

---

## Declaration of generative AI and AI-assisted technologies in the manuscript preparation process

During the preparation of this work the author used Claude models (Anthropic) to assist with software development, code review, analysis scripts, checking reported numbers against result files, and drafting and editing the manuscript, supplement and response letter. A separate Claude agent made one of the two safety reviews of the web addresses and pages shown to human raters (Grok made the other), and a Claude model coded the post hoc error analysis of the human-rated pages after unblinding. Grok (xAI) models also wrote and reviewed code and reviewed the raters' practice notes, Gemini (Google) models reviewed code, the protocol and the CRAG harness, and part of the code was written with a coding model offered in a third-party coding-agent tool. Language models are also components of the evaluation: OpenAI gpt-5.6-luna as a blind pairwise page judge and as the answer and grading model of the CRAG test, and grok-4.5 and gemini-4-argon-medium as additional page judges on the human-rated pages, run through that third-party tool, whose settings the author could not control: "medium" (Grok's reasoning level, and part of the Gemini model id) was selected in the tool, and whether it was applied, the temperature and other settings could not be set or verified (Table S2); their verdicts are reported as supporting evidence only. GPT judged repeatedly, and an earlier Gemini model (Gemini 3.7 Flash) twice, during v0.1.4 development, and their reasons may have guided fixes. No Claude model served as a judge in any comparison reported in this version; the v0.1.4 Claude-judged results are superseded. Prompts, settings and verdicts are published with the repository. After using these tools, the author reviewed and edited the content as needed and takes full responsibility for the content of the published article.

---

## Acknowledgements

The author thanks the five volunteer raters, Devi Chandana, Satish Mahadevan, Anil Kumar Mangalparthi, Dinesh Reddy Musani and Vinod Kumar Reddy Veerapuram, and the reviewers, whose comments led to the stricter evaluation reported here. The retry signal for collapsed output was adapted from a design described for rs-trafilatura.

---

## References

[1] Lewis P, Perez E, Piktus A, Petroni F, Karpukhin V, Goyal N, et al. Retrieval-augmented generation for knowledge-intensive NLP tasks. Advances in Neural Information Processing Systems 2020;33:9459–74. arXiv:2005.11401.

[2] Foley M. WCXB: a multi-type web content extraction benchmark. arXiv:2605.21097, v1, 20 May 2026. https://doi.org/10.48550/arXiv.2605.21097. Data: https://doi.org/10.5281/zenodo.19316874 (CC-BY-4.0).

[3] Kohlschütter C, Fankhauser P, Nejdl W. Boilerplate detection using shallow text features. Proc 3rd ACM Int Conf Web Search and Data Mining (WSDM '10), 2010, p. 441–50. https://doi.org/10.1145/1718487.1718542.

[4] Peters ME, Lecocq D. Content extraction using diverse feature sets. Proc 22nd Int Conf World Wide Web (WWW '13 Companion), 2013, p. 89–90. https://doi.org/10.1145/2487788.2487828.

[5] Vogels T, Ganea O-E, Eickhoff C. Web2Text: deep structured boilerplate removal. Advances in Information Retrieval (ECIR 2018), LNCS, 2018, p. 167–79. https://doi.org/10.1007/978-3-319-76941-7_13.

[6] Leonhardt J, Anand A, Khosla M. Boilerplate removal using a neural sequence labeling model. Companion Proc The Web Conf 2020 (WWW '20), 2020, p. 226–9. https://doi.org/10.1145/3366424.3383547.

[7] Liu M, Peng J, Ning W, Chu P, Qiu J, Ma R, et al. Dripper: token-efficient main HTML extraction with a lightweight LM. arXiv:2511.23119, v3, 18 August 2026. https://doi.org/10.48550/arXiv.2511.23119.

[8] Wang F, Shi Z, Wang B, Wang N, Xiao H. ReaderLM-v2: small language model for HTML to Markdown and JSON. arXiv:2503.01151, 2025. https://doi.org/10.48550/arXiv.2503.01151.

[9] Pomikálek J. Removing boilerplate and duplicate content from web corpora [PhD thesis]. Brno: Masaryk University, Faculty of Informatics; 2011. Software: jusText, https://github.com/miso-belica/jusText [accessed 20 November 2026].

[10] Baburov Y, et al. python-readability (readability-lxml), version 0.9. GitHub, https://github.com/buriy/python-readability [accessed 20 November 2026].

[11] Barbaresi A. Trafilatura: a web scraping library and command-line tool for text discovery and extraction. Proc ACL-IJCNLP 2021: System Demonstrations, 2021, p. 122–31. https://doi.org/10.18653/v1/2021.acl-demo.15.

[12] Bevendorff J, Gupta S, Kiesel J, Stein B. An empirical comparison of web content extraction algorithms. Proc 46th Int ACM SIGIR Conf, 2023, p. 2594–603. https://doi.org/10.1145/3539618.3591920.

[13] Foley M. rs-trafilatura: web content extraction in Rust with page-type classification, version 0.1.1. GitHub, https://github.com/Murrough-Foley/rs-trafilatura [accessed 20 November 2026].

[14] Microsoft. MarkItDown, version 0.1.7. GitHub, https://github.com/microsoft/markitdown [accessed 20 November 2026].

[15] Crawl4AI. GitHub, https://github.com/unclecode/crawl4ai [accessed 20 November 2026].

[16] Tan J, Dou Z, Wang W, Wang M, Chen W, Wen J-R. HtmlRAG: HTML is better than plain text for modeling retrieved knowledge in RAG systems. Proc ACM Web Conf 2025 (WWW '25), 2025, p. 1733–46. https://doi.org/10.1145/3696410.3714546.

[17] BoilerPy3, version 1.0.7 (Python port of Boilerpipe). GitHub, https://github.com/jmriebold/BoilerPy3 [accessed 20 November 2026].

[18] Weinberger K, Dasgupta A, Langford J, Smola A, Attenberg J. Feature hashing for large scale multitask learning. Proc 26th Int Conf Machine Learning (ICML), 2009, p. 1113–20. https://doi.org/10.1145/1553374.1553516.

[19] Peddapudi BC. ChromeRAG, version 0.1.5. Zenodo, 2026. https://doi.org/10.5281/zenodo.24411402 (version 0.1.7: [[DOI-0.1.7]]; all versions: https://doi.org/10.5281/zenodo.22970289). Source: https://github.com/pedapudibhargav/ChromeRAG.

[20] Bar-Yossef Z, Rajagopalan S. Template detection via data mining and its applications. Proc 11th Int World Wide Web Conf (WWW), 2002, p. 580–91. https://doi.org/10.1145/511446.511522.

[21] Yi L, Liu B, Li X. Eliminating noisy information in web pages for data mining. Proc 9th ACM SIGKDD Int Conf Knowledge Discovery and Data Mining, 2003, p. 296–305. https://doi.org/10.1145/956750.956785.

[22] Yang X, Sun K, Xin H, Sun Y, Bhalla N, Chen X, et al. CRAG – Comprehensive RAG benchmark. Advances in Neural Information Processing Systems 37 (NeurIPS 2024), Datasets and Benchmarks Track, 2024. arXiv:2406.04744. https://doi.org/10.48550/arXiv.2406.04744.
