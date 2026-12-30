import { PageHead } from "@/components/Layout"
import { at } from "@/lib/site"

const LINKS = [
  { path: "", name: "What ChromeRAG is and how to try it" },
  { path: "compare/", name: "Which extractor for which page" },
  { path: "forums/", name: "Forum threads with missing replies" },
  { path: "paper/", name: "The paper and how to cite it" },
]

export default function NotFound() {
  return (
    <PageHead title="This page does not exist">
      <p>The address may be old or mistyped. These pages exist:</p>
      <ul className="list-disc space-y-2 pl-5">
        {LINKS.map((l) => (
          <li key={l.path}>
            <a href={at(l.path)}>{l.name}</a>
          </li>
        ))}
      </ul>
    </PageHead>
  )
}
