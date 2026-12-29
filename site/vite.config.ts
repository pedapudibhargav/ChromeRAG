import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// The version shown on the site is the version of the package in this repository.
const pyproject = readFileSync(new URL("../pyproject.toml", import.meta.url), "utf-8")
const version = pyproject.match(/^version = "([^"]+)"/m)?.[1]
if (!version) throw new Error("no version in ../pyproject.toml")

export default defineConfig({
  base: "/ChromeRAG/",
  plugins: [react(), tailwindcss()],
  define: { __VERSION__: JSON.stringify(version) },
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  build: { manifest: true, assetsInlineLimit: 0 },
})
