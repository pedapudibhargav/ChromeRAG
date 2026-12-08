# ChromeRAG: A Learned Boilerplate Filter for Web RAG Ingestion

**Target journal:** Elsevier *SoftwareX* (Original Software Publication)  
**Package:** `chromerag` (v0.1.7 for publication; all results for v0.1.5)  
**Draft status:** Revision 2 (manuscript SOFTX-D-26-01378). Source text for `scripts/fill_softwarex_docx.py`, which fills the official SoftwareX OSP Word template (v6, March 2026). Do not submit this Markdown file as-is. Supplementary tables S1–S14: `evaluations/2026-11-final/SUPPLEMENT.md`.

**Authors:** Bhargava Chary Peddapudi (Independent Researcher, Milpitas, California 95035, United States; ORCID: https://orcid.org/0009-0002-8523-8415)  
**Corresponding email:** pedapudibhargav@gmail.com

---

## Abstract

Menus, banners and footers pollute web pages indexed for retrieval-augmented generation. ChromeRAG, a Python package, turns HTML into Markdown, front matter, heading-aware chunks and warnings in one CPU-only call. Its learned model was trained without known test-split domains, but rules were written while the WCXB test split was in use. On those 511 pages, without front matter, version 0.1.5 reaches word F1 0.884 against Trafilatura's 0.860, gaining mainly on forums, chiefly with forum software seen in training; its default output ties Trafilatura, and rs-trafilatura ties ChromeRAG in F1. On 75 pages from author-approved sites, replacing the planned draw in ChromeRAG's favor, raters preferred it to Trafilatura (net +0.23 [+0.01, +0.42], fragile), mainly on 10 forum pages. Answer scores on CRAG, a RAG question-answering benchmark, did not measurably differ.

**Keywords:** retrieval-augmented generation; HTML extraction; boilerplate removal; main content extraction; Markdown; Python

---

## Motivation and significance

**Chrome pollutes RAG indexes.** Retrieval-augmented generation grounds a language model in retrieved passages [1], often from web pages. Each page mixes its content with site-wide "chrome": navigation, cookie banners, calls to action, related-article lists and footers. Embedded naively, it can recur in every page's chunks, waste context and crowd out content. We met the problem while preparing pages for a retrieval-drift study (under review; https://pedapudibhargav.github.io/vector-drift-study/). Support forums and question-and-answer threads are where extractors tuned for news articles lose most [2].

**Related software.** Learned main-content detectors range from shallow text features with decision trees [3] and tree ensembles over diverse features [4], to neural sequence labeling [5, 6] and small language models [7, 8]. Heuristic extractors include jusText [9], Readability [10] and Trafilatura [11]; a comparison on eight datasets found no extractor best on every page genre [12]. The WCXB benchmark [2] adds forum, service, listing, product and collection pages; its leading system, rs-trafilatura [13], routes pages through a learned page-type classifier. Converters such as MarkItDown [14] and Crawl4AI [15] produce Markdown for language-model pipelines, and HtmlRAG [16] prunes HTML at query time.

**Contribution.** ChromeRAG combines, in one offline, CPU-only call, four features that no tool in Table 1 offers together: Markdown with Schema.org front matter, heading-aware chunks, input-quality warnings and three content-priority modes. Its measured advantage is on forums (Section 3.3). Its model was trained without any known test-split domain. No algorithm or single feature is new: the block classifier follows [3, 4] with gradient-boosted trees, and some rules are adapted from Trafilatura. It also offers evaluation practice: an ablation that dropped components without measured benefit (some rule groups and two detectors), and public protocols and result files, with what cannot be re-run listed in Table S13.

Table 1. Related software, with WCXB test F1 on the same 511 pages: published [2] and our own run (n/p: not published; ChromeRAG raw output 0.853).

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

**What ChromeRAG provides.** A *learned block filter*, switchable *chrome rules* and detectors, and optional, experimental *site-template chrome elimination* (STCE), applied only with a site model, which `batch` learns only with `--learn` (since 0.1.7, as STCE has no measured benefit).

---

## Software description

### Software architecture

ChromeRAG is a Python package (`src/chromerag`, about 7,400 lines) built on BeautifulSoup/lxml and NumPy. All results here are for version 0.1.5 [19]. The version for publication is 0.1.7: 0.1.6 fixed `chunks()`, and 0.1.7 makes STCE learning in `batch` opt-in. Extraction is unchanged: `extract` Markdown is byte-identical in 0.1.5, 0.1.6 and 0.1.7 on all 511 WCXB test and 75 human-set pages (sanitized rater copies), as is `batch` without a site model on the 511 test pages (Table S11). Each document passes through six stages (Fig. 1), and each component can be switched off.

<!-- FIG 1 -->

*Stages 1–2: input gate and schema.* Thin or script-heavy inputs produce warnings. JSON-LD and Microdata become YAML front matter (title, type, description, last-updated date, author, breadcrumb).

*Stage 3: cleaning and rules.* Scripts, styles and hidden nodes are removed. Thirteen YAML rules, each with evidence and a fixture, drop consent managers, share bars and patterns adapted from Trafilatura's discard list; Trafilatura-style density passes then drop link-dense blocks and leaves with fewer than 8 ASCII letters or digits. Generic detectors remove tables of contents, comment sections, calls to action, share strips and a footer-like tail, each with guards that protect main content (Table S12). If a site model is supplied, STCE removes blocks whose signature (a hash of tag, id, classes and role) it lists.

*Stage 4: chrome pruning.* Landmark and class-word rules (`nav`, `footer`, cookie, sidebar) remove subtrees unless they hold `<main>` or most of the page's running text.

*Stage 5: learned block filter.* Each text block is described by 535 features: 12 for its tag, 75 numeric ones (text shape, position, ancestors, enclosing box, neighbors, repetition, title overlap) and 448 feature-hashed [18] words from class and id names, its first two words and the headings above it (Table S12). Gradient-boosted trees (300 of depth 6, scikit-learn) give the probability that it is main content; the exported 152,432-byte model runs with NumPy only. A block is kept at probability 0.30 (`coverage`), 0.50 (`balanced`, default) or 0.70 (`precision`); these thresholds were set by hand, not fitted, while the test split was in use. With the filter off, an older score of link and text density decides instead. Structure rules keep the `h1`, headings above kept content and the lead paragraph; a table rescue keeps data tables under kept headings; and nearly empty output triggers a retry in `coverage` mode. A warning fires when the F1 that the model's own probabilities predict, with no reference, is below 0.70 (Table S12).

*Stage 6: Markdown.* Tables, headings, lists and fenced code keep their structure.

*Training.* The 0.1.5 model is trained on a strict subset of the public WCXB `dev/` folder: of its 1,473 pages with at least 30 reference words, the 139 that duplicate test pages and the 96 whose registrable domain occurs in the test split are removed, leaving 1,238 (1,233 yield features). A block from the `coverage` pipeline is labeled main content if at least half of its word trigrams occur in the reference; blocks matching annotated chrome are negatives. Block weights are word counts, doubled for annotated chrome and capped at 120. scikit-learn's default early stopping set aside a stratified random 10% of the 112,436 blocks but never triggered (all 300 trees were built), so the trees are fitted on the other 90%. `poc/rebuild_strict.sh` reproduces the model byte for byte, and a test checks that no training domain is a test domain (Table S12).

*Testing.* The 0.1.7 pytest suite has 375 tests: 373 pass and 2 skip without optional data (LlamaIndex, WCXB). `ci.yml` runs ruff and pytest on every push and pull request on Linux, macOS and Windows (Python 3.11 and 3.13).


### Software functionalities

`ChromeRAG(config=..., site_chrome=...)` is the main API, and `PipelineConfig.from_priority()` selects the mode. `extract(html, url=None)` returns an `ExtractResult` with `markdown`, `front_matter`, `warnings`, `input_quality` and `diagnostics`. `result.chunks()` splits the Markdown into chunks of up to about 180 words inside heading sections, never cutting a paragraph, code block or table, so one long block can exceed it (516 of 6,007 WCXB test chunks; up to 5,190 words; Table S11), and chunks should be checked against the embedder's token limit; a short section merges into its neighbor. Each chunk has a heading path and `embed_text`, the body preceded by that path. In 0.1.5 the chunker dropped a short section without a merge partner and could reorder text, losing 7,445 of 743,901 words on 137 of the 511 WCXB test pages and reordering words on 4; 0.1.6 loses and reorders none, and its tests check every word and its order (Table S11); `chunks()` has not been evaluated in a retrieval test. Table 2 lists the command-line tasks. The package needs Python 3.11 or later, installs with `pip install chromerag` [19] and has four direct dependencies.

Table 2. ChromeRAG command-line interface.

| Task | Command | Output |
|---|---|---|
| One page | chromerag extract page.html -o page.md --priority balanced | Markdown; --explain lists fired rules; --chunks writes JSON lines; --fail-on-thin exits with code 3 |
| Learn site chrome (experimental) | chromerag learn pages/ -o site.json --min-pages 3 | JSON site model grouped by host and path prefix |
| Batch | chromerag batch pages/ -o out/ --chrome-model site.json | One Markdown file per page and a summary flagging thin pages; --learn mines a site model first (off by default since 0.1.7) |

---

## Illustrative examples

### Pages to Markdown and chunks

`examples/site/` holds four synthetic documentation pages with a menu, cookie banner, event notice, sales call to action and footer. Version 0.1.7 on `pricing.html`:

```python
from chromerag import ChromeRAG
html = open("examples/site/pricing.html").read()
result = ChromeRAG().extract(html, url="https://docs.example.com/docs/pricing")
chunk = next(iter(result.chunks()))
```

Output (front matter shortened):

```
title: Plans and pricing
# Plans and pricing
Every plan includes unlimited local runs. Hosted runs are billed per compute minute, ...
## Reference table
| Plan | Hosted minutes | Monthly price (USD) |
```

Menu, banner, notice, call to action and footer are removed. `chunk.heading_path` is ("Plans and pricing", "Reference table"), and `chunk.embed_text` begins "Plans and pricing > Reference table", then the text. STCE, an established idea [20, 21], only stores per-site block patterns and changes no model or rule, so ChromeRAG is not self-improving; on these pages `batch` Markdown is byte-identical with and without a site model.

### Evaluation design

Five evaluations each answer one question (Table S14). (1) *WCXB test split* [2]: does the output match human-reviewed main content? Only the learned model is held out: while rules were written, earlier code was scored on the full split 12 times after the freeze-0.1.3 run, and some rule groups were kept only if test F1 held (Table S1a). (2) *Ablation* on development pages: which components matter? (3) *Human rating* of 75 pages: do people prefer the output? AI judges there are supporting evidence. (4) *GPT judging of 296 new pages*, sampled after the freeze from top-ranked sites outside all earlier domains, fetched on 1 November 2026: does a judge prefer it on unseen pages? (5) *CRAG answer test*, supporting evidence: does the extractor change answer scores? Version 0.1.5 was frozen (tag `freeze-0.1.5`) before any held-out run of its own code. No extraction code, model or rule changed afterwards (Table S11). The first submission misstated this use (Table S14).

### WCXB test split

WCXB [2] has human-reviewed main content for pages of seven types. Word F1 compares an output's bag of words with the reference; "with" and "without" snippet rates test that required text is present and listed chrome absent. All tools, BoilerPy3 1.0.7 [17] included, receive the same HTML and no site model. Trafilatura 2.2.0 runs as planned without metadata and without comments (tables on); a run with comments was added in review. jusText 3.0.2 uses its English stop list; 46 of its 48 empty outputs stay empty with relaxed thresholds (Table S3). Paired percentile intervals use 5,000 resamples of 444 sites.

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

Against Trafilatura, the primary comparison, balanced ChromeRAG gains +0.024 [+0.008, +0.042]; on 311 pages whose domain is not in `dev/` it gains +0.030 (Table S3). Front matter is removed in the main comparison because the WCXB reference [2] holds body text only. The raw default output, with front matter, ties Trafilatura (−0.006 [−0.022, +0.010]). Against Trafilatura with comments, ChromeRAG gains +0.027 overall and +0.103 [+0.053, +0.165] on forums: smaller on forums, but above zero (Table S10). rs-trafilatura ties ChromeRAG in F1 (+0.007 [−0.013, +0.025]) and keeps more required text (with-rate +0.105) and more listed chrome (without-rate +0.041); like ChromeRAG, it was developed on the development set [2]. Rules added while the split was in use left F1 unchanged but lowered both snippet rates (compared with the freeze-0.1.3 code run with the 0.1.5 model), so ChromeRAG's low without-rate may partly reflect that use. The older rules were also built on the full `dev/` folder, test duplicates included (Table S3).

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

The gain comes from forums (Fig. 2) and, less certainly, products and collections. The split holds out domains, not forum software. In a post hoc check with a mechanical platform detector (revised after a first look; Table S4), the gain is +0.157 on 34 forum pages whose forum software occurs on training forums and +0.059 [−0.071, +0.187] on 13 whose software does not; against Trafilatura with comments, +0.106 and the same +0.059. The forum gain is thus shown mainly on forum software seen in training; elsewhere it is uncertain. Median time per page (Fig. 3) is 39.6 ms for ChromeRAG and 14.2 ms for Trafilatura.

<!-- FIG 2 -->

<!-- FIG 3 -->

### Component ablation

The ablation uses five-fold cross-validation grouped by registrable domain on the 1,238 strict development pages (Tables 5, S5). Only the learned model is cross-validated; rules, detectors and thresholds were developed on the full `dev/` folder, test duplicates included, which favors the full pipeline. A rule, written in the author's private notes before the runs (see `evaluations/2026-11-final/history_export/`), dropped any component whose removal neither lowered F1 nor raised the without-snippet rate: five Trafilatura-derived rule groups, 16 documentation-framework rules and two detectors. Structure rules and table rescue were kept as disclosed exceptions; the consent rules and two Trafilatura-derived groups also met the rule but remain as switches, as decisions were made on runs before the final rebuild (Table S5). The learned filter carries the gain: without it F1 falls by 0.030, to 0.830.

Table 5. Ablation on strict development pages (balanced; change against the full pipeline, F1 0.859, without-rate 0.055; intervals and method in Tables S5 and S5b).

| Removed or changed | ΔF1 | ΔWithout |
|---|---|---|
| Learned filter (density score instead) | −0.0296 | +0.0210 |
| Rules, detectors, density passes and pruning (filter only) | −0.0188 | +0.1491 |
| Chrome pruning | −0.0062 | +0.0470 |
| Structure rules (kept) | +0.0003 | −0.0069 |
| Shallow features only (22) | −0.0157 | +0.0321 |

### Human rating with AI judges

Five unpaid volunteers from the author's professional network, not authors, rated 75 pages from 48 sites on an author-approved list of mainstream sites. A blind offline app showed the saved page text and three outputs in random order (ChromeRAG balanced, Trafilatura, Readability), with difference highlighting on by default. Raters ticked the best output and scored content kept and noise left in (1–5) under a written rubric (Table S9). Before any rating, the analysis was fixed (public tag `human-set-plan-2026-11`), and the author fixed forums at 10 of 75 pages, as two could support no forum statement, knowing that forums suit ChromeRAG (protocol amendment, 2 November 2026). GPT, Grok and Gemini judged the same outputs in pairs; their verdicts were saved before any rating was read (Table S2).

*Set replacement.* Before any rater saw it, this set replaced the protocol's random draw from the 296 new pages, for rater safety. The replacement favored ChromeRAG: GPT's net against Trafilatura was +0.03 (34–32–9, totaled post hoc) on the planned draw and +0.20 (42–27–6) on the new set before the swaps. After the AI judges' totals were seen, two rules on word counts, not on which tool did better, swapped 5 pages (Table S6). rs-trafilatura was not run on this set or the 296 new pages. On the raters' sanitized page copies, Trafilatura with comments gives the same output as without (Table S10).

Table 6. Net preference for ChromeRAG (share of pages won minus share lost; 95% site-bootstrap interval). AI judges: gpt-5.6-luna (OpenAI API); grok-4.5 and gemini-4-argon-medium (third-party tool; supporting evidence only).

| Judge | vs Trafilatura, all 75 | Forums (10) | Without forums (65) | vs Readability, all 75 |
|---|---|---|---|---|
| Humans | +0.23 [+0.01, +0.42] | +0.80 [+0.60, +1.00] | +0.14 [−0.09, +0.35] | +0.33 [+0.13, +0.52] |
| GPT | +0.21 [−0.03, +0.44] | +0.60 [+0.00, +1.00] | +0.15 [−0.09, +0.39] | +0.35 [+0.12, +0.56] |
| Grok (supporting) | +0.25 [+0.03, +0.48] | +1.00 [+1.00, +1.00] | +0.14 [−0.09, +0.37] | +0.32 [+0.08, +0.54] |
| Gemini (supporting) | +0.25 [+0.01, +0.48] | +1.00 [+1.00, +1.00] | +0.14 [−0.11, +0.39] | +0.33 [+0.10, +0.55] |

The primary outcome (Fig. 4), the overall net against Trafilatura, is above zero (32 wins, 15 losses, 28 ties), mainly from the 10 forum pages; outside forums the interval includes zero. Like the AI judges, humans favored the longer output; on 25 pages of similar length the net is +0.12 [−0.16, +0.40]. Agreement among raters is low (Krippendorff's α 0.42). Post hoc checks, such as dropping 34 pages on WCXB domains (+0.22 [−0.05, +0.46]), agree in direction, but some intervals include zero (Tables S6, S14). With a replaced set, low agreement and intervals near zero, this result is fragile.

<!-- FIG 4 -->

On the 296 new pages the protocol's primary GPT net against Trafilatura is +0.15, but longer outputs won 65% of decided pairs and a fixed-order check from the same scores ties 74–74, so this is weak evidence (Table S8).

### Answer-level test on CRAG (supporting evidence)

CRAG [22] supplies independently written questions with up to five web pages each. The harness cuts each tool's output into chunks of up to 200 BM25 tokens (not `chunks()`; Trafilatura without comments), BM25 (deterministic, CPU-only, no embedding model to choose) retrieves the top five from that question's own pages, and gpt-5.6-luna answers from them (context cap 1,200 tokens); the same model grades its own answers (score: accurate minus incorrect). Of 1,335 split-1 questions, 557 remained after excluding knowledge-graph questions (non-empty `popularity`, as the CRAG documentation defines them), false-premise and fast-changing or real-time ones; 500, drawn at random, were run once on the frozen code. The filter was fixed before scoring and applies to both tools (Table S7). Balanced ChromeRAG scores 0.306 and Trafilatura 0.298 (+0.008 [−0.040, +0.054]), with approximately 17% fewer indexed BM25 tokens per page (1,948 against 2,335): answer scores did not measurably differ, which is not a claim of equivalence. Answers and per-question labels were later lost, so the intervals cannot be recomputed (Table S7). This per-question lexical test cannot show two effects. In dense retrieval, chrome is mixed into each chunk's single vector; in a shared corpus, repeated chrome yields near-duplicate chunks that can crowd the top results. Neither was tested. Measured were fewer indexed tokens and a similar share of short gold answers in the top five (95 and 96 of 175 questions; no interval), not whether the removed tokens were chrome (Table S7).

---

## Impact

**Improving an existing workflow.** ChromeRAG replaces per-site chrome expressions with one offline step that reports which rules and detectors fired. Its measured advantage is on forums: +0.149 F1 on WCXB (+0.103 against Trafilatura with comments), shown mainly on forum software seen in training, and, on a set that replaced the planned draw, a human net of +0.80 on 10 forum pages from 6 sites (fragile; platforms not analyzed). It trails Trafilatura on WCXB articles by 0.012. On products it trails only in development-set cross-validation (Table S4); the test split shows +0.081 with a wide interval.

**When to use ChromeRAG.** ChromeRAG fits pipelines that want Markdown with front matter and heading paths from one CPU-only Python call, and English forum corpora. Trafilatura is about 2.8 times faster and slightly better on articles, so it suits large article or news crawls. rs-trafilatura ties ChromeRAG in F1 and keeps more required text, with more chrome; users who value recall may prefer it. As shipped, it does not suit non-Latin-script pages: on synthetic Russian and Hindi pages it removes the body text; `--priority coverage`, as the warning suggests, does not help, but `trafilatura_micro=False`, a Python setting with no command-line switch, does (Table S12).

**Integration pathways.** Optional LangChain and LlamaIndex components put the front matter into document metadata, so every chunk carries the page's front matter.

**Research artifacts.** The strict split, ablation switches, protocols and the blind rating app (`evaluators/`) are reusable for other extractors.

**Adoption.** ChromeRAG was released on PyPI and GitHub in September 2026, so usage figures are not yet meaningful.

**Limitations.** (i) JavaScript rendering is left to the crawler; shells are flagged, not recovered. (ii) Training data are mostly English, features use English stop words, and there is no language detection; a synthetic German page passes. No WCXB test page declares another language in `<html lang>`, and none is mostly non-Latin script (Table S12). (iii) The full pipeline is not validated on a benchmark never consulted; product and collection results rest on 28 and 34 pages. (iv) The human set replaced the planned draw in ChromeRAG's favor, and 5 pages were swapped after AI totals were seen. Raters had a highlighting aid the AI judges lacked, and written consent followed rating. (v) AI judges and humans favor longer outputs. Grok and Gemini settings and blinding could not be verified, and GPT and Gemini models also judged during development (AI declaration). (vi) The CRAG test used only BM25 retrieval, one model graded its own answers, and the answers and labels were lost. (vii) STCE, now opt-in, shows no benefit in 0.1.7 (Table S11). (viii) Extractors marked "not run" in Table 1 need unmaintained dependencies or a GPU; the shallow features of [3] were only approximated (Table S5b). (ix) The benchmark's author also develops a competing extractor; we use its public data with our own scorer, pages and raters.

---

## Conclusions

With its model trained without known test-split domains, ChromeRAG gains 0.024 F1 over Trafilatura on the previously consulted test split, mostly on forums, chiefly with forum software seen in training; against Trafilatura with comments the forum gain is smaller but above zero, and uncertain on other forum software. Its raw output ties Trafilatura, rs-trafilatura ties it in F1, and it trails slightly on articles. On a set that replaced the planned draw, human raters preferred it, mainly on 10 forum threads, a fragile result; CRAG answer accuracy did not measurably differ. A benchmark never consulted remains to be run. Planned work: multilingual training, a retrieval test of `chunks()`, and a smaller, possibly faster feature set (Table S5b).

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

The software, the model, the training, evaluation and rating code and all aggregate and per-page results are openly available at https://github.com/pedapudibhargav/ChromeRAG under the MIT license. Version 0.1.5, the evaluated version, is archived at Zenodo (doi: 10.5281/zenodo.24411402); version 0.1.7, the version for publication, is archived at Zenodo (doi: 10.5281/zenodo.24986717). Evaluation folders: `evaluations/2026-11-final/` (protocol, rubric, page lists, results for the WCXB test split, CRAG, the 296 new pages, AI judges on the human set, revision rows, held-out ledger, post hoc analyses, the second-round checks in `results/round2_checks/`, and supplementary tables S1–S14 in `SUPPLEMENT.md`) and `evaluations/2026-10-v0.1.3/` (strict split manifest, strict cross-validation and ablation, the v0.1.3–v0.1.4 held-out ledger and round hashes). The rating app and analyzer are in `evaluators/`; pseudonymized human ratings and the label key are in `evaluations/2026-11-final/human_set_ratings/`, and post hoc analyses in `evaluations/2026-11-final/results/human_set_analysis/` and `results/posthoc_round2/`. WCXB (CC-BY-4.0) and CRAG (CC BY-NC 4.0) are obtained from their authors' releases. Third-party HTML pages are not redistributed. The order of code freeze, protocol, pages, rubric and the human-set analysis plan is shown by the commit dates of the public tags `freeze-0.1.5`, `protocol-2026-11`, `protocol-2026-11a`, `pages-2026-11`, `rubric-2026-11`, `human-set-plan-2026-11` and `rater-kit-2026-11`.

What cannot be re-run independently (details in Table S13): (a) extraction on the 296 new pages, because their raw HTML was not retained; their URLs, HTML and output hashes and the judgments are published, and a new fetch would return different pages; (b) the CRAG answers and per-question labels, which were saved during the November runs and later lost with a deleted working folder, so the CRAG intervals are quoted from the result files and cannot be recomputed, and a rerun would produce new answers; (c) later commits cited in the supplement (the AI verdicts on the human set, six protocol amendments made before rating, and harness commits), which are in the author's private development history; a redacted export with SHA-256 of the originals is in `evaluations/2026-11-final/history_export/`, and the originals are available to the editor on request; (d) the ablation decision rule, which was written in the author's private notes before the runs; its text and date evidence (a local session log, not tamper-proof) are in the same folder; (e) the human ratings, which cannot be repeated with the same raters, although their analysis can be re-run from the published files; (f) the Grok and Gemini page judgments, whose third-party tool settings cannot be reproduced; and (g) the human-set page HTML, whose originals were not retained; only the sanitized copies given to raters were kept, and they are not redistributed, so checks on them (Tables S10, S11) cannot be repeated by others. The WCXB rows, strict training, ablation, chunk integrity on WCXB and the non-English check can be re-run from the public code and data (Table S13).

---

## Ethics statement

The human rating study involved five adult unpaid volunteers, recruited from the author's professional network, who rated text extracted from public web pages. Each rating package contained a study note, to be read first, which explained the task, that participation was voluntary and could be withdrawn, and that ratings would be published under a neutral code. Each rater confirmed by email that they agreed to take part and to be named in the acknowledgments. The note asked raters to confirm by email before starting; instead, each confirmation was recorded only after that rater had finished rating, so consent was not recorded in writing before rating. No rater withdrew. Raters are not authors. Raters were asked about their background and experience; the answers are kept private and are not published. Published rating files use neutral codes and hold no names and no start or end times. Pages shown to raters were saved offline with links, images and scripts removed. The author is an independent researcher without an institutional review board, and no formal ethics review was sought; the task involved no risk beyond ordinary computer work. All five raters stated, by email or text message, that they used no AI tool while rating.

---

## Declaration of generative AI and AI-assisted technologies in the manuscript preparation process

During the preparation of this work the author used Claude models (Anthropic) to assist with software development, code review, analysis scripts, checking reported numbers against result files, and drafting and editing the manuscript, supplement and response letter. A separate Claude agent made one of the two safety reviews of the web addresses and pages shown to human raters (Grok made the other), and a Claude model coded the post hoc error analysis of the human-rated pages after unblinding. Grok (xAI) models also wrote and reviewed code and reviewed the raters' practice notes, Gemini (Google) models reviewed code, the protocol and the CRAG harness, and part of the code was written with a coding model offered in a third-party coding-agent tool. Language models are also components of the evaluation: OpenAI gpt-5.6-luna as a blind pairwise page judge and as the answer and grading model of the CRAG test, and grok-4.5 and gemini-4-argon-medium as additional page judges on the human-rated pages, run through that third-party tool, whose settings the author could not control: "medium" (Grok's reasoning level, and part of the Gemini model id) was selected in the tool, and whether it was applied, the temperature and other settings could not be set or verified (Table S2); their verdicts are reported as supporting evidence only. GPT judged repeatedly, and an earlier Gemini model (Gemini 3.7 Flash) twice, during v0.1.4 development, and their reasons may have guided fixes. No Claude model served as a judge in any comparison reported in this version; the v0.1.4 Claude-judged results are superseded. Prompts, settings and verdicts are published with the repository, except the lost CRAG answers and labels (Table S13). After using these tools, the author reviewed and edited the content as needed and takes full responsibility for the content of the published article.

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

[19] Peddapudi BC. ChromeRAG, version 0.1.5. Zenodo, 2026. https://doi.org/10.5281/zenodo.24411402 (version 0.1.7: https://doi.org/10.5281/zenodo.24986717; all versions: https://doi.org/10.5281/zenodo.22970289). Source: https://github.com/pedapudibhargav/ChromeRAG.

[20] Bar-Yossef Z, Rajagopalan S. Template detection via data mining and its applications. Proc 11th Int World Wide Web Conf (WWW), 2002, p. 580–91. https://doi.org/10.1145/511446.511522.

[21] Yi L, Liu B, Li X. Eliminating noisy information in web pages for data mining. Proc 9th ACM SIGKDD Int Conf Knowledge Discovery and Data Mining, 2003, p. 296–305. https://doi.org/10.1145/956750.956785.

[22] Yang X, Sun K, Xin H, Sun Y, Bhalla N, Chen X, et al. CRAG – Comprehensive RAG benchmark. Advances in Neural Information Processing Systems 37 (NeurIPS 2024), Datasets and Benchmarks Track, 2024. arXiv:2406.04744. https://doi.org/10.48550/arXiv.2406.04744.
