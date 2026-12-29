import { useState } from "react"
import { IntervalPlot } from "@/components/IntervalPlot"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { groups } from "@/data/results.json"
import { TYPE_NAMES, f3 } from "@/lib/format"

const RIVALS = [
  { key: "trafilatura_comments", name: "Trafilatura 2.2.0, comments on", short: "Trafilatura" },
  { key: "trafilatura", name: "Trafilatura 2.2.0, comments off", short: "Trafilatura" },
  { key: "rs_trafilatura", name: "rs-trafilatura 0.1.1", short: "rs-trafilatura" },
  { key: "readability", name: "Readability", short: "Readability" },
  { key: "markitdown", name: "MarkItDown", short: "MarkItDown" },
] as const

/** F1 difference by page type, one panel per tool, with a filter for the page type. */
export function ResultsByType() {
  const [type, setType] = useState("every")
  const shown = groups.filter((g) => type === "every" || g.type === type)
  return (
    <Tabs defaultValue="trafilatura_comments" className="mt-8">
      <TabsList aria-label="Compare ChromeRAG with" className="h-auto! flex-wrap justify-start">
        {RIVALS.map((r) => (
          <TabsTrigger key={r.key} value={r.key} className="h-8 flex-none px-3">
            {r.name}
          </TabsTrigger>
        ))}
      </TabsList>
      <div className="needs-js mt-2 mb-4">
        <ToggleGroup
          type="single"
          value={type}
          onValueChange={(v) => setType(v || "every")}
          aria-label="Page type"
          variant="outline"
          size="sm"
          spacing={1}
          className="flex-wrap"
        >
          <ToggleGroupItem value="every">Every type</ToggleGroupItem>
          {groups
            .filter((g) => g.type !== "all")
            .map((g) => (
              <ToggleGroupItem key={g.type} value={g.type}>
                {TYPE_NAMES[g.type]}
              </ToggleGroupItem>
            ))}
        </ToggleGroup>
      </div>
      {RIVALS.map((r) => (
        <TabsContent key={r.key} value={r.key}>
          <h3 className="mb-3 text-lg">Word F1 of ChromeRAG minus {r.name}</h3>
          <IntervalPlot
            better="ChromeRAG higher"
            worse={`${r.short} higher`}
            rows={shown.map((g) => ({
              key: g.type,
              name: TYPE_NAMES[g.type],
              note: `${g.pages} pages: ${f3(g.scores.chromerag.f1)} against ${f3(g.scores[r.key].f1)}`,
              diff: g.f1Diff[r.key],
            }))}
          />
        </TabsContent>
      ))}
      <p className="mt-2 text-sm text-muted-foreground">
        Filled dot: the 95% interval stays on one side of zero. Open dot: it includes zero, so these pages do not settle
        the question. Intervals resample websites, not single pages.
      </p>
    </Tabs>
  )
}
