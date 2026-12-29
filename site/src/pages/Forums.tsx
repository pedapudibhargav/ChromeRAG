import { Code } from "@/components/Code"
import { IntervalPlot } from "@/components/IntervalPlot"
import { PageHead, Section } from "@/components/Layout"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { asPrinted, forumByPlatform, forumPlatforms, forumPrecisionDiffRs, forumRecallDiff, groups } from "@/data/results.json"
import { f3, pct, signed, withInterval } from "@/lib/format"
import { at, source } from "@/lib/site"

const forum = groups.find((g) => g.type === "forum")!
const { scores, f1Diff } = forum
const news = groups.find((g) => g.type === "article")!.scores
const [low, high] = forumByPlatform[0].interval!
const xenforo = { mean: forumByPlatform[0].difference, low, high }
const worse = forumByPlatform.filter((p) => p.difference < 0)
const NAMES: Record<string, string> = {
  xenforo: "XenForo",
  stackexchange: "Stack Exchange",
  bbpress: "bbPress",
  not_identified: "Not identified",
  vbulletin: "vBulletin",
  phpbb: "phpBB",
  vanilla: "Vanilla",
  jforum: "JForum",
  wpforo: "wpForo",
  discourse: "Discourse",
  ubbthreads: "UBB.threads",
  gainsight_insided: "Gainsight (inSided)",
  invision: "Invision",
  khoros: "Khoros",
}

