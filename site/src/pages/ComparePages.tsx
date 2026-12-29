import { useMemo, useState } from "react"
import { PageHead } from "@/components/Layout"
import { Input } from "@/components/ui/input"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { columns, rows } from "@/data/pages.json"
import { TYPE_NAMES } from "@/lib/format"
import { at, source } from "@/lib/site"

type Row = (string | number)[]
const TOOLS: Record<string, string> = {
  chromerag: "ChromeRAG",
  rs_trafilatura: "rs-trafilatura",
  trafilatura: "Trafilatura, comments off",
  trafilatura_comments: "Trafilatura, comments on",
  readability: "Readability",
  boilerpy3: "BoilerPy3",
  justext: "jusText",
  markitdown: "MarkItDown",
}
const SORTS = {
  page: { name: "Page number", of: (r: Row) => Number(r[0]) },
  worst: { name: "Lowest ChromeRAG score", of: (r: Row) => Number(r[3]) },
  behind: {
    name: "ChromeRAG furthest behind Trafilatura",
    of: (r: Row) => Number(r[3]) - Math.max(Number(r[columns.indexOf("trafilatura")]), Number(r[columns.indexOf("trafilatura_comments")])),
  },
}

export default function ComparePages() {
  const [query, setQuery] = useState("")
  const [type, setType] = useState("every")
  const [sort, setSort] = useState<keyof typeof SORTS>("page")
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase()
    return (rows as Row[])
      .filter((r) => (type === "every" || r[1] === type) && (!q || String(r[2]).includes(q) || r[0] === q))
      .sort((a, b) => SORTS[sort].of(a) - SORTS[sort].of(b))
  }, [query, type, sort])
  return (
    <>
      <PageHead title="Every page, every score">
        <p>
          Averages hide the failures. This table gives the word F1 of seven web content extractors (Trafilatura with two
          settings) on each of the {rows.length} test pages, so you can look for sites like yours and see where ChromeRAG does badly.
        </p>
        <p>
          We consulted these pages while developing versions 0.1.3 and 0.1.4, so read the ChromeRAG scores as optimistic. The
          text of the pages belongs to their owners and is not shown. Site names are not links, because we have not
          checked the sites. The averages are on the <a href={at("compare/")}>comparison page</a>.
        </p>
      </PageHead>
      <div className="wrap mt-8">
        <div className="needs-js flex flex-wrap items-end gap-x-6 gap-y-4">
          <label className="w-full text-sm font-semibold sm:w-64">
            Site name or page number
            <Input className="mt-1 font-normal" type="search" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          <label className="text-sm font-semibold">
            Order
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value as keyof typeof SORTS)}
              className="mt-1 block h-9 max-w-full rounded-md border border-input bg-background px-2 font-normal focus-visible:ring-[3px] focus-visible:ring-ring/50"
            >
              {Object.entries(SORTS).map(([key, s]) => (
                <option key={key} value={key}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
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
            {Object.keys(TYPE_NAMES)
              .filter((t) => t !== "all")
              .map((t) => (
                <ToggleGroupItem key={t} value={t}>
                  {TYPE_NAMES[t]}
                </ToggleGroupItem>
              ))}
          </ToggleGroup>
        </div>
        <p className="mt-4 text-sm text-muted-foreground" aria-live="polite">
          {shown.length} of {rows.length} pages
        </p>
        <p className="text-sm text-muted-foreground sm:hidden">Move the table sideways to see the other scores.</p>
        <div className="mt-2 max-h-[80vh] overflow-auto rounded-md border" tabIndex={0} role="region" aria-label="Scores of single pages">
          <table className="w-full border-separate border-spacing-0 text-sm">
            <thead>
              <tr className="text-left">
                {["Page", "Type", "Site", ...columns.slice(3).map((c) => TOOLS[c])].map((name, i) => (
                  <th key={name} scope="col" className={`sticky top-0 border-b bg-muted px-3 ${i === 2 ? "max-sm:left-0 max-sm:z-20" : "z-10"} py-2 align-bottom lg:px-2 ${i > 2 ? "text-right" : ""} ${i < 2 ? "hidden sm:table-cell" : ""}`}>
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r[0]}>
                  <td className="hidden border-b px-3 py-1 font-mono sm:table-cell lg:px-2">{r[0]}</td>
                  <td className="hidden border-b px-3 py-1 sm:table-cell lg:px-2">{TYPE_NAMES[r[1]]}</td>
                  <td className="border-b bg-background px-3 py-1 wrap-anywhere max-sm:sticky max-sm:left-0 max-sm:z-10 max-sm:min-w-46 lg:px-2">{r[2]}</td>
                  {r.slice(3).map((v, i) => (
                    <td key={i} className={`border-b px-3 py-1 text-right font-mono lg:px-2 ${i === 0 ? "font-bold" : ""}`}>
                      {Number(v).toFixed(3)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-4 text-sm text-muted-foreground">
          Source:{" "}
          <a className="link" href={source("evaluations/2026-11-final/results/revision_rows/p03_extra_rows.json")}>
            per-page rows
          </a>{" "}
          and{" "}
          <a className="link" href={source("evaluations/2026-11-final/results/round2_checks/trafilatura_comments_wcxb.json")}>
            the run with comments on
          </a>
          , both for ChromeRAG 0.1.5. Page numbers are those of WCXB.
        </p>
      </div>
    </>
  )
}
