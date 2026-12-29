import { ChunkViewer } from "@/components/ChunkViewer"
import { CiteTabs } from "@/components/Cite"
import { Code } from "@/components/Code"
import { CopyButton } from "@/components/CopyButton"
import { Section } from "@/components/Layout"
import { ResultsByType } from "@/components/ResultsByType"
import { ScoreStrip, scored } from "@/components/ScoreStrip"
import { ThreadLens } from "@/components/ThreadLens"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { thread } from "@/data/examples.json"
import { answers, asPrinted, chunkSizes, forumPlatforms, groups, speed, tokensChange, tokensPerPage } from "@/data/results.json"
import { f2, f3, int, interval, pct, withInterval } from "@/lib/format"
import { ORIGIN, PAPER, REPO, SOFTWARE, WCXB, at } from "@/lib/site"
import { isPost } from "@/lib/thread"

const EXAMPLE = `${ORIGIN}${at("examples/forum-thread.html.txt")}`
const forum = groups.find((g) => g.type === "forum")!
const article = groups.find((g) => g.type === "article")!
const all = groups.find((g) => g.type === "all")!
const comments = forum.f1Diff.trafilatura_comments
const news = article.f1Diff.trafilatura
const ruled = thread.parts.length - scored.length
const paragraphs = scored.filter((p) => isPost(p) && p.tag !== "h1")
const lowest = Math.min(...paragraphs.map((p) => p.score))
const title = scored.find((p) => p.tag === "h1")!
const signatures = scored.filter((p) => p.kind === "Signature").map((p) => p.score)

const SNIPPETS = [
  {
    id: "cli",
    name: "Command line",
    text: `# Markdown to a file
chromerag extract page.html -o page.md --url https://example.com/page

# one JSON object per chunk
chromerag extract page.html --chunks > chunks.jsonl

# a folder of saved pages
chromerag batch pages/ -o out/

# stop with exit code 3 when the page is an empty JavaScript shell
chromerag extract page.html -o page.md --fail-on-thin`,
  },
  {
    id: "python",
    name: "Python",
    text: `from chromerag import ChromeRAG

html = open("page.html", encoding="utf-8").read()
result = ChromeRAG().extract(html, url="https://example.com/page")

print(result.markdown)       # Markdown, with title and type at the top
print(result.warnings)       # for example: this page looks like a JavaScript shell

for chunk in result.chunks():
    print(chunk.heading_path, chunk.embed_text)`,
  },
  {
    id: "langchain",
    name: "LangChain",
    text: `# pip install "chromerag[langchain]"
from chromerag.integrations.langchain import ChromeRAGLoader

docs = ChromeRAGLoader(
    ["pages/pricing.html"],
    urls={"pages/pricing.html": "https://example.com/pricing"},
).load()`,
  },
  {
    id: "llamaindex",
    name: "LlamaIndex",
    text: `# pip install "chromerag[llamaindex]"
from chromerag.integrations.llamaindex import ChromeRAGReader

docs = ChromeRAGReader().load_data(["pages/pricing.html"])`,
  },
  {
    id: "haystack",
    name: "Haystack",
    text: `# pip install "chromerag[haystack]"
from haystack import Pipeline
from haystack.components.writers import DocumentWriter
from haystack.document_stores.in_memory import InMemoryDocumentStore
from chromerag.integrations.haystack import ChromeRAGToDocument

pipeline = Pipeline()
pipeline.add_component("converter", ChromeRAGToDocument())  # one Document per chunk
pipeline.add_component("writer", DocumentWriter(document_store=InMemoryDocumentStore()))
pipeline.connect("converter.documents", "writer.documents")
pipeline.run({"converter": {"sources": ["pages/pricing.html"]}})`,
  },
  {
    id: "openwebui",
    name: "Open WebUI",
    text: `# This server fetches the pages itself. Open WebUI sends it the addresses.
pip install "chromerag[ui,fetch]"
CHROMERAG_API_KEY=change-me chromerag serve --openwebui --host 0.0.0.0 --port 8080

# In Open WebUI: Admin Panel, Settings, Web Search
#   Web Loader Engine            external
#   External Web Loader URL      http://localhost:8080/
#   External Web Loader API Key  the value of CHROMERAG_API_KEY`,
  },
  {
    id: "mcp",
    name: "MCP",
    text: `{
  "mcpServers": {
    "chromerag": { "command": "uvx", "args": ["chromerag", "mcp"] }
  }
}`,
  },
]

