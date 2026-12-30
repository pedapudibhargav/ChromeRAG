import { CiteTabs } from "@/components/Cite"
import { PageHead, Section } from "@/components/Layout"
import { Button } from "@/components/ui/button"
import { EVAL, ORCID, PAPER, PAPER_DOI, SOFTWARE, SOFTWARE_DOI, at, source } from "@/lib/site"

// Abstract as published (papers/softwarex/SOFTWAREX_EXPANDED.md). The article is open access under CC BY 4.0.
const ABSTRACT =
  "Menus, banners and footers pollute web pages indexed for retrieval-augmented generation. ChromeRAG, a Python package, turns HTML into Markdown, front matter, heading-aware chunks and warnings in one CPU-only call. Its learned model was trained without known test-split domains, but rules were written while the WCXB test split was in use. On those 511 pages, without front matter, version 0.1.5 reaches word F1 0.884 against Trafilatura's 0.860, gaining mainly on forums, chiefly with forum software seen in training; its default output ties Trafilatura, and rs-trafilatura ties ChromeRAG in F1. On 75 pages from author-approved sites, replacing the planned draw in ChromeRAG's favor, raters preferred it to Trafilatura (net +0.23 [+0.01, +0.42], fragile), mainly on 10 forum pages. Answer scores on CRAG, a RAG question-answering benchmark, did not measurably differ."

// CITATION.cff
const VERSIONS = [
  { version: "0.1.10", doi: "10.5281/zenodo.25782731", note: "security fix for the page-fetching servers; same extraction as 0.1.9" },
  { version: "0.1.9", doi: "10.5281/zenodo.25744983", note: "non-Latin text kept, baseline command; same output as 0.1.5 on the 511 test pages" },
  { version: "0.1.8", doi: "10.5281/zenodo.25464800", note: "integrations; same extraction as 0.1.5" },
  { version: "0.1.7", doi: "10.5281/zenodo.24986717", note: "version published with the article; same extraction as 0.1.5" },
  { version: "0.1.5", doi: "10.5281/zenodo.24411402", note: "version evaluated in the article" },
]

export default function Paper() {
  return (
    <>
      <PageHead title="ChromeRAG: A learned boilerplate filter for web RAG ingestion">
        <p>
          <a href={ORCID}>Bhargava Chary Peddapudi</a>, independent researcher
          <br />
          SoftwareX, volume 37 (2027), article 103360
          <br />
          <a href={PAPER}>https://doi.org/{PAPER_DOI}</a>
        </p>
        <p className="flex flex-wrap items-center gap-4">
          <Button asChild size="lg">
            <a href={PAPER}>Read the article</a>
          </Button>
          <span className="text-base text-muted-foreground">Open access, CC BY license</span>
        </p>
      </PageHead>

      <Section title="Abstract" id="abstract">
        <p className="mt-5 max-w-[46rem]">{ABSTRACT}</p>
        <p className="mt-4 max-w-[46rem] text-[0.95rem] text-muted-foreground">
          Keywords: retrieval-augmented generation, HTML extraction, boilerplate removal, main content extraction, Markdown,
          Python
        </p>
      </Section>

      <Section title="How to cite" id="cite">
        <div className="mt-6">
          <CiteTabs />
        </div>
      </Section>

      <Section title="Which record should I cite?">
        <dl className="mt-6 max-w-[56rem] divide-y border-y">
          <div className="grid gap-x-8 gap-y-1 py-4 sm:grid-cols-[17rem_1fr]">
            <dt>Please cite</dt>
            <dd>
              <strong>The article</strong>, for the method, the results and the tool: <a className="link" href={PAPER}>{PAPER_DOI}</a>
            </dd>
          </div>
          <div className="grid gap-x-8 gap-y-1 py-4 sm:grid-cols-[17rem_1fr]">
            <dt>Exact code version</dt>
            <dd>
              Name the version you ran in the text, next to the article. <code>chromerag --version</code> prints it. If readers
              need the same code, these DOIs point to it:
              <ul className="mt-3 space-y-1 text-[0.95rem]">
                {VERSIONS.map((v) => (
                  <li key={v.version}>
                    <span className="font-mono">{v.version}</span>{" "}
                    <a className="link" href={`https://doi.org/${v.doi}`}>
                      {v.doi}
                    </a>
                    , {v.note}
                  </li>
                ))}
                <li>
                  Other and newer versions: <a className="link" href={SOFTWARE}>{SOFTWARE_DOI}</a>, which always opens the
                  latest one
                </li>
              </ul>
            </dd>
          </div>
        </dl>
      </Section>

      <Section title="Why do I see other scores elsewhere?">
        <div className="prose-copy mt-5">
          <p>
            The published score is 0.884 on 511 pages, for version 0.1.5, without the metadata block at the top of the output. With
            that block it is 0.853. Earlier texts about ChromeRAG give 0.907 or 0.902.
            Those belong to earlier versions, whose model had been trained on websites that also appear in the test pages, and
            the 0.907 was measured on 372 of the pages. They are replaced by the article. Please do not cite them.
          </p>
          <p>
            Even 0.884 is not a clean held-out score, because the test pages were consulted during development. The article says
            so, and so does <a href={at("compare/")}>the comparison on this site</a>.
          </p>
        </div>
      </Section>

      <Section title="Data and material">
        <ul className="prose-copy mt-5 list-disc space-y-3 pl-5">
          <li>
            <a href={EVAL}>Protocol, page lists, per-page results and ratings</a>
          </li>
          <li>
            <a href={source("evaluations/2026-11-final/SUPPLEMENT.md")}>Supplementary tables S1 to S14</a>, with a list of what
            can and cannot be run again (S13)
          </li>
          <li>
            <a href={at("baseline/")}>A command that reproduces the benchmark score</a>
          </li>
        </ul>
      </Section>
    </>
  )
}
