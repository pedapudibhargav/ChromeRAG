const MINUS = "\u2212"

export const f3 = (n: number) => n.toFixed(3).replace("-", MINUS)
export const f2 = (n: number) => n.toFixed(2).replace("-", MINUS)
export const signed = (n: number) => {
  const text = Math.abs(n).toFixed(3)
  return (n < 0 && Number(text) !== 0 ? MINUS : "+") + text
}
export const pct = (n: number) => `${Math.round(n * 100)}%`
export const int = (n: number) => n.toLocaleString("en-US")

export type Interval = { mean: number; low: number; high: number }
export const interval = (d: Interval) => `[${signed(d.low)}, ${signed(d.high)}]`
export const withInterval = (d: Interval) => `${signed(d.mean)} ${interval(d)}`

export const TYPE_NAMES: Record<string, string> = {
  all: "All pages",
  forum: "Forum",
  documentation: "Documentation",
  article: "Article",
  service: "Service",
  listing: "Listing",
  product: "Product",
  collection: "Collection",
}
