import "@/styles.css"
import { StrictMode } from "react"
import { hydrateRoot } from "react-dom/client"
import { Layout } from "@/components/Layout"
import { NOT_FOUND, ROUTES } from "@/routes"

// Old addresses inside the single page that this site replaced.
const MOVED: Record<string, string> = {
  "#explorer": "compare/pages/",
  "#wcxb": "results-v0.1.4.html#wcxb",
  "#benchmark": "results-v0.1.4.html#benchmark",
  "#retrieval": "results-v0.1.4.html#retrieval",
  "#judging": "results-v0.1.4.html#judging",
  "#templates": "results-v0.1.4.html#templates",
}

const root = document.getElementById("root")!
const path = root.dataset.path ?? ""
const base = import.meta.env.BASE_URL
if (path === "" && location.hash in MOVED) location.replace(base + MOVED[location.hash])

const route = [...ROUTES, NOT_FOUND].find((r) => r.path === path)
if (route) {
  const { default: Page } = await route.load()
  hydrateRoot(
    root,
    <StrictMode>
      <Layout path={path}>
        <Page />
      </Layout>
    </StrictMode>,
  )
}