export default function Forums() {
  return (
    <>
      <PageHead title="Getting whole forum threads out of saved pages">
        <p>
          Replies go missing because many extractors are built for articles. They look for one long text and can take the
          answers below it for reader comments.
        </p>
        <p>
          Before you change tools, check one setting. In Trafilatura 2.2.0, extraction with comments switched on raised the average
          F1 on {forum.pages} forum pages from {f3(scores.trafilatura.f1)} to {f3(scores.trafilatura_comments.f1)}. If replies
          are still missing, ChromeRAG may help, depending on the forum software. On the same pages it reached{" "}
          {f3(scores.chromerag.f1)}.
        </p>
      </PageHead>

      <Section title="Check the setting first">
        <div className="mt-5 grid items-start gap-x-14 gap-y-6 lg:grid-cols-2">
          <p>
            Comments are on by default in Trafilatura's Python function, but many pipelines switch them off, and so did our own
            main comparison. Switch comments on for forum pages only. On news and articles the same setting lowered the average
            F1 from {f3(news.trafilatura.f1)} to {f3(news.trafilatura_comments.f1)}.
          </p>
          <Code
            label="Python, Trafilatura"
            text={`import trafilatura

text = trafilatura.extract(
    html, include_comments=True, output_format="markdown"
)`}
          />
        </div>
      </Section>

      <Section title="How much of each thread is kept">
        <div className="prose-copy mt-5">
          <p>
            People marked the main content of these pages, replies included. ChromeRAG kept {pct(scores.chromerag.r)} of the
            marked words and Trafilatura 2.2.0 with comments on kept {pct(scores.trafilatura_comments.r)}, a difference of{" "}
            {withInterval(forumRecallDiff)}. The share of output that belongs there was similar ({pct(scores.chromerag.p)} and{" "}
            {pct(scores.trafilatura_comments.p)}). So the gain is in replies kept, not in cleaner text.
          </p>
          <p>
            In F1 that is {withInterval(f1Diff.trafilatura_comments)}. These scores leave out the metadata block that ChromeRAG
            prints above the text. With it, F1 is {f3(asPrinted.forum.f1)} and the difference{" "}
            {withInterval(asPrinted.forum.diff)}.
          </p>
          <p>
            Two limits apply to all of this. Most of these pages run forum software that the model saw
            in training. And we consulted the test pages while developing earlier versions.
          </p>
        </div>
        <div className="mt-8">
          <h3 className="mb-3 text-lg">Word F1 on {forum.pages} forum pages, ChromeRAG minus the other tool</h3>
          <IntervalPlot
            better="ChromeRAG higher"
            worse="Other tool higher"
            rows={[
              { key: "rs_trafilatura", name: "rs-trafilatura" },
              { key: "trafilatura_comments", name: "Trafilatura, comments on" },
              { key: "justext", name: "jusText" },
              { key: "trafilatura", name: "Trafilatura, comments off" },
              { key: "readability", name: "Readability" },
            ].map((t) => ({
              ...t,
              note: `F1 ${f3(scores[t.key as keyof typeof scores].f1)}`,
              diff: f1Diff[t.key as keyof typeof f1Diff],
            }))}
          />
        </div>
      </Section>

      <Section title="It depends on the forum software">
        <div className="prose-copy mt-5">
          <p>
            Forums that run the same software share the same page structure. The model learned from 100 forum pages, so it knows
            some structures and not others. ChromeRAG scored lower than Trafilatura with comments on for{" "}
            {worse.map((p) => NAMES[p.platform]).join(", ").replace(/, ([^,]*)$/, " and $1")}.
          </p>
          <p>
            Most rows hold one to three pages. Read them as single examples, not as results about that software. Only XenForo has
            pages from enough sites for an interval: {withInterval(xenforo)}.
          </p>
        </div>
        <Table label="Word F1 by forum software" className="max-sm:text-[0.78rem] max-sm:[&_td]:px-1 max-sm:[&_th]:px-1" containerClassName="mt-6 rounded-md border">
            <TableHeader>
              <TableRow>
                <TableHead>Forum software</TableHead>
                <TableHead className="text-right">Pages</TableHead>
                <TableHead className="text-right max-sm:hidden">Sites</TableHead>
                <TableHead className="text-right max-sm:hidden">Training pages</TableHead>
                <TableHead className="text-right">ChromeRAG F1</TableHead>
                <TableHead className="text-right">Trafilatura F1</TableHead>
                <TableHead className="text-right">
                  <span className="sm:hidden">Gap</span>
                  <span className="max-sm:hidden">Difference</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {forumByPlatform.map((p) => (
                <TableRow key={p.platform}>
                  <TableCell className="font-semibold">{NAMES[p.platform]}</TableCell>
                  <TableCell className="text-right font-mono">{p.pages}</TableCell>
                  <TableCell className="text-right font-mono max-sm:hidden">{p.sites}</TableCell>
                  <TableCell className="text-right font-mono max-sm:hidden">{p.platform === "not_identified" ? "unknown" : p.trainingPages}</TableCell>
                  <TableCell className="text-right font-mono">{f3(p.chromerag)}</TableCell>
                  <TableCell className="text-right font-mono">{f3(p.trafilatura_comments)}</TableCell>
                  <TableCell className="text-right font-mono">
                    {p.difference === 0 ? f3(0) : signed(p.difference)}
                    {p.interval && (
                      <span className="max-sm:hidden">{` [${signed(p.interval[0])}, ${signed(p.interval[1])}]`}</span>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        <p className="mt-3 text-sm text-muted-foreground">
          ChromeRAG 0.1.5 without its metadata block, against Trafilatura 2.2.0 with comments on. Both scored zero on the one
          Discourse page. <a className="link" href={source("evaluations/2026-12-release-0.1.9/FORUMS.md")}>The same table with its source files</a>
        </p>
        <div className="prose-copy mt-5">
          <p>
            On the {forumPlatforms.unseen.pages} pages whose software does not occur among the training forums, the difference
            to Trafilatura with comments on was {withInterval(forumPlatforms.unseen.diff)}. That does not show a gain, so we make no claim for other forum software. On the{" "}
            {forumPlatforms.seen.pages} pages with known software it was {withInterval(forumPlatforms.seen.diff)}.
          </p>
          <p>
            We made this table after the fact, from the saved scores of version 0.1.5, and grouped the pages with a detector we
            wrote. The limits above apply to every row. "Training pages" counts forum
            pages only: bbPress also occurs on 10 training pages of other types.
          </p>
        </div>
      </Section>

      <Section title="What you do not get, and other routes">
        <div className="mt-5 grid gap-x-14 gap-y-8 lg:grid-cols-2">
          <div className="space-y-4">
            <h3 className="text-xl">Not separate posts</h3>
            <p>
              ChromeRAG returns one Markdown text for the whole page. Names and dates often stay in that text, as on{" "}
              <a className="link" href={at("#thread")}>
                the example thread
              </a>
              , but there is no field for the author or date of a post. If your study needs one record per post, this is the
              wrong tool.
            </p>
            <p>
              It reads one page at a time and does not follow "next page" links. Forum posts are written by people: check the
              forum's terms and your ethics rules before you collect them.
            </p>
          </div>
          <div className="space-y-4">
            <h3 className="text-xl">Consider these as well</h3>
            <ul className="list-disc space-y-3 pl-5">
              <li>
                The forum's own interface. Some forum software offers an API that returns posts with author and date.
              </li>
              <li>
                <a className="link" href="https://arxiv.org/abs/2102.02240">
                  Harvest
                </a>
                , a research tool made for forums, which returns separate posts.
              </li>
              <li>
                <a className="link" href="https://github.com/Murrough-Foley/rs-trafilatura">
                  rs-trafilatura
                </a>
                , which adapts its rules to the type of page. Its F1 here is {f3(scores.rs_trafilatura.f1)}. The difference to ChromeRAG
                is not settled: {withInterval(f1Diff.rs_trafilatura)}. ChromeRAG has the lower precision:{" "}
                {pct(scores.chromerag.p)} of its output belongs there, against {pct(scores.rs_trafilatura.p)}, a difference of{" "}
                {withInterval(forumPrecisionDiffRs)}.
              </li>
            </ul>
          </div>
        </div>
      </Section>

      <Section title="Try it on one of your pages">
        <Code
          className="mt-5 max-w-[52rem]"
          label="Terminal"
          text={`pip install chromerag
chromerag extract saved-thread.html -o thread.md

# keeps more, if replies are still missing
chromerag extract saved-thread.html -o thread.md --priority coverage`}
        />
        <p className="prose-copy mt-5">
          Count the posts in the browser and in the Markdown. If the numbers differ, the page is worth a{" "}
          <a href="https://github.com/pedapudibhargav/ChromeRAG/issues">bug report</a>.{" "}
          <a href={at("paper/")}>How to cite the tool in a methods section</a>
        </p>
      </Section>
    </>
  )
}
