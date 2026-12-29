import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { thread } from "@/data/examples.json"
import { type Part, type Preset, isPost } from "@/lib/thread"

const PRESETS: { key: Preset; name: string; note: string }[] = [
  { key: "precision", name: "Precision, 0.70", note: "removes more" },
  { key: "balanced", name: "Balanced, 0.50", note: "the default" },
  { key: "coverage", name: "Coverage, 0.30", note: "keeps more" },
]

export const scored = thread.parts.filter((p): p is Part & { score: number } => p.score !== null)
const post = scored.filter(isPost)
const site = scored.filter((p) => !isPost(p))
const W = 1000
const LEFT = 4
const x = (score: number) => LEFT + score * (W - 2 * LEFT)

/** Stack dots that would overlap: one row per collision. */
function rows(parts: (Part & { score: number })[]) {
  const lastX: number[] = []
  return [...parts]
    .sort((a, b) => a.score - b.score)
    .map((part) => {
      let row = lastX.findIndex((v) => x(part.score) - v >= 17)
      if (row === -1) row = lastX.length
      lastX[row] = x(part.score)
      return { part, row }
    })
}
const LANES = [
  { name: "The discussion", dots: rows(post), color: "var(--ours)" },
  { name: "Text of the site", dots: rows(site), color: "var(--leak-line)" },
]

function Strip({ preset }: { preset: Preset }) {
  const threshold = thread.thresholds[preset]
  return (
    <div className="mt-4" aria-hidden>
      {LANES.map((lane) => {
        const height = 24 + Math.max(...lane.dots.map((d) => d.row)) * 18
        return (
          <div key={lane.name} className="mb-1">
            <p className="text-sm text-muted-foreground">{lane.name}</p>
            <div className="relative border-b" style={{ height }}>
              <div className="absolute inset-y-0 bg-secondary" style={{ left: `${threshold * 100}%`, right: 0 }} />
              <div className="absolute inset-y-0 w-0.5 bg-foreground" style={{ left: `${threshold * 100}%` }} />
              {lane.dots.map(({ part, row }, i) => (
                <span
                  key={i}
                  title={`${part.score.toFixed(2)}  ${part.text.slice(0, 80)}`}
                  className="absolute size-2.5 -translate-x-1/2 rounded-full border-2 sm:size-3"
                  style={{
                    left: `${part.score * 100}%`,
                    bottom: 5 + row * 18,
                    borderColor: lane.color,
                    background: part[preset] ? lane.color : "var(--background)",
                  }}
                />
              ))}
            </div>
          </div>
        )
      })}
      <div className="flex justify-between font-mono text-xs text-muted-foreground">
        <span>0, not content</span>
        <span className="hidden sm:inline">0.5</span>
        <span>1, content</span>
      </div>
    </div>
  )
}

const quote = (p: Part) => `"${p.text.length > 58 ? `${p.text.slice(0, 55)}...` : p.text}"`
const list = (items: Part[]) => {
  const counts = new Map<string, number>()
  for (const p of items) {
    const key = p.kind === "Post buttons" || p.text.length < 12 ? `"${p.text}"` : quote(p)
    counts.set(key, (counts.get(key) ?? 0) + 1)
  }
  return [...counts].map(([text, n]) => (n > 1 ? `${text} (${n} times)` : text))
}

function Change({ preset }: { preset: Preset }) {
  const keptPost = post.filter((p) => p[preset]).length
  const keptSite = site.filter((p) => p[preset]).length
  const lost = scored.filter((p) => p.balanced && !p[preset])
  const added = scored.filter((p) => !p.balanced && p[preset])
  const changed = preset === "precision" ? lost : added
  return (
    <div className="prose-copy mt-5" aria-live="polite">
      <p>
        Keeps {keptPost} of {post.length} blocks of the discussion and {keptSite} of {site.length} scored blocks that
        belong to the site.
      </p>
      {preset !== "balanced" && (
        <p>
          Compared with the default it also {preset === "precision" ? "removes" : "keeps"} {list(changed).join(", ")}.
        </p>
      )}
    </div>
  )
}

export function ScoreStrip() {
  return (
    <>
      <Tabs defaultValue="balanced" className="mt-8">
        <TabsList aria-label="Setting" className="h-auto! flex-wrap justify-start">
          {PRESETS.map((p) => (
            <TabsTrigger key={p.key} value={p.key} className="h-8 flex-none px-3">
              {p.name}
            </TabsTrigger>
          ))}
        </TabsList>
        {PRESETS.map((p) => (
          <TabsContent key={p.key} value={p.key}>
            <h3 className="without-js text-lg">{p.name}</h3>
            <p className="mt-2 text-sm text-muted-foreground">
              Setting: {p.key} ({p.note}). Each dot is one block. Filled dots stay, open dots are removed. The dark line is
              the threshold.
            </p>
            <Strip preset={p.key} />
            <Change preset={p.key} />
          </TabsContent>
        ))}
      </Tabs>
      <details className="mt-6">
        <summary className="cursor-pointer font-semibold">All {scored.length} scored blocks as a table</summary>
        <div className="mt-3 max-h-96 overflow-y-auto rounded-md border" tabIndex={0} role="region" aria-label="Scored blocks">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-16 text-right">Score</TableHead>
                <TableHead>Block</TableHead>
                <TableHead>Part of the page</TableHead>
                <TableHead>By default</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {scored.map((p, i) => (
                <TableRow key={i}>
                  <TableCell className="text-right font-mono text-sm">{p.score.toFixed(2)}</TableCell>
                  <TableCell className="min-w-56 whitespace-normal">{p.text}</TableCell>
                  <TableCell>{isPost(p) ? "Discussion" : p.kind}</TableCell>
                  <TableCell>{p.balanced ? "kept" : "removed"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </details>
    </>
  )
}
