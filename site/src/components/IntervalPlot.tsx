import { type Interval, signed, withInterval } from "@/lib/format"
import { cn } from "@/lib/utils"

export type PlotRow = { key: string; name: string; note?: string; diff: Interval }

const TICKS_NEAR = [-0.2, -0.1, 0, 0.1, 0.2]
const TICKS_FAR = [-0.2, 0, 0.2, 0.4, 0.6]

/**
 * Differences with 95% intervals. A filled dot means the interval stays on one side of zero, an open dot means it
 * includes zero. The values are printed beside each line, so the drawing is hidden from screen readers.
 */
export function IntervalPlot({ rows, better, worse }: { rows: PlotRow[]; better: string; worse: string }) {
  const far = rows.some((r) => r.diff.high > 0.26)
  const ticks = far ? TICKS_FAR : TICKS_NEAR
  const min = far ? -0.24 : -0.21
  const max = far ? 0.62 : 0.26
  const at = (v: number) => `${((v - min) / (max - min)) * 100}%`
  const grid = "grid grid-cols-[1fr_auto] items-center gap-x-4 sm:grid-cols-[13.5rem_1fr_13rem]"
  return (
    <div>
      <p className="mb-2 text-sm text-muted-foreground sm:sr-only">
        Left of the zero line: {worse.replace(/^Other/, "other")}. Right of it: {better}.
      </p>
      <div className={cn(grid, "hidden text-sm text-muted-foreground sm:grid")} aria-hidden>
        <span />
        <div className="relative h-6">
          <span className="absolute right-[calc(100%-var(--zero))] mr-2 whitespace-nowrap" style={{ "--zero": at(0) } as React.CSSProperties}>
            {worse}
          </span>
          <span className="absolute ml-2 whitespace-nowrap" style={{ left: at(0) }}>
            {better}
          </span>
        </div>
      </div>
      <ul>
        {rows.map(({ key, name, note, diff }) => {
          const clear = diff.low > 0 || diff.high < 0
          return (
            <li key={key} className={cn(grid, "border-t py-2")}>
              <span>
                <span className="font-semibold">{name}</span>
                {note && <span className="block text-sm text-muted-foreground">{note}</span>}
              </span>
              <span className="text-right font-mono text-[0.82rem] sm:order-3">
                <span className={clear ? "font-bold" : undefined}>{withInterval(diff)}</span>
              </span>
              <span className="relative col-span-2 h-7 sm:order-2 sm:col-span-1" aria-hidden>
                {ticks.map((t) => (
                  <span key={t} className={cn("absolute inset-y-0 w-px", t === 0 ? "bg-foreground" : "bg-border")} style={{ left: at(t) }} />
                ))}
                <span
                  className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-ours"
                  style={{ left: at(diff.low), width: `calc(${at(diff.high)} - ${at(diff.low)})` }}
                />
                <span
                  className={cn(
                    "absolute top-1/2 size-3 -translate-1/2 rounded-full border-2 border-ours",
                    clear ? "bg-ours" : "bg-background",
                  )}
                  style={{ left: at(diff.mean) }}
                />
              </span>
            </li>
          )
        })}
      </ul>
      <div className={cn(grid, "border-t pt-1 font-mono text-xs text-muted-foreground")} aria-hidden>
        <span className="hidden sm:block" />
        <div className="relative col-span-2 h-5 sm:col-span-1">
          {ticks.map((t) => (
            <span key={t} className="absolute -translate-x-1/2" style={{ left: at(t) }}>
              {t === 0 ? "0" : signed(t).slice(0, 4)}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
