import { StrictMode } from "react"
import { renderToString } from "react-dom/server"
import { Layout } from "@/components/Layout"
import { ORIGIN } from "@/lib/site"
import { ROUTES, type Route } from "@/routes"

export { ORIGIN, ROUTES }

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
