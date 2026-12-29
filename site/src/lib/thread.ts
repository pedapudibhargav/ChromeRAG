import { thread } from "@/data/examples.json"

export type Part = (typeof thread.parts)[number]
export type ToolKey = keyof typeof thread.tools
export type Preset = "precision" | "balanced" | "coverage"

export const isPost = (p: Part) => p.kind === "post"

export type Region = { name: string; items: { part: Part; index: number }[] }

/** Consecutive parts of the thread that belong together on the page. */
export const REGIONS: Region[] = (() => {
  const out: (Region & { key: string })[] = []
  let post = 0
  let lastPost: string | null = null
  thread.parts.forEach((part, index) => {
    const key = part.post ?? (part.kind === "post" ? "Title" : part.kind)
    const last = out.at(-1)
    if (last && last.key === key) {
      last.items.push({ part, index })
      return
    }
    if (part.post && part.post !== lastPost) {
      post += 1
      lastPost = part.post
    }
    out.push({ key, name: part.post ? `Post ${post}` : key, items: [{ part, index }] })
  })
  return out
})()
