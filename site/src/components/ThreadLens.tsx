import type { ReactNode } from "react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { groups } from "@/data/results.json"
import { thread } from "@/data/examples.json"
import { pct } from "@/lib/format"
import { type Part, REGIONS, type ToolKey, isPost } from "@/lib/thread"
import { cn } from "@/lib/utils"

const { tools } = thread
const forum = groups.find((g) => g.type === "forum")!
const kinds = (tool: ToolKey) => {
  const counts = new Map<string, number>()
  thread.parts.forEach((p, i) => {
    if (tools[tool].kept[i] && !isPost(p)) counts.set(p.kind, (counts.get(p.kind) ?? 0) + 1)
  })
  return counts
}
const LEFT_IN: Record<string, (n: number) => string> = {
  "Member details": () => "the member details",
  "Author and date": () => "the author and date lines",
  Signature: (n) => (n === 1 ? "one signature" : `${n} signatures`),
  "Post buttons": (n) => (n === 1 ? "one button label" : `${n} button labels`),
  Advertisement: () => "the advertisement",
}
const leftIn = [...kinds("chromerag")].map(([kind, n]) => LEFT_IN[kind]?.(n) ?? kind.toLowerCase())
const leftInText = `${leftIn.slice(0, -1).join(", ")} and ${leftIn.at(-1)}`

const PANELS: { key: ToolKey; summary: ReactNode }[] = [
  {
    key: "chromerag",
    summary: (
      <>
        ChromeRAG keeps all five posts, including the one that solves the problem. The result is not perfect:{" "}
        {tools.chromerag.otherWordsKept} words of site text stay, namely {leftInText}.
      </>
    ),
  },
  {
    key: "markitdown",
    summary: (
      <>
        A plain converter keeps everything. All {tools.markitdown.postWordsKept} words of the discussion are there, and so
        are {tools.markitdown.otherWordsKept} words that belong to the site.
      </>
    ),
  },
  {
    key: "trafilatura",
    summary: (
      <>
        On this page Trafilatura keeps the first post and drops every reply, even with comments switched on. That is worse
        than its usual result: on 51 real forum pages it kept {pct(forum.scores.trafilatura_comments.r)} of the reference
        words.
      </>
    ),
  },
]

function Piece({ part, kept }: { part: Part; kept: boolean }) {
  const text = part.text
  if (!kept) return <del className="text-gone decoration-1">{text}</del>
  if (isPost(part)) return <mark className="box-decoration-clone bg-mark px-1 py-0.5 text-mark-foreground">{text}</mark>
  return (
    <mark className="box-decoration-clone border-b-2 border-dotted border-leak-line bg-leak px-1 py-0.5 text-leak-foreground">
      {text}
    </mark>
  )
}

const wordCount = (part: Part) => part.text.split(/\s+/).length

/** The whole page as one bar, from top to bottom, so that a missing reply shows without scrolling. */
function PageBar({ tool }: { tool: ToolKey }) {
  const kept = tools[tool].kept
  return (
    <div className="mt-5" aria-hidden>
      <p className="mb-1.5 text-sm text-muted-foreground">The whole page as a bar, top of the page on the left. Wider means more words.</p>
      <div className="flex gap-[3px]">
        {REGIONS.map((region, r) => {
          const words = region.items.reduce((n, { part }) => n + wordCount(part), 0)
          return (
            <div key={r} className="min-w-0" style={{ flex: `${words} 1 0` }} title={region.name}>
              <div className="flex h-7 gap-px overflow-hidden rounded-xs">
                {region.items.map(({ part, index }) => (
                  <span
                    key={index}
                    className={cn(
                      "border",
                      !kept[index] && "border-border bg-background",
                      kept[index] && (isPost(part) ? "border-mark bg-mark" : "border-leak-line bg-leak"),
                    )}
                    style={{ flex: `${wordCount(part)} 1 0` }}
                  />
                ))}
              </div>
              {region.name.startsWith("Post ") && (
                <p className="mt-1 text-center text-xs text-muted-foreground">
                  <span className="hidden sm:inline">{region.name}</span>
                  <span className="sm:hidden">{region.name.slice(5)}</span>
                </p>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

const INLINE = new Set(["li", "button", "a", "dt", "dd"])

function PagePane({ tool }: { tool: ToolKey }) {
  const kept = tools[tool].kept
  return (
    <div
      tabIndex={0}
      role="region"
      aria-label={`The thread, with the parts ${tools[tool].name} keeps marked`}
      className="max-h-[34rem] overflow-y-auto rounded-md border bg-card"
    >
      {REGIONS.map((region, r) => (
        <div key={r} className="border-b px-4 py-3 last:border-b-0">
          <p className="text-xs text-muted-foreground">{region.name}</p>
          <div className="mt-1 text-[0.95rem] leading-7">
            {region.items.map(({ part, index }) => {
              const inOrderedList = isPost(part) && part.tag === "li"
              return INLINE.has(part.tag) && !inOrderedList ? (
                <span key={index} className="mr-3 inline-block text-[0.86rem]">
                  <Piece part={part} kept={kept[index]} />
                </span>
              ) : (
                <p
                  key={index}
                  className={cn(
                    "my-1",
                    part.tag === "h1" && "text-lg font-bold",
                    inOrderedList && "pl-5",
                    !isPost(part) && "text-[0.86rem]",
                  )}
                >
                  <Piece part={part} kept={kept[index]} />
                </p>
              )
            })}
          </div>
        </div>
      ))}
    </div>
  )
}

function Legend() {
  return (
    <ul className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
      <li>
        <mark className="bg-mark px-1 text-mark-foreground">Kept, written by a person</mark>
      </li>
      <li>
        <mark className="border-b-2 border-dotted border-leak-line bg-leak px-1 text-leak-foreground">
          Kept, but belongs to the site
        </mark>
      </li>
      <li>
        <del className="text-gone">Removed</del>
      </li>
    </ul>
  )
}

export function ThreadLens() {
  return (
    <Tabs defaultValue="chromerag" className="mt-8 gap-4">
      <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4">
        <TabsList aria-label="Tool">
          {PANELS.map(({ key }) => (
            <TabsTrigger key={key} value={key} className="px-3">
              {tools[key].name}
            </TabsTrigger>
          ))}
        </TabsList>
        <Legend />
      </div>
      {PANELS.map(({ key, summary }) => (
        <TabsContent key={key} value={key}>
          <h3 className="without-js mb-2 text-lg">{tools[key].name}</h3>
          <p className="prose-copy">{summary}</p>
          <PageBar tool={key} />
          <div className="mt-5 grid gap-6 lg:grid-cols-2">
            <div className="min-w-0">
              <h3 className="mb-2 text-sm font-semibold">The page</h3>
              <PagePane tool={key} />
            </div>
            <div className="min-w-0">
              <h3 className="mb-2 text-sm font-semibold">
                What the model receives{" "}
                <span className="font-normal text-muted-foreground">
                  ({tools[key].name} {tools[key].version}, {tools[key].settings})
                </span>
              </h3>
              <pre
                tabIndex={0}
                role="region"
                aria-label={`Markdown output of ${tools[key].name}`}
                className="max-h-[34rem] overflow-y-auto rounded-md border bg-muted px-4 py-3 font-mono text-[0.8rem] leading-6 whitespace-pre-wrap wrap-anywhere"
              >
                {tools[key].markdown}
              </pre>
            </div>
          </div>
        </TabsContent>
      ))}
    </Tabs>
  )
}
