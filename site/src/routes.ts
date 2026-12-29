import type { ComponentType } from "react"
import { ORCID, ORIGIN, PAPER, PAPER_DOI, PAPER_TITLE, PYPI, REPO, SOFTWARE, SOFTWARE_DOI, VERSION } from "@/lib/site"

export type Route = {
  path: string
  title: string
  description: string
  name: string
  load: () => Promise<{ default: ComponentType }>
  /** Module file of the page, for preloading. */
  module: string
  jsonLd?: object[]
  meta?: [name: string, content: string][]
}

const home = `${ORIGIN}/ChromeRAG/`
const person = { "@type": "Person", name: "Bhargava Chary Peddapudi", "@id": ORCID, sameAs: ORCID }

const article = {
  "@type": "ScholarlyArticle",
  "@id": PAPER,
  headline: PAPER_TITLE,
  name: PAPER_TITLE,
  author: person,
  datePublished: "2026-12-19",
  isPartOf: {
    "@type": "PublicationVolume",
    volumeNumber: "37",
    isPartOf: { "@type": "Periodical", name: "SoftwareX" },
  },
  pagination: "103360",
  identifier: { "@type": "PropertyValue", propertyID: "DOI", value: PAPER_DOI },
  sameAs: PAPER,
  url: PAPER,
  license: "https://creativecommons.org/licenses/by/4.0/",
  isAccessibleForFree: true,
}

const software = {
  "@type": ["SoftwareSourceCode", "SoftwareApplication"],
  "@id": `${home}#software`,
  name: "ChromeRAG",
  description:
    "Python library and command-line tool that removes boilerplate from web pages and returns the main text as Markdown and chunks for retrieval-augmented generation.",
  url: home,
  codeRepository: REPO,
  downloadUrl: PYPI,
  softwareVersion: VERSION,
  programmingLanguage: "Python",
  applicationCategory: "DeveloperApplication",
  operatingSystem: "Linux, macOS, Windows",
  license: "https://spdx.org/licenses/MIT",
  isAccessibleForFree: true,
  author: person,
  identifier: { "@type": "PropertyValue", propertyID: "DOI", value: SOFTWARE_DOI },
  sameAs: [SOFTWARE, PYPI],
  citation: { "@id": PAPER },
}

export const ROUTES: Route[] = [
  {
    path: "",
    name: "Home",
    title: "ChromeRAG: boilerplate removal for web RAG in Python",
    description:
      "Turn saved web pages into clean Markdown and chunks with headings. Runs on a CPU, no API key. See where it wins, ties and loses against Trafilatura.",
    load: () => import("@/pages/Home"),
    module: "src/pages/Home.tsx",
    jsonLd: [software, article],
  },
  {
    path: "how-it-works/",
    name: "How it works",
    title: "How ChromeRAG decides what to keep on a web page",
    description:
      "Six steps from HTML to Markdown, the 535 features the model looks at, the training pages, and the cases where it goes wrong.",
    load: () => import("@/pages/HowItWorks"),
    module: "src/pages/HowItWorks.tsx",
  },
  {
    path: "compare/",
    name: "Compare",
    title: "Trafilatura, Readability, MarkItDown, ChromeRAG compared",
    description:
      "Same 511 pages, same scorer: F1 by page type, human ratings, output size and speed, with the cases where each web content extractor is the better choice.",
    load: () => import("@/pages/Compare"),
    module: "src/pages/Compare.tsx",
  },
  {
    path: "compare/pages/",
    name: "Scores by page",
    title: "Per-page scores: 8 extractors on 511 web pages",
    description:
      "Search and sort the word F1 of eight web content extractors on every page of the WCXB test split, including the pages where ChromeRAG fails.",
    load: () => import("@/pages/ComparePages"),
    module: "src/pages/ComparePages.tsx",
  },
  {
    path: "forums/",
    name: "Forums",
    title: "Extract forum threads from HTML without losing replies",
    description:
      "Measured on 51 forum pages: how much of each thread ChromeRAG and Trafilatura keep, on which forum software, and when to use another tool.",
    load: () => import("@/pages/Forums"),
    module: "src/pages/Forums.tsx",
  },
  {
    path: "rag-answers/",
    name: "RAG answers",
    title: "Does removing boilerplate improve RAG answers? A test",
    description:
      "On 500 CRAG questions, cleaner extraction shrank the index but did not measurably change answer scores. Method, intervals and limits.",
    load: () => import("@/pages/RagAnswers"),
    module: "src/pages/RagAnswers.tsx",
  },
  {
    path: "noisy-index/",
    name: "Noisy index",
    title: "Cookie banners and footers in your RAG chunks: fixes",
    description:
      "Find repeated menu, footer and consent text in a vector index with a short script, remove it before chunking, and check that no content was lost.",
    load: () => import("@/pages/NoisyIndex"),
    module: "src/pages/NoisyIndex.tsx",
  },
  {
    path: "baseline/",
    name: "Use as a baseline",
    title: "Use ChromeRAG as a baseline in extraction benchmarks",
    description:
      "One command writes predictions for WCXB, the ScrapingHub article benchmark or any folder of HTML. Expected scores, settings and BibTeX.",
    load: () => import("@/pages/Baseline"),
    module: "src/pages/Baseline.tsx",
  },
  {
    path: "paper/",
    name: "Paper and citation",
    title: "ChromeRAG paper (SoftwareX 2027): results and citation",
    description:
      "A learned boilerplate filter for web RAG ingestion: abstract, DOI, BibTeX, RIS and plain-text citation, and which record to cite when.",
    load: () => import("@/pages/Paper"),
    module: "src/pages/Paper.tsx",
    jsonLd: [article],
    meta: [
      ["citation_title", PAPER_TITLE],
      ["citation_author", "Peddapudi, Bhargava Chary"],
      ["citation_author_orcid", ORCID],
      ["citation_publication_date", "2027"],
      ["citation_online_date", "2026/12/19"],
      ["citation_journal_title", "SoftwareX"],
      ["citation_volume", "37"],
      ["citation_firstpage", "103360"],
      ["citation_doi", PAPER_DOI],
      ["citation_language", "en"],
    ],
  },
]
