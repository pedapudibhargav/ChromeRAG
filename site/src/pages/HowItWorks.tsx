import { ChunkViewer } from "@/components/ChunkViewer"
import { PageHead, Section } from "@/components/Layout"
import { ScoreStrip, scored } from "@/components/ScoreStrip"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion"
import { thread } from "@/data/examples.json"
import { chunkSizes, groups, speed, trainingCounts } from "@/data/results.json"
import { f2, int, pct } from "@/lib/format"
import { PAPER, WCXB, at, source } from "@/lib/site"
import { isPost } from "@/lib/thread"

const all = groups.find((g) => g.type === "all")!
const ruled = thread.parts.length - scored.length
const lowest = Math.min(...scored.filter((p) => isPost(p) && p.tag !== "h1").map((p) => p.score))
const title = scored.find((p) => p.tag === "h1")!
const signatures = scored.filter((p) => p.kind === "Signature").map((p) => p.score)
/** Hours for a million pages, from the average time per page. */
const hours = (tool: "chromerag_balanced" | "trafilatura") => Math.round((speed[tool].mean * 1_000_000) / 3_600_000)

// Order and content of the steps: src/chromerag/extractor.py and the paper, Section 2.
const STEPS = [
  {
    name: "Check the input",
    text: "Very short pages and empty JavaScript shells are detected before anything is removed. You get a warning, or exit code 3 with --fail-on-thin.",
  },
  {
    name: "Read the page's own metadata",
    text: "Title, type, description, author, date and breadcrumb are taken from JSON-LD and Microdata when the page has them. They become the YAML block at the top of the Markdown.",
  },
  {
    name: "Remove the plain cases with rules",
    text: "Thirteen written rules and a set of detectors take out consent dialogs, share bars, newsletter boxes, calls to action, in-page tables of contents and comment sections below articles. Each one can be switched off.",
  },
  {
    name: "Cut whole regions",
    text: "Menus, footers, sidebars and similar regions go, unless they hold the main element or most of the running text of the page.",
  },
  {
    name: "Score the blocks that are left",
    text: "Paragraphs, headings, list items, tables and code blocks each get a score from 0 to 1 from the learned model. A block stays at 0.50 or more by default. Then a few rules correct the result: the page title, headings above kept text and the lead paragraph stay, and a data table under a kept heading is brought back.",
  },
  {
    name: "Write Markdown and chunks",
    text: "Headings, lists, code and tables keep their structure. Link targets are left out unless you ask for them with --links.",
  },
]

// Table S12 of evaluations/2026-11-final/SUPPLEMENT.md: 12 tag, 75 numeric and 448 hashed features.
const FEATURES = [
  { n: 12, name: "The tag", text: "paragraph, heading level, list item, table, code and so on" },
  {
    n: 75,
    name: "Shape, place and surroundings",
    text: "length, share of link text, punctuation, position on the page, enclosing tags, the blocks before and after, repeated structure, words shared with the title",
  },
  { n: 192, name: "Class and id names", text: "words from the block and up to eight elements around it" },
  { n: 192, name: "The heading above", text: "words of the nearest heading and of the nearest main heading" },
  { n: 64, name: "The first two words", text: "for example a line that opens with \"by\" or \"share\"" },
]

