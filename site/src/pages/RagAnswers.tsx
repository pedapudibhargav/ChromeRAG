import { IntervalPlot } from "@/components/IntervalPlot"
import { PageHead, Section } from "@/components/Layout"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { answers } from "@/data/results.json"
import { int, withInterval } from "@/lib/format"
import { source } from "@/lib/site"

const { tools, diffs } = answers
const ROWS = [
  { key: "chromerag_precision", name: "ChromeRAG, precision" },
  { key: "chromerag_balanced", name: "ChromeRAG, balanced (default)" },
  { key: "trafilatura", name: "Trafilatura" },
  { key: "chromerag_coverage", name: "ChromeRAG, coverage" },
  { key: "markitdown", name: "MarkItDown (whole page)" },
] as const
const main = diffs["chromerag_balanced - trafilatura"]

export default function RagAnswers() {
  return (
    <>
      <PageHead title="Does removing boilerplate improve RAG answers?">
        <p>
          In our test, not measurably. On {answers.questions} questions from the CRAG benchmark, the answer score with ChromeRAG
          was {withInterval(main)} relative to Trafilatura. The interval includes zero.
        </p>
        <p>
          What did change is the size of the index. ChromeRAG left {int(tools.chromerag_balanced.tokensPerPage)} tokens per page
          to index, Trafilatura {int(tools.trafilatura.tokensPerPage)} and MarkItDown, which keeps the whole page,{" "}
          {int(tools.markitdown.tokensPerPage)}.
        </p>
      </PageHead>

      <Section title="The answers, tool by tool">
        <div className="mt-6 rounded-md border" tabIndex={0} role="region" aria-label="Answer scores by tool">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Text from</TableHead>
                <TableHead className="text-right">Right</TableHead>
                <TableHead className="text-right">No answer</TableHead>
                <TableHead className="text-right">Wrong</TableHead>
                <TableHead className="text-right">Score</TableHead>
                <TableHead className="text-right">Indexed tokens per page</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {ROWS.map(({ key, name }) => {
                const t = tools[key]
                return (
                  <TableRow key={key}>
                    <TableCell className="font-semibold">{name}</TableCell>
                    <TableCell className="text-right font-mono">{(t.accurate * 100).toFixed(1)}%</TableCell>
                    <TableCell className="text-right font-mono">{(t.missing * 100).toFixed(1)}%</TableCell>
                    <TableCell className="text-right font-mono">{(t.incorrect * 100).toFixed(1)}%</TableCell>
                    <TableCell className="text-right font-mono">{t.score.toFixed(3)}</TableCell>
                    <TableCell className="text-right font-mono">{int(t.tokensPerPage)}</TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </div>
        <p className="mt-3 text-sm text-muted-foreground">
          Score: share of right answers minus share of wrong answers. Tokens here are the lower-case words and numbers that the
          BM25 index counts.
        </p>
        <div className="mt-10">
          <h3 className="mb-3 text-lg">Answer score minus the score with Trafilatura</h3>
          <IntervalPlot
            better="Higher than Trafilatura"
            worse="Lower"
            rows={ROWS.filter((r) => r.key !== "trafilatura").map((r) => ({
              key: r.key,
              name: r.name.replace(" (default)", "").replace(" (whole page)", ""),
              diff: diffs[`${r.key} - trafilatura` as keyof typeof diffs],
            }))}
          />
          <p className="mt-3 text-sm text-muted-foreground">
            Every line crosses zero, the one for the uncleaned page included. This test found no measurable difference between any of
            these tools and Trafilatura.
          </p>
        </div>
      </Section>

      <Section title="How the test worked">
        <ol className="mt-6 max-w-[46rem] list-decimal space-y-3 pl-6">
          <li>
            We left out questions about knowledge graphs, questions with a false premise and questions whose answers change
            quickly, then drew {answers.questions} of the rest at random.
          </li>
          <li>CRAG supplies up to five web pages with each question. Every tool extracted the same pages.</li>
          <li>The text was cut into pieces of at most 200 tokens. A BM25 search picked the best five for each question.</li>
          <li>One language model, gpt-5.6-luna, answered from those five pieces only.</li>
          <li>The same model graded each answer against the reference answer as right, wrong or missing.</li>
        </ol>
        <p className="prose-copy mt-5">
          We fixed this procedure before the run and ran it once on these questions. A practice run on other CRAG questions,
          which we used during development, had shown a gain for ChromeRAG. The gain did not repeat here.
        </p>
      </Section>

      <Section title="What this test cannot tell you">
        <div className="mt-6 grid gap-x-14 gap-y-8 md:grid-cols-2">
          <div>
            <h3 className="text-lg">One shared index</h3>
            <p className="mt-2">
              Each question had its own small index of at most five pages. In a real system thousands of pages from one site
              share an index, and the same footer can fill the results. That case is the reason to clean pages, and we have not
              tested it.
            </p>
          </div>
          <div>
            <h3 className="text-lg">Embeddings and ChromeRAG's own chunks</h3>
            <p className="mt-2">
              The search compared words, not embeddings. The text was cut by a neutral splitter, not by ChromeRAG's chunk
              function. Both remain untested.
            </p>
          </div>
          <div>
            <h3 className="text-lg">Small effects</h3>
            <p className="mt-2">
              The interval runs from 4 points worse to 5 points better. A real effect of one or two points would not show in a
              test of this size.
            </p>
          </div>
          <div>
            <h3 className="text-lg">A second look at the answers</h3>
            <p className="mt-2">
              The saved answers and their single grades were lost with a deleted folder. The totals are public, but nobody can
              grade the same answers again.
            </p>
          </div>
        </div>
        <p className="prose-copy mt-8">
          For {tools.chromerag_balanced.emptyPages} of the supplied pages ChromeRAG returned no text. The other tools had almost the same number (
          {tools.markitdown.emptyPages} to {tools.trafilatura.emptyPages}).
        </p>
      </Section>

      <Section title="Related work and files">
        <ul className="mt-5 max-w-[46rem] list-disc space-y-3 pl-5">
          <li>
            <a className="link" href="https://doi.org/10.1145/3696410.3714546">
              HtmlRAG
            </a>{" "}
            keeps the HTML structure for the model instead of converting it to plain text.
          </li>
          <li>
            <a className="link" href="https://arxiv.org/abs/2605.30790">
              On the impact of retrieved content representations in RAG pipelines
            </a>{" "}
            studies how the form of the retrieved text affects answers.
          </li>
          <li>
            <a className="link" href={source("evaluations/2026-11-final/results/answer_test_locked_planned/crag_split1.json")}>
              Result file of this test
            </a>
            , and Table S7 of the{" "}
            <a className="link" href={source("evaluations/2026-11-final/SUPPLEMENT.md")}>
              supplement
            </a>{" "}
            with the practice run and a stricter regrade.
          </li>
        </ul>
      </Section>
    </>
  )
}
