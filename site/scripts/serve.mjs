// Serve dist/ at http://localhost:4173/ChromeRAG/, the way GitHub Pages serves it.
import { createServer } from "node:http"
import { readFile } from "node:fs/promises"
import { dirname, extname, join, normalize } from "node:path"
import { fileURLToPath } from "node:url"

const dist = join(dirname(fileURLToPath(import.meta.url)), "..", "dist")
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2", ".xml": "application/xml", ".txt": "text/plain; charset=utf-8" }
const port = Number(process.env.PORT ?? 4173)
createServer(async (req, res) => {
  const { pathname } = new URL(req.url, "http://localhost")
  if (!pathname.startsWith("/ChromeRAG/")) return res.writeHead(302, { location: "/ChromeRAG/" }).end()
  let file = normalize(decodeURIComponent(pathname.slice("/ChromeRAG/".length)))
  if (file.startsWith("..")) return res.writeHead(400).end()
  if (file === "." || file.endsWith("/")) file = join(file, "index.html")
  try {
    const body = await readFile(join(dist, file))
    res.writeHead(200, { "content-type": types[extname(file)] ?? "application/octet-stream" }).end(body)
  } catch {
    const body = await readFile(join(dist, "404.html")).catch(() => "Not found")
    res.writeHead(404, { "content-type": types[".html"] }).end(body)
  }
}).listen(port, "127.0.0.1", () => console.log(`http://localhost:${port}/ChromeRAG/`))
