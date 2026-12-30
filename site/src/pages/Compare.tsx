import { IntervalPlot } from "@/components/IntervalPlot"
import { PageHead, Section } from "@/components/Layout"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { asPrinted, groups, requiredTextDiff, speed, tokensChange, tokensPerPage } from "@/data/results.json"
import { TYPE_NAMES, f3, int, pct, signed } from "@/lib/format"
import { EVAL, WCXB, at, source } from "@/lib/site"
import { cn } from "@/lib/utils"

type Key = keyof (typeof groups)[number]["scores"]

// Methods and references as in the paper, Table 1 and reference list.
const TOOLS: { key: Key; name: string; version: string; method: string; output: string; ref: string }[] = [
  {
    key: "rs_trafilatura",
    name: "rs-trafilatura",
    version: "0.1.1",
    method: "Rules, chosen by a learned page type",
    output: "Markdown, metadata",
    ref: "https://github.com/Murrough-Foley/rs-trafilatura",
  },
  {
    key: "chromerag",
    name: "ChromeRAG",
    version: "0.1.5",
    method: "Learned block filter plus rules",
    output: "Markdown, metadata, chunks",
    ref: "https://doi.org/10.1016/j.softx.2026.103360",
  },
  {
    key: "trafilatura",
    name: "Trafilatura, comments off",
    version: "2.2.0",
    method: "Rules",
    output: "Text, Markdown, metadata",
    ref: "https://doi.org/10.18653/v1/2021.acl-demo.15",
  },
  {
    key: "trafilatura_comments",
    name: "Trafilatura, comments on",
    version: "2.2.0",
    method: "Rules",
    output: "Text, Markdown, metadata",
    ref: "https://doi.org/10.18653/v1/2021.acl-demo.15",
  },
  {
    key: "readability",
    name: "Readability",
    version: "0.9",
    method: "Rules",
    output: "HTML",
    ref: "https://github.com/buriy/python-readability",
  },
  {
    key: "boilerpy3",
    name: "BoilerPy3",
    version: "1.0.7",
    method: "Learned, text features (2010)",
    output: "Text",
    ref: "https://doi.org/10.1145/1718487.1718542",
  },
  {
    key: "justext",
    name: "jusText",
    version: "3.0.2",
    method: "Rules",
    output: "Text",
    ref: "https://github.com/miso-belica/jusText",
  },
  {
    key: "markitdown",
    name: "MarkItDown",
    version: "0.1.7",
    method: "Converts the whole page",
    output: "Markdown",
    ref: "https://github.com/microsoft/markitdown",
  },
]
const all = groups.find((g) => g.type === "all")!
const types = groups.filter((g) => g.type !== "all")

