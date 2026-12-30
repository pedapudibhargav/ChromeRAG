import { CiteTabs } from "@/components/Cite"
import { Code } from "@/components/Code"
import { PageHead, Section } from "@/components/Layout"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { groups } from "@/data/results.json"
import { TYPE_NAMES, f3 } from "@/lib/format"
import { EVAL, SOFTWARE, WCXB, at, source } from "@/lib/site"

const all = groups.find((g) => g.type === "all")!

export default function Baseline() {
  return (
    <>
      <PageHead title="Use ChromeRAG as a baseline in your benchmark">
        <p>
          One command reads a benchmark folder and writes predictions in the format that the benchmark's own scorer expects. It
          runs on a CPU, needs no key and gives the same output on every run.
        </p>
        <p>
          On the test part of <a href={WCXB}>WCXB</a> you should get a word F1 of {f3(all.scores.chromerag.f1)}, the figure in
          the paper.
        </p>
      </PageHead>

      <Section title="Run it">
        <p className="prose-copy mt-5">
          <strong>The command is new in version 0.1.9.</strong> Earlier versions do not have it.
        </p>
        <Code
          className="mt-5"
          label="Terminal"
          text={`pip install "chromerag>=0.1.9"

# WCXB: html/*.html.gz and ground-truth/*.json (read for page addresses only)
chromerag baseline data/wcxb/test --format wcxb -o chromerag_wcxb_test.json --workers 8
python data/wcxb/evaluate.py --split test --results chromerag_wcxb_test.json

# ScrapingHub article-extraction-benchmark
chromerag baseline article-extraction-benchmark --format article-extraction-benchmark -o output/chromerag.json

# Any folder of HTML files: one text file per page
chromerag baseline pages/ --format files -o chromerag_out/ --plain`}
        />
        <p className="prose-copy mt-4">
          The command also writes a manifest with the version, the options, the number of pages and any errors. Publish it with
          your results.
        </p>
      </Section>

      <Section title="Settings that change the score">
        <dl className="mt-6 max-w-[56rem] divide-y border-y">
          {[
            {
              name: "Metadata block",
              text: "ChromeRAG normally starts its Markdown with a YAML block. Benchmarks that hold only body text count those words as errors. The command removes the block for WCXB and the ScrapingHub benchmark. With the block, F1 on WCXB is 0.853.",
            },
            {
              name: "Setting",
              text: "The default is balanced. Use --mode precision or --mode coverage for the other two. On WCXB they score 0.872 and 0.882.",
            },
            {
              name: "Plain text",
              text: "Use --plain when the reference is plain text. It drops heading marks, list marks, emphasis and table bars.",
            },
            {
              name: "Version",
              text: "The extracted Markdown is byte-identical from 0.1.5 to 0.1.10 on the 511 test pages. The paper reports 0.1.5.",
            },
          ].map((row) => (
            <div key={row.name} className="grid gap-x-8 gap-y-1 py-4 sm:grid-cols-[10rem_1fr]">
              <dt className="font-bold">{row.name}</dt>
              <dd>{row.text}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section title="What to disclose beside the number">
        <ul className="prose-copy mt-5 list-disc space-y-3 pl-5">
          <li>
            The model was trained on WCXB development pages. On WCXB it therefore has an advantage over tools that never saw
            that benchmark.
          </li>
          <li>
            We consulted the WCXB test pages while developing versions 0.1.3 and 0.1.4. They are not clean held-out pages for
            ChromeRAG.
          </li>
          <li>
            139 development pages also occur in the WCXB test part, and 96 more come from websites in the test part. We removed
            both groups before training. Other tools trained on WCXB may not have done so.
          </li>
          <li>Scores from different harnesses are not comparable. Run all tools on the same HTML with the same scorer.</li>
        </ul>
      </Section>

      <Section title="Expected scores by page type">
        <Table label="Expected scores by page type" containerClassName="mt-5 max-w-[34rem] rounded-md border">
            <TableHeader>
              <TableRow>
                <TableHead>WCXB test pages</TableHead>
                <TableHead className="text-right">Pages</TableHead>
                <TableHead className="text-right">Precision</TableHead>
                <TableHead className="text-right">Recall</TableHead>
                <TableHead className="text-right">Word F1</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {groups.map((g) => (
                <TableRow key={g.type}>
                  <TableCell>{TYPE_NAMES[g.type]}</TableCell>
                  <TableCell className="text-right font-mono">{g.pages}</TableCell>
                  <TableCell className="text-right font-mono">{f3(g.scores.chromerag.p)}</TableCell>
                  <TableCell className="text-right font-mono">{f3(g.scores.chromerag.r)}</TableCell>
                  <TableCell className="text-right font-mono">{f3(g.scores.chromerag.f1)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        <p className="prose-copy mt-4">
          For paired tests you can use the <a href={source("evaluations/2026-11-final/results/revision_rows/p03_extra_rows.json")}>saved per-page scores of all tools</a>{" "}
          without running them again. <a href={at("compare/pages/")}>Look at them in the browser</a>, or read the{" "}
          <a href={EVAL}>protocol and result files</a>.
        </p>
      </Section>

      <Section title="Cite it">
        <div className="mt-5 grid gap-x-14 gap-y-6 lg:grid-cols-[1fr_1.4fr]">
          <p>
            Please cite the article, and name the version you ran in the text. Exact code versions have their own DOIs in the{" "}
            <a className="link" href={SOFTWARE}>
              software archive
            </a>
            .
          </p>
          <CiteTabs />
        </div>
      </Section>
    </>
  )
}
