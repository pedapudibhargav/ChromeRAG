import { StrictMode } from "react"
import { renderToString } from "react-dom/server"
import { Layout } from "@/components/Layout"
import { ORIGIN } from "@/lib/site"
import { NOT_FOUND, ROUTES, type Route } from "@/routes"

export { NOT_FOUND, ORIGIN, ROUTES }

export async function render(route: Route) {
  const { default: Page } = await route.load()
  return renderToString(
    <StrictMode>
      <Layout path={route.path}>
        <Page />
      </Layout>
    </StrictMode>,
  )
}