export default function HowItWorks() {
  return (
    <>
      <PageHead title="How ChromeRAG decides what to keep">
        <p>
          A page goes through six steps in a fixed order. Rules handle the plain cases, a small learned model handles the
          rest, and every step runs on your own computer. The same input always gives the same output.
        </p>
        <p>
          Below: <a href="#example">the scores of one real run</a>, <a href="#limits">where it goes wrong</a> and{" "}
          <a href="#chunks">what the chunks look like</a>.
        </p>
      </PageHead>

      <Section title="Six steps, in this order">
        <ol className="mt-8 max-w-[52rem]">
          {STEPS.map((step, i) => (
            <li key={step.name} className="grid grid-cols-[2.5rem_1fr] gap-x-4 border-l-0 pb-8">
              <span className="font-mono text-2xl leading-8 text-ours" aria-hidden>
                {i + 1}
              </span>
              <div>
                <h3 className="text-xl">{step.name}</h3>
                <p className="mt-1">{step.text}</p>
              </div>
            </li>
          ))}
        </ol>
        <p className="prose-copy">
          If almost nothing is left at the end, the page is processed once more with the settings that keep more, and the
          longer result is used only when it is clearly longer.
        </p>
      </Section>

      <Section id="example" title="One thread, block by block">
        <div className="mt-5 grid gap-x-14 gap-y-4 lg:grid-cols-2">
          <p>
            This is the <a className="link" href={at("#thread")}>dishwasher thread from the home page</a>. First, rules removed{" "}
            {ruled} of its {thread.parts.length} parts, such as the cookie notice, the menu and the footer. The model then
            scored each remaining block. Blocks that reach the threshold stay.
          </p>
          <p>
            Every paragraph and step of the discussion scores {f2(lowest)} or more. It also makes mistakes. The two signatures
            score {signatures.map(f2).join(" and ")}, because they read like short replies. The title scores only{" "}
            {f2(title.score)} and stays anyway, because one rule always keeps the page title.
          </p>
        </div>
        <ScoreStrip />
      </Section>

      <Section title="What the model looks at">
        <div className="mt-5 grid gap-x-14 gap-y-8 lg:grid-cols-2">
          <div className="space-y-4">
            <p>
              The model is 300 small decision trees, stored in a 152 KB file inside the package. It sees 535 numbers for each
              block. It has no language model behind it and does not know what the text means.
            </p>
            <p>
              That explains both its speed and its typical mistakes. A forum signature is short, sits next to a post and
              reads like a sentence, so it gets a high score.
            </p>
            <p>
              Learned filters of this kind are not new. The <a className="link" href={PAPER}>paper</a> names the earlier work
              it follows, and some rules are adapted from Trafilatura.
            </p>
          </div>
          <dl className="divide-y border-y">
            {FEATURES.map((f) => (
              <div key={f.name} className="grid grid-cols-[3.5rem_1fr] gap-x-4 py-3">
                <dt className="contents">
                  <span className="text-right font-mono text-lg">{f.n}</span>
                  <span className="font-bold">{f.name}</span>
                </dt>
                <dd className="col-start-2 text-[0.95rem] text-muted-foreground">{f.text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </Section>

      <Section title="What it was trained on">
        <div className="prose-copy mt-5">
          <p>
            The training pages come from the development part of <a href={WCXB}>WCXB</a>, a public benchmark in mostly
            English. We started from {int(trainingCounts.dev_eligible_start)} pages. {trainingCounts.removed_leaked_ids} of
            them also appear in the test part, and {trainingCounts.removed_test_domain} come from websites that appear in the
            test part. We removed both groups and trained on the remaining{" "}
            {int(trainingCounts.after_test_domain_exclusion)}.
          </p>
          <p>
            The split keeps websites apart, not website software. Many forums run the same software, so a test forum can look
            familiar to the model even when its address is new. <a href={at("forums/")}>The forum results separate the two.</a>
          </p>
        </div>
      </Section>

      <Section id="limits" title="Where it goes wrong">
        <Accordion type="multiple" defaultValue={["script"]} className="mt-6 max-w-[52rem] border-y">
          <AccordionItem value="script">
            <AccordionTrigger className="text-lg">Languages other than English are not measured</AccordionTrigger>
            <AccordionContent className="space-y-4 text-base">
              <p>
                The training pages are mostly English, several rules look for English words, and we have no labeled test pages in
                any other language. Compare the output with the page before you use ChromeRAG on such text.
              </p>
              <p>
                <strong>New in 0.1.9:</strong> text in non-Latin scripts is kept on small pages that we constructed. Before, one cleaning pass counted only ASCII letters. It deleted most paragraphs in Chinese,
                Japanese, Korean, Russian, Hindi, Arabic and Thai. Now it counts letters of every script. On four constructed
                pages per language, 0.1.8 kept 0 to 13% of the characters and 0.1.9 keeps 99 to
                100%. That shows only that the text is no longer deleted there.
              </p>
              <p>
                Two gaps remain. The check for empty pages still counts ASCII words, so such pages get a false warning.
                Chunks are measured in words between spaces, so Chinese, Japanese and Thai chunks can become long.
              </p>
              <p>
                <a className="link" href={source("evaluations/2026-12-release-0.1.9/README.md")}>
                  Result files of the language check
                </a>
              </p>
            </AccordionContent>
          </AccordionItem>
          <AccordionItem value="js">
            <AccordionTrigger className="text-lg">The page is empty until JavaScript runs</AccordionTrigger>
            <AccordionContent className="text-base">
              <p>
                ChromeRAG reads the HTML you give it and does not run scripts. If the text is loaded later, save the page from
                a real browser first, for example with Playwright. ChromeRAG warns when a page looks like an empty shell.
              </p>
            </AccordionContent>
          </AccordionItem>
          <AccordionItem value="leftovers">
            <AccordionTrigger className="text-lg">Some site text stays, some content goes</AccordionTrigger>
            <AccordionContent className="text-base">
              <p>
                On the benchmark pages {pct(all.scores.chromerag.without)} of the listed boilerplate stayed in the output, and{" "}
                {pct(1 - all.scores.chromerag.with)} of the passages marked as required were missing. If you miss text, use the coverage setting. If you see too much site text, use the
                precision setting. Always look at a few of your own pages before you process thousands.
              </p>
            </AccordionContent>
          </AccordionItem>
          <AccordionItem value="chunks">
            <AccordionTrigger className="text-lg">One chunk is far too long</AccordionTrigger>
            <AccordionContent className="text-base">
              <p>
                Tables, code blocks and paragraphs are never cut. On the benchmark pages{" "}
                {int(chunkSizes.chunks_over_180_words)} of {int(chunkSizes.chunks)} chunks were longer than 180 words, and the
                longest had {int(chunkSizes.max_words)}. If your embedding model has a strict limit, split those
                chunks again.
              </p>
            </AccordionContent>
          </AccordionItem>
          <AccordionItem value="speed">
            <AccordionTrigger className="text-lg">It is slower than Trafilatura</AccordionTrigger>
            <AccordionContent className="text-base">
              <p>
                The median was {speed.chromerag_balanced.median} milliseconds per page against {speed.trafilatura.median} for
                Trafilatura on the same laptop. Slow pages raise the averages to {speed.chromerag_balanced.mean} and{" "}
                {speed.trafilatura.mean}, so a million pages take about {hours("chromerag_balanced")} hours on one core with
                ChromeRAG and about {hours("trafilatura")} with Trafilatura.
              </p>
            </AccordionContent>
          </AccordionItem>
        </Accordion>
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
    </>
  )
}