function Bars({ rows, unit }: { rows: { name: string; value: number; ours?: boolean }[]; unit: string }) {
  const max = Math.max(...rows.map((r) => r.value))
  return (
    <ul className="mt-4 space-y-3">
      {rows.map((r) => (
        <li key={r.name}>
          <span className="flex items-baseline justify-between gap-4 text-[0.95rem]">
            <span className={r.ours ? "font-bold" : undefined}>{r.name}</span>
            <span className="font-mono text-sm">
              {int(r.value)} {unit}
            </span>
          </span>
          <span className="mt-1 block h-2 rounded-r-xs bg-ours data-[other=true]:bg-gone" data-other={!r.ours} style={{ width: `${(r.value / max) * 100}%` }} aria-hidden />
        </li>
      ))}
    </ul>
  )
}

export default function Home() {
  return (
    <>
      <div className="wrap grid items-end gap-x-14 gap-y-7 pt-12 pb-2 sm:pt-20 lg:grid-cols-[1.45fr_1fr]">
        <h1 className="text-[2.3rem] sm:text-[3.4rem]">Boilerplate removal for web pages you feed to a language model</h1>
        <p className="text-lg lg:pb-2">
          ChromeRAG is a Python library, not a browser extension. Give it the HTML of a page and it returns the main text as
          Markdown, plus chunks that carry their headings. Most menus, cookie notices and footers are gone.
        </p>
        <div className="self-start lg:max-w-[36rem]">
          <div className="flex items-center justify-between gap-3 rounded-md border bg-muted py-1.5 pr-1.5 pl-4">
            <code className="bg-transparent! p-0! text-[0.95rem]!">pip install chromerag</code>
            <CopyButton text="pip install chromerag" label="install command" />
          </div>
          <p className="mt-3 text-[0.95rem] text-muted-foreground">
            Runs on a CPU. No API key and no model download. MIT license, Python 3.11 or newer.
          </p>
        </div>
        <p className="flex flex-wrap gap-x-6 gap-y-2 self-start lg:pt-2.5">
          <a className="link" href={at("paper/")}>
            Read the paper
          </a>
          <a className="link" href="#results">
            See the results
          </a>
          <a className="link" href={REPO}>
            Source on GitHub
          </a>
        </p>
      </div>

      <Section id="thread" title="What a model reads when it fetches a forum thread">
        <div className="prose-copy mt-5">
          <p>
            This thread about a broken dishwasher has {thread.words} words on the page. People wrote {thread.postWords} of
            them. The rest is menus, buttons, member details and an advertisement. Programmers call these parts of a page
            its "chrome", and that is where the name comes from. Pick a tool to see which parts reach the model.
          </p>
        </div>
        <ThreadLens />
        <p className="prose-copy mt-5 text-[0.95rem] text-muted-foreground">
          We wrote this thread for the site. The forum and the people are invented, and we did not change the text after
          seeing the outputs, which are saved results. One page shows how the tools behave. It does not show which tool is
          better; the <a href="#results">measured results</a> are below.
        </p>
      </Section>

      <Section id="how" title="How it decides, block by block">
        <div className="mt-5 grid gap-x-14 gap-y-4 lg:grid-cols-2">
          <p>
            First, rules remove what is plainly not content: {ruled} of the {thread.parts.length} parts of the page above,
            such as the cookie notice, the menu and the footer. A small model then scores each remaining block from 0 to 1.
            It uses the text, its position, the tags and class names around it and the heading above it. Blocks that reach
            the threshold stay.
          </p>
          <p>
            Every paragraph and step of the discussion scores {f2(lowest)} or more. The mistakes sit close by: the two
            signatures score {signatures.map(f2).join(" and ")}, because a signature looks much like a short reply. The
            title scores only {f2(title.score)} and stays anyway, because one rule always keeps the page title.
          </p>
        </div>
        <ScoreStrip />
        <p className="mt-6">
          <a className="link" href={at("how-it-works/")}>
            All six steps, the training data and the known failures
          </a>
        </p>
      </Section>

      <Section id="results" title="Where it helps, and where it does not">
        <div className="prose-copy mt-5">
          <p>
            <a href={WCXB}>WCXB</a> is a public benchmark in which people reviewed the main content of each page. We scored
            every tool on the same {all.pages} stored pages, ChromeRAG in version 0.1.5. Word F1 is 1 when a tool keeps
            exactly the reference words and nothing else. The metadata block that ChromeRAG prints above the text is left
            out. With it, the default output scores {f3(asPrinted.all.f1)}, level with Trafilatura 2.2.0.
          </p>
          <p className="border-l-4 border-leak-line pl-4">
            Read these scores as optimistic. We consulted this test split while developing versions 0.1.3 and 0.1.4. Most of
            the forum pages also run forum software that the model saw in training. On {forumPlatforms.unseen.pages} pages
            with other forum software the difference to Trafilatura with comments on was {withInterval(forumPlatforms.unseen.diff)}, which is
            not conclusive.
          </p>
        </div>
        <ResultsByType />

        <h3 className="mt-14 text-2xl">Which tool for your pages?</h3>
        <dl className="mt-5 divide-y border-y">
          {[
            {
              q: "Forum threads in English",
              a: "Try ChromeRAG",
              why: (
                <>
                  It keeps {pct(forum.scores.chromerag.r)} of the reference words. Trafilatura 2.2.0 with comments on keeps{" "}
                  {pct(forum.scores.trafilatura_comments.r)}. F1 is higher by {f3(comments.mean)} {interval(comments)}, shown
                  mainly on forum software seen in training. <a className="link" href={at("forums/")}>Results by forum software</a>
                </>
              ),
            },
            {
              q: "News and articles",
              a: "Use Trafilatura",
              why: (
                <>
                  With comments off, the F1 of version 2.2.0 is {f3(-news.mean)} [{f3(-news.high)}, {f3(-news.low)}] higher, and it is{" "}
                  {(speed.chromerag_balanced.median / speed.trafilatura.median).toFixed(1)} times faster.
                </>
              ),
            },
            {
              q: "Mixed pages, and you can install a Rust extension",
              a: "Also test rs-trafilatura",
              why: (
                <>
                  Its F1 is level with ChromeRAG's ({f3(all.scores.rs_trafilatura.f1)} against {f3(all.scores.chromerag.f1)}).
                  It keeps more of the passages the benchmark requires ({pct(all.scores.rs_trafilatura.with)} against{" "}
                  {pct(all.scores.chromerag.with)}) and leaves in more of the listed boilerplate (
                  {pct(all.scores.rs_trafilatura.without)} against {pct(all.scores.chromerag.without)}).
                </>
              ),
            },
            {
              q: "Pages in other languages than English",
              a: "Test before you rely on it",
              why: (
                <>
                  The model learned mostly from English pages, and we have no labeled test in any other language. New in
                  0.1.9: text in non-Latin scripts is kept on small pages that we constructed. Earlier versions deleted most of it.{" "}
                  <a className="link" href={at("how-it-works/#limits")}>What changed in 0.1.9</a>
                </>
              ),
            },
          ].map((row) => (
            <div key={row.q} className="grid gap-x-8 gap-y-1 py-4 md:grid-cols-[15rem_13rem_1fr]">
              <dt className="text-muted-foreground">{row.q}</dt>
              <dd className="font-bold">{row.a}</dd>
              <dd>{row.why}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-5">
          <a className="link" href={at("compare/")}>
            Eight tools compared, with human ratings
          </a>
        </p>
      </Section>

      <Section id="cost" title="Tokens and time per page">
        <div className="mt-6 grid gap-x-16 gap-y-10 md:grid-cols-2">
          <div>
            <h3 className="text-lg">Average output size</h3>
            <p className="mt-2">
              ChromeRAG's Markdown is about {pct(-tokensChange.vsMarkitdown)} smaller than MarkItDown's and about{" "}
              {pct(tokensChange.vsTrafilatura)} larger than Trafilatura's.
            </p>
            <Bars
              unit="tokens"
              rows={[
                { name: "MarkItDown", value: tokensPerPage.markitdown },
                { name: "ChromeRAG", value: tokensPerPage.chromerag, ours: true },
                { name: "Trafilatura", value: tokensPerPage.trafilatura },
              ]}
            />
            <p className="mt-3 text-sm text-muted-foreground">
              {all.pages} pages, ChromeRAG 0.1.8 with its metadata block, Trafilatura with comments on. Tokens are estimated as characters divided by four. The stored HTML itself averages{" "}
              {int(tokensPerPage.raw_html)}.
            </p>
          </div>
          <div>
            <h3 className="text-lg">Median time</h3>
            <p className="mt-2">
              ChromeRAG takes about {Math.round(speed.chromerag_balanced.median)} milliseconds per page on a laptop CPU.
              Trafilatura takes {Math.round(speed.trafilatura.median)}.
            </p>
            <Bars
              unit="ms"
              rows={[
                { name: "ChromeRAG", value: Math.round(speed.chromerag_balanced.median), ours: true },
                { name: "Readability", value: Math.round(speed.readability.median) },
                { name: "Trafilatura", value: Math.round(speed.trafilatura.median) },
              ]}
            />
            <p className="mt-3 text-sm text-muted-foreground">
              Same pages, one process, Apple M4 Pro. The slowest tenth of pages took ChromeRAG{" "}
              {Math.round(speed.chromerag_balanced.p90)} ms or more.
            </p>
          </div>
        </div>
        <p className="prose-copy mt-8">
          Fewer tokens did not mean better answers. On {answers.questions} questions of the CRAG benchmark, answer scores with
          ChromeRAG and with Trafilatura did not measurably differ. <a href={at("rag-answers/")}>How we tested that</a>
        </p>
      </Section>

      <Section id="start" title="Try it on the same thread">
        <div className="mt-5 grid items-start gap-x-14 gap-y-6 lg:grid-cols-[1fr_1.3fr]">
          <div className="space-y-4">
            <p>
              The example page is a plain file you can download. The Markdown you get should match the ChromeRAG output shown
              above, apart from the page address.
            </p>
            <p>
              Two things to know first. ChromeRAG does not run JavaScript, so save the page after your browser or crawler has
              rendered it. And its quality has been measured almost only on English pages.
            </p>
          </div>
          <Code
            label="Terminal"
            wrap
            text={`pip install chromerag
curl -o thread.html ${EXAMPLE}
chromerag extract thread.html`}
          />
        </div>
        <h3 className="mt-12 text-xl">Then use it where your pages are</h3>
        <Tabs defaultValue="cli" className="mt-4">
          <TabsList aria-label="Way of using ChromeRAG" className="h-auto! flex-wrap justify-start">
            {SNIPPETS.map((s) => (
              <TabsTrigger key={s.id} value={s.id} className="h-8 flex-none px-3">
                {s.name}
              </TabsTrigger>
            ))}
          </TabsList>
          {SNIPPETS.map((s) => (
            <TabsContent key={s.id} value={s.id}>
              <Code text={s.text} label={s.name} />
            </TabsContent>
          ))}
        </Tabs>
        <p className="mt-4">
          <a className="link" href={`${REPO}#readme`}>
            All options are in the README
          </a>
        </p>
      </Section>

      <Section id="chunks" title="Chunks that say where they came from">
        <div className="prose-copy mt-5">
          <p>
            A chunk to embed starts with the path of headings above it, so "It should move in short, stiff steps" still
            belongs to a dishwasher. Chunks aim for at most 180 words. A paragraph, code block or table is never cut, so some
            are longer: {int(chunkSizes.chunks_over_180_words)} of {int(chunkSizes.chunks)} on the benchmark pages.
          </p>
          <p>We have not tested whether these chunks improve retrieval.</p>
        </div>
        <ChunkViewer />
      </Section>

      <Section id="cite" title="Cite the paper">
        <div className="mt-5 grid gap-x-14 gap-y-6 lg:grid-cols-[1fr_1.3fr]">
          <div className="space-y-4">
            <p>
              If ChromeRAG is part of your work, please cite the article in <a className="link" href={PAPER}>SoftwareX 37 (2027) 103360</a>.
            </p>
            <p>
              Exact code version: the{" "}
              <a className="link" href={SOFTWARE}>
                software archive
              </a>{" "}
              has a DOI for each release. Name it beside the article if readers need the same code.
            </p>
            <p>
              <a className="link" href={at("paper/")}>
                Abstract, and which record to cite when
              </a>
            </p>
          </div>
          <CiteTabs />
        </div>
      </Section>
    </>
  )
}
