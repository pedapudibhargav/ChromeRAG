// Render every route to a static HTML file with its own head, and write sitemap.xml.
import { copyFileSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const site = join(dirname(fileURLToPath(import.meta.url)), "..")
const dist = join(site, "dist")
const repo = join(site, "..")
const { NOT_FOUND, ROUTES, ORIGIN, render } = await import(join(site, ".ssr", "entry-server.js"))
const base = `${ORIGIN}/ChromeRAG/`

const template = readFileSync(join(dist, "index.html"), "utf-8")
const manifest = JSON.parse(readFileSync(join(dist, ".vite", "manifest.json"), "utf-8"))
const esc = (s) => s.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;")
const fonts = readdirSync(join(dist, "assets")).filter((f) => f.startsWith("schibsted") && f.endsWith(".woff2"))

function crumbs(route) {
  const above = ROUTES.filter((r) => route.path.startsWith(r.path))
  return {
    "@type": "BreadcrumbList",
    itemListElement: above.map((r, i) => ({ "@type": "ListItem", position: i + 1, name: r.name, item: base + r.path })),
  }
}

for (const route of [...ROUTES, NOT_FOUND]) {
  const missing = route === NOT_FOUND
  const url = base + route.path
  const graph = [...(route.jsonLd ?? []), ...(route.path && !missing ? [crumbs(route)] : [])]
  const scripts = [route.module, ...(manifest[route.module].imports ?? [])].map((key) => manifest[key].file)
  const head = [
    `<title>${esc(route.title)}</title>`,
    `<meta name="description" content="${esc(route.description)}" />`,
    ...(missing ? [`<meta name="robots" content="noindex" />`] : [`<link rel="canonical" href="${url}" />`]),
    `<meta property="og:type" content="website" />`,
    `<meta property="og:site_name" content="ChromeRAG" />`,
    `<meta property="og:title" content="${esc(route.title)}" />`,
    `<meta property="og:description" content="${esc(route.description)}" />`,
    `<meta property="og:url" content="${url}" />`,
    `<meta property="og:image" content="${base}og.png" />`,
    `<meta property="og:image:width" content="1200" />`,
    `<meta property="og:image:height" content="630" />`,
    `<meta property="og:image:alt" content="A forum thread after ChromeRAG: the menu and most buttons are struck out, the posts are highlighted, and a line about the author and an advertisement stay." />`,
    `<meta name="twitter:card" content="summary_large_image" />`,
    ...fonts.map((f) => `<link rel="preload" as="font" type="font/woff2" crossorigin href="/ChromeRAG/assets/${f}" />`),
    ...scripts.map((f) => `<link rel="modulepreload" crossorigin href="/ChromeRAG/${f}" />`),
    !missing && `<script type="application/ld+json">${JSON.stringify({ "@context": "https://schema.org", "@graph": graph }).replace(/</g, "\\u003c")}</script>`,
  ].filter(Boolean).join("\n    ")
  const app = await render(route)
  const html = template
    .replace("<!--head-->", () => head)
    .replace('<div id="root"><!--app--></div>', () => `<div id="root" data-path="${route.path}">${app}</div>`)
  const file = missing ? join(dist, route.path) : join(dist, route.path, "index.html")
  mkdirSync(dirname(file), { recursive: true })
  writeFileSync(file, html)
}

const day = (process.env.SITE_DATE ?? new Date().toISOString()).slice(0, 10)
writeFileSync(
  join(dist, "sitemap.xml"),
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${ROUTES.map(
    (r) => `  <url><loc>${base}${r.path}</loc><lastmod>${day}</lastmod></url>`,
  ).join("\n")}\n</urlset>\n`,
)

// Files that other pages or readers may already link to, and the example that the home page offers for download.
mkdirSync(join(dist, "data"), { recursive: true })
for (const name of ["leaderboard", "corpus_comparison_report", "retrieval_eval_report", "stce_summary", "test_report", "final_results"])
  copyFileSync(join(repo, "docs", "data", `${name}.json`), join(dist, "data", `${name}.json`))
copyFileSync(join(repo, "docs", "results-v0.1.4.html"), join(dist, "results-v0.1.4.html"))
mkdirSync(join(dist, "examples"), { recursive: true })
copyFileSync(join(site, "examples", "forum-thread.html"), join(dist, "examples", "forum-thread.html.txt"))
copyFileSync(join(site, "examples", "find_repeated.py"), join(dist, "examples", "find_repeated.py"))
writeFileSync(join(dist, ".nojekyll"), "")
rmSync(join(dist, ".vite"), { recursive: true })
console.log(`rendered ${ROUTES.length} pages`)
