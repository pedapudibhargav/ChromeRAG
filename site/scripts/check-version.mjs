// The pages describe one release ("version" in package.json). Stop the build when the package in this checkout or the
// saved example outputs belong to another one. SITE_DRAFT=1 (npm run build:draft) prints the differences and goes on.
import { readFileSync } from "node:fs"

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf-8")
const stated = JSON.parse(read("../package.json")).version
const found = {
  "pyproject.toml": read("../../pyproject.toml").match(/^version = "([^"]+)"/m)?.[1],
  "site/src/data/examples.json (npm run data)": JSON.parse(read("../src/data/examples.json")).chromerag_version,
}
const wrong = Object.entries(found).filter(([, version]) => version !== stated)
for (const [file, version] of wrong) console.error(`The site describes ChromeRAG ${stated}, but ${file} has ${version}.`)
if (wrong.length && process.env.SITE_DRAFT !== "1") {
  console.error("Set both to the same release before publishing. For a local preview use: npm run build:draft")
  process.exit(1)
}
if (wrong.length) console.error("Draft build: do not publish.")
