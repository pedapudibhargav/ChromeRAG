// Read the built files the way a reader without JavaScript would, and stop the build if something is missing.
import { existsSync, readFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const site = join(dirname(fileURLToPath(import.meta.url)), "..")
const dist = join(site, "dist")
const { ROUTES } = await import(join(site, ".ssr", "entry-server.js"))
const errors = []
const expect = (ok, message) => ok || errors.push(message)
const decode = (s) =>
  s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, "&")
const text = (html) =>
  decode(html.replace(/<script[\s\S]*?<\/script>/g, " ").replace(/<!--[\s\S]*?-->/g, "").replace(/<[^>]+>/g, " ")).replace(/\s+/g, " ")

const pages = new Map(ROUTES.map((r) => [r.path, readFileSync(join(dist, r.path, "index.html"), "utf-8")]))
pages.set("results-v0.1.4.html", readFileSync(join(dist, "results-v0.1.4.html"), "utf-8"))
const ids = new Map([...pages].map(([path, html]) => [path, new Set([...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]))]))

// Sentences and figures that must be readable without JavaScript.
const MUST = {
  "": ["10.1016/j.softx.2026.103360", "@article{", "TY - JOUR", "pip install chromerag", "E24"],
  "compare/": ["0.884", "0.891", "0.860", "0.853", "consulted these test pages", "saw in training", "ran with comments off"],
  "compare/pages/": ["nytimes.com", "MarkItDown", "consulted these pages"],
  "how-it-works/": ["New in 0.1.9", "stiff steps"],
  "forums/": ["93%", "78%", "+0.103 [+0.053, +0.165]", "saw in training", "consulted the test pages", "for forum pages only", "−0.359", "−0.387", "after the fact", "−0.065 [−0.115, −0.001]"],
  "rag-answers/": ["+0.008 [−0.040, +0.054]", "−0.038 [−0.090, +0.012]", "Both tools remove boilerplate"],
  "baseline/": ["chromerag baseline", "0.884"],
  "paper/": ["10.1016/j.softx.2026.103360", "Menus, banners and footers pollute", "@article{"],
}

const titles = new Set()
for (const route of ROUTES) {
  const name = `/${route.path}`
  const html = pages.get(route.path)
  const plain = text(html)
  const words = plain.split(" ").length
  expect((html.match(/<h1[\s>]/g) ?? []).length === 1, `${name}: needs exactly one h1`)
  let level = 0
  for (const [, l] of html.matchAll(/<h([1-6])[\s>]/g)) {
    expect(Number(l) <= level + 1, `${name}: heading jumps from h${level} to h${l}`)
    level = Number(l)
  }
  expect(route.title.length <= 60, `${name}: title has ${route.title.length} characters`)
  expect(route.description.length <= 160, `${name}: description has ${route.description.length} characters`)
  expect(!titles.has(route.title), `${name}: title is used twice`)
  titles.add(route.title)
  // A second record of the article could split its citations in Google Scholar.
  expect(!/<meta name="citation_/.test(html), `${name}: has citation_* meta tags`)
  expect(words > 300, `${name}: only ${words} words`)
  for (const s of MUST[route.path] ?? []) expect(plain.includes(s), `${name}: missing text "${s}"`)
  if (["", "paper/"].includes(route.path)) expect(html.includes("https://doi.org/10.5281/zenodo.22970289"), `${name}: no link to the software DOI`)
  for (const [, id] of html.matchAll(/aria-(?:controls|labelledby)="([^"]+)"/g))
    expect(id.split(" ").every((i) => ids.get(route.path).has(i)), `${name}: no element with id ${id}`)
  for (const [, json] of html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)) JSON.parse(json)
  for (const [tag] of html.matchAll(/<img\b[^>]*>/g)) expect(/\salt="/.test(tag), `${name}: image without alt text`)

  // Nothing may load from another host, and every link inside the site must have a target.
  for (const [tag] of html.matchAll(/<(?:script|link|img|iframe|source)\b[^>]*>/g)) {
    const url = tag.match(/\s(?:src|href)="([^"]+)"/)?.[1]
    if (url && !/rel="canonical"/.test(tag)) expect(url.startsWith("/ChromeRAG/"), `${name}: loads ${url}`)
  }
  for (const [, raw] of html.matchAll(/<a\b[^>]*\shref="([^"]+)"/g)) {
    const href = decode(raw)
    if (/^https:\/\//.test(href)) continue
    const [path, hash] = (href.startsWith("#") ? `/ChromeRAG/${route.path}${href}` : href).split("#")
    if (!path.startsWith("/ChromeRAG/")) { errors.push(`${name}: odd link ${href}`); continue }
    const target = path.slice("/ChromeRAG/".length)
    if (pages.has(target)) expect(!hash || ids.get(target).has(hash), `${name}: no target for ${href}`)
    else expect(existsSync(join(dist, target)), `${name}: no file for ${href}`)
  }
  console.log(`${name.padEnd(18)} ${String(words).padStart(6)} words  ${String(Math.round(html.length / 1024)).padStart(4)} KB`)
}
for (const file of ["og.png", "licenses.txt"]) expect(existsSync(join(dist, file)), `${file} is missing`)
const notFound = readFileSync(join(dist, "404.html"), "utf-8")
expect(/<meta name="robots" content="noindex"/.test(notFound) && !/rel="canonical"/.test(notFound), "404.html: must have noindex and no canonical address")
for (const path of ["", "compare/", "forums/", "paper/"]) expect(notFound.includes(`href="/ChromeRAG/${path}"`), `404.html: no link to /${path}`)
for (const dir of ["compare/pages/"]) expect((pages.get(dir).match(/<tr/g) ?? []).length === 512, `/${dir}: expected 511 rows`)

if (errors.length) {
  console.error(`\n${errors.length} problems\n- ${errors.join("\n- ")}`)
  process.exit(1)
}
console.log("HTML checks passed")
