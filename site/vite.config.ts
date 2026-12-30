import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// The release that the pages describe. scripts/check-version.mjs compares it with the package.
const { version } = JSON.parse(readFileSync(new URL("package.json", import.meta.url), "utf-8"))

export default defineConfig({
  base: "/ChromeRAG/",
  plugins: [react(), tailwindcss()],
  define: { __VERSION__: JSON.stringify(version) },
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  build: { manifest: true, assetsInlineLimit: 0 },
})
