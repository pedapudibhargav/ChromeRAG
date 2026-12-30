// Write dist/licenses.txt: the license texts of the fonts and of every package the page code can contain.
import { existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const site = join(dirname(fileURLToPath(import.meta.url)), "..")
const lock = JSON.parse(readFileSync(join(site, "package-lock.json"), "utf-8")).packages
// Build tools that also leave some of their own code in the output.
const ALSO = ["node_modules/tailwindcss", "node_modules/tw-animate-css"]
const shipped = Object.keys(lock).filter((path) => path && ((!lock[path].dev && !path.includes("@types/")) || ALSO.includes(path)))

const texts = new Map()
const missing = []
for (const path of shipped) {
  const dir = join(site, path)
  if (!existsSync(dir)) continue // optional package for another system
  const pkg = JSON.parse(readFileSync(join(dir, "package.json"), "utf-8"))
  const file = readdirSync(dir).find((f) => /^licen[cs]e/i.test(f))
  if (!file) missing.push(`${pkg.name} ${pkg.version} (${pkg.license})`)
  const text = file ? readFileSync(join(dir, file), "utf-8").trim() : `License: ${pkg.license}. The package contains no license file.`
  texts.set(text, [...(texts.get(text) ?? []), `${pkg.name} ${pkg.version}`])
}
const shadcn = readFileSync(join(site, "src/components/ui/LICENSE"), "utf-8").trim()
texts.set(shadcn, ["shadcn/ui components (copied into the site and changed)"])

const line = "-".repeat(80)
writeFileSync(
  join(site, "dist", "licenses.txt"),
  `Licenses of the fonts, and of the packages from which the code of the ChromeRAG website is built\n\nChromeRAG itself has the MIT license: https://github.com/pedapudibhargav/ChromeRAG/blob/main/LICENSE.txt\n\n` +
    [...texts].map(([text, names]) => `${line}\n${[...new Set(names)].sort().join("\n")}\n${line}\n\n${text}\n`).join("\n"),
)
console.log(`licenses.txt: ${shipped.length} packages, ${texts.size} texts${missing.length ? `; without a license file: ${missing.join(", ")}` : ""}`)