export default function Compare() {
  return (
    <>
      <PageHead title="Seven ways to get the text out of a web page">
        <p>
          No tool is best on every kind of page. On {all.pages} pages of the <a href={WCXB}>WCXB</a> benchmark,
          rs-trafilatura has the highest average F1, ChromeRAG is level with it, and Trafilatura follows. Trafilatura leads
          on articles; rs-trafilatura has a higher average there, but the interval includes zero. ChromeRAG's clearest gain is on
          forum threads. Most of those forum pages run forum software that the model saw in training;{" "}
          <a href={at("forums/")}>the forum page</a> separates the two.
        </p>
        <p>
          We wrote ChromeRAG, and we consulted these test pages while developing versions 0.1.3 and 0.1.4. Read its scores as
          optimistic.
        </p>
      </PageHead>

      <Section title="All pages together">
        <p className="mt-3 text-sm text-muted-foreground sm:hidden">Move the table sideways to see the method and output of each tool.</p>
        <Table label="Scores on all pages" containerClassName="mt-2 rounded-md border sm:mt-6">
            <TableHeader>
              <TableRow>
                <TableHead>Tool</TableHead>
                <TableHead className="text-right">Word F1</TableHead>
                <TableHead className="text-right">Required passages kept</TableHead>
                <TableHead className="text-right">Listed boilerplate left in</TableHead>
                <TableHead>Method</TableHead>
                <TableHead>Output</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {TOOLS.map((t) => (
                <TableRow key={t.key} className={cn(t.key === "chromerag" && "font-bold")}>
                  <TableCell>
                    <a href={t.ref}>{t.name}</a> <span className="font-normal text-muted-foreground">{t.version}</span>
                  </TableCell>
                  <TableCell className="text-right font-mono">{f3(all.scores[t.key].f1)}</TableCell>
                  <TableCell className="text-right font-mono">{pct(all.scores[t.key].with)}</TableCell>
                  <TableCell className="text-right font-mono">{pct(all.scores[t.key].without)}</TableCell>
                  <TableCell className="font-normal">{t.method}</TableCell>
                  <TableCell className="font-normal">{t.output}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        <div className="prose-copy mt-5">
          <p>
            Each tool's name links to its paper or its source. The ChromeRAG row leaves out the metadata block at the top of
            the Markdown. With that block, as the tool prints it, F1 is {f3(asPrinted.all.f1)}, level with Trafilatura.
          </p>
          <p>
            rs-trafilatura keeps more of the required passages than ChromeRAG: {signed(requiredTextDiff.mean)} [
            {signed(requiredTextDiff.low)}, {signed(requiredTextDiff.high)}]. If missing text costs you more than extra text,
            that matters more than the F1.
          </p>
          <p>
            MarkItDown is a converter. It does not try to find the main text, so a low F1 here is expected. It also reads PDF
            and Office files, which none of the others do.
          </p>
        </div>
      </Section>

      <Section title="The same tools, one kind of page at a time">
        <p className="prose-copy mt-5">
          Choose a page type to see how far ChromeRAG is ahead of or behind each tool. A line that crosses zero does not settle
          the question.
        </p>
        <Tabs defaultValue="forum" className="mt-6">
          <TabsList aria-label="Page type" className="h-auto! flex-wrap justify-start">
            {types.map((g) => (
              <TabsTrigger key={g.type} value={g.type} className="h-8 flex-none px-3">
                {TYPE_NAMES[g.type]}
              </TabsTrigger>
            ))}
          </TabsList>
          {types.map((g) => (
            <TabsContent key={g.type} value={g.type}>
              <h3 className="mt-3 mb-3 text-lg">
                {TYPE_NAMES[g.type]}: {g.pages} pages from {g.sites} sites, ChromeRAG F1 {f3(g.scores.chromerag.f1)}
              </h3>
              <IntervalPlot
                better="ChromeRAG higher"
                worse="Other tool higher"
                rows={TOOLS.filter((t) => t.key !== "chromerag").map((t) => ({
                  key: t.key,
                  name: t.name,
                  note: `F1 ${f3(g.scores[t.key].f1)}`,
                  diff: g.f1Diff[t.key as Exclude<Key, "chromerag">],
                }))}
              />
            </TabsContent>
          ))}
        </Tabs>
        <h3 className="mt-12 text-xl">Word F1 by page type</h3>
        <p className="mt-3 text-sm text-muted-foreground sm:hidden">Move the table sideways to see the other tools.</p>
        <Table label="Word F1 by page type" containerClassName="mt-3 rounded-md border">
            <TableHeader>
              <TableRow>
                <TableHead>Page type</TableHead>
                <TableHead className="text-right">Pages</TableHead>
                {TOOLS.map((t) => (
                  <TableHead key={t.key} className="text-right whitespace-normal">
                    {t.name}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {groups.map((g) => {
                const best = Math.max(...TOOLS.map((t) => g.scores[t.key].f1))
                return (
                  <TableRow key={g.type}>
                    <TableCell className="font-semibold">{TYPE_NAMES[g.type]}</TableCell>
                    <TableCell className="text-right font-mono">{g.pages}</TableCell>
                    {TOOLS.map((t) => (
                      <TableCell key={t.key} className={cn("text-right font-mono", g.scores[t.key].f1 === best && "font-bold underline underline-offset-4")}>
                        {f3(g.scores[t.key].f1)}
                      </TableCell>
                    ))}
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        <p className="mt-3 text-sm text-muted-foreground">
          The highest average in each row is underlined. A small lead can be chance; see the intervals above.
        </p>
        <p className="mt-4">
          <a className="link" href={at("compare/pages/")}>
            Search the scores of every single page
          </a>
        </p>
      </Section>

      <Section title="What people preferred">
        <div className="mt-5 grid gap-x-14 gap-y-6 lg:grid-cols-2">
          <div className="space-y-4">
            <p>
              Five volunteers compared outputs without knowing which tool made them, on 75 pages from 48 sites. The figure is
              the share of pages a tool won minus the share it lost.
            </p>
            <p>
              This is weak evidence against Trafilatura. The raters often disagreed (Krippendorff's alpha 0.42). The page set
              replaced a random draw that we had planned, and the replacement favored ChromeRAG. Without the ten forum pages
              the difference is not settled.
            </p>
            <p>
              Trafilatura 2.2.0 ran with comments off. Switching them on did not change its output on the saved copies of these
              pages. The original pages can no longer be checked (Table S10 of the{" "}
              <a className="link" href={source("evaluations/2026-11-final/SUPPLEMENT.md")}>supplement</a>).
            </p>
          </div>
          {/* Table S6 of evaluations/2026-11-final/SUPPLEMENT.md */}
          <Table label="Preferences of the raters">
            <TableHeader>
              <TableRow>
                <TableHead>ChromeRAG against</TableHead>
                <TableHead className="text-right">Net preference, 95% interval</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody className="[&_td:last-child]:text-right [&_td:last-child]:font-mono">
              <TableRow>
                <TableCell>Trafilatura, all 75 pages</TableCell>
                <TableCell>+0.23 [+0.01, +0.42]</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Trafilatura, 10 forum pages</TableCell>
                <TableCell>+0.80 [+0.60, +1.00]</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Trafilatura, 65 other pages</TableCell>
                <TableCell>+0.14 [−0.09, +0.35]</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Readability, all 75 pages</TableCell>
                <TableCell>+0.33 [+0.13, +0.52]</TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </div>
        <p className="prose-copy mt-6">
          On 296 further pages a language model did the judging. It slightly preferred MarkItDown to ChromeRAG (151 pages
          against 143, 2 ties) and preferred ChromeRAG to Trafilatura, comments off (158 against 114, 24 ties). It also tended to choose the
          longer text, so we do not build on this result.
        </p>
      </Section>

      <Section title="Speed and size">
        <Table label="Speed and output size" containerClassName="mt-5 rounded-md border">
            <TableHeader>
              <TableRow>
                <TableHead>Tool</TableHead>
                <TableHead className="text-right">Median ms per page</TableHead>
                <TableHead className="text-right">90th percentile</TableHead>
                <TableHead className="text-right">Tokens per page, estimated</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {[
                { name: "jusText", s: speed.justext, t: null },
                { name: "Trafilatura", s: speed.trafilatura, t: tokensPerPage.trafilatura },
                { name: "Readability", s: speed.readability, t: null },
                { name: "ChromeRAG", s: speed.chromerag_balanced, t: tokensPerPage.chromerag },
                { name: "MarkItDown", s: null, t: tokensPerPage.markitdown },
              ].map((r) => (
                <TableRow key={r.name}>
                  <TableCell>{r.name}</TableCell>
                  <TableCell className="text-right font-mono">{r.s ? r.s.median.toFixed(1) : "not measured"}</TableCell>
                  <TableCell className="text-right font-mono">{r.s ? r.s.p90.toFixed(1) : "not measured"}</TableCell>
                  <TableCell className="text-right font-mono">{r.t ? int(r.t) : "not measured"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        <p className="prose-copy mt-5">
          ChromeRAG's Markdown is about {pct(-tokensChange.vsMarkitdown)} smaller than MarkItDown's and about{" "}
          {pct(tokensChange.vsTrafilatura)} larger than Trafilatura's.
        </p>
        <p className="mt-3 text-sm text-muted-foreground">
          Speed: one process on an Apple M4 Pro laptop with other programs running, version 0.1.5. Size: version 0.1.8, tokens
          estimated as characters divided by four. The Trafilatura size is for its default settings, with comments on.
        </p>
      </Section>

      <Section title="What we did not run">
        <div className="prose-copy mt-5">
          <p>
            Resiliparse and MinerU-HTML belong in this comparison and are missing. We have not run them on these pages, so we
            give no numbers. MinerU-HTML and ReaderLM-v2, which we also did not run, are language models with 0.6 and 1.5
            billion parameters, so they need far more computation per page.
          </p>
          <p>
            We tested Trafilatura 2.2.0. Newer versions exist and may score differently. Do not mix these figures with the ones
            that WCXB publishes: they come from another version of Trafilatura and another run. Tool versions, protocol and result
            files are in the <a href={EVAL}>evaluation folder</a>, and the{" "}
            <a href={source("evaluations/2026-11-final/SUPPLEMENT.md")}>supplement</a> has the full tables.
          </p>
        </div>
      </Section>
    </>
  )
}
