// Draw public/og.png, the picture shown when a link to the site is shared. Run by hand after the results change:
//   CHROME="/path/to/chrome" node scripts/og-image.mjs
// The figures come from src/data/results.json.
import { execFileSync } from "node:child_process"
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { dirname, join } from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"

const site = join(dirname(fileURLToPath(import.meta.url)), "..")
const chrome = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
const { groups } = JSON.parse(readFileSync(join(site, "src/data/results.json"), "utf-8"))
const forum = groups.find((g) => g.type === "forum")
const pct = (n) => `${Math.round(n * 100)}%`
const ours = pct(forum.scores.chromerag.r)
const theirs = pct(forum.scores.trafilatura_comments.r)
const font = pathToFileURL(join(site, "node_modules/@fontsource-variable/schibsted-grotesk/files/schibsted-grotesk-latin-wght-normal.woff2"))

// Real parts of the example thread, marked the way ChromeRAG treated them.
const { thread } = JSON.parse(readFileSync(join(site, "src/data/examples.json"), "utf-8"))
const LINES = [["New posts", "Search", "Log in"], ["Dishwasher stops mid-cycle"], ["by tilda_k"], ["E24 means the water"], ["Report", "Share"], ["Sponsored: 20% off"], ["Privacy", "Terms"]]
const lines = LINES.map((starts) => {
  const parts = starts.map((start) => {
    const i = thread.parts.findIndex((p) => p.text.startsWith(start))
    const { text, kind } = thread.parts[i]
    if (!thread.tools.chromerag.kept[i]) return `<s>${text}</s>`
    return `<mark${kind === "post" ? "" : ' class="site"'}>${text}</mark>`
  })
  return `<div>${parts.join(" &nbsp; ")}</div>`
}).join("")

const html = `<!doctype html><meta charset="utf-8"><style>
@font-face { font-family: S; src: url("${font}"); font-weight: 400 900 }
* { margin: 0; box-sizing: border-box }
body { width: 1200px; height: 630px; padding: 60px 68px; background: #fff; color: #13212a; font: 400 30px/1.3 S; display: grid; grid-template-columns: 640px 1fr; column-gap: 64px }
h1 { font-size: 62px; line-height: 1.06; letter-spacing: -.02em; font-weight: 750 }
.name { font-weight: 750; font-size: 34px; margin-bottom: 26px }
p { margin-top: 28px } small { display: block; margin-top: 14px; font-size: 22px; color: #51626d }
.page { align-self: center; border: 2px solid #d5dee3; border-radius: 8px; padding: 26px 28px; font-size: 21px; line-height: 1.3 }
.page div { margin: 11px 0 } .page small { font-size: 19px; margin-top: 18px } s { color: #66757f } mark { background: #ffe66b; color: #1c1a05; padding: 2px 5px; -webkit-box-decoration-break: clone } .site { background: #fbdcc8; color: #5d2a06 }
</style><body><div><div class="name">ChromeRAG</div><h1>Boilerplate removal for web pages you feed to a language model</h1>
<p>On ${forum.pages} forum pages it keeps ${ours} of the reference words. Trafilatura 2.2.0 with comments on keeps ${theirs}.</p>
<small>Most of these forums run software seen in training, and the test pages were consulted during development.</small></div>
<div class="page">${lines}<small><mark class="site">Orange</mark> belongs to the site, but ChromeRAG leaves it in.</small></div>`
const dir = mkdtempSync(join(tmpdir(), "og-"))
writeFileSync(join(dir, "og.html"), html)
execFileSync(chrome, [
  "--headless=new", "--disable-gpu", "--no-first-run", "--disable-background-networking", "--disable-component-update", "--disable-sync",
  "--host-resolver-rules=MAP * ~NOTFOUND", "--allow-file-access-from-files", `--user-data-dir=${join(dir, "profile")}`,
  "--force-device-scale-factor=1", "--hide-scrollbars", "--window-size=1200,630", "--virtual-time-budget=2000",
  `--screenshot=${join(site, "public/og.png")}`, pathToFileURL(join(dir, "og.html")).href,
], { stdio: "ignore" })
console.log(`wrote public/og.png: ${ours} against ${theirs}`)
