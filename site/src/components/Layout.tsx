import { MoonIcon, SunIcon } from "lucide-react"
import type { ReactNode } from "react"
import { Button } from "@/components/ui/button"
import { ORCID, PAPER, PYPI, REPO, SOFTWARE, VERSION, at } from "@/lib/site"
import { cn } from "@/lib/utils"

const NAV = [
  { path: "how-it-works/", name: "How it works" },
  { path: "compare/", name: "Compare" },
  { path: "forums/", name: "Forums" },
  { path: "baseline/", name: "Use as a baseline" },
  { path: "paper/", name: "Paper and citation" },
]

const FOOTER = [
  {
    title: "Questions",
    links: [
      { href: at("forums/"), name: "Why are forum replies missing?" },
      { href: at("noisy-index/"), name: "Why is there footer text in my index?" },
      { href: at("rag-answers/"), name: "Does the extractor change RAG answers?" },
      { href: at("compare/"), name: "Which extractor for which page?" },
    ],
  },
  {
    title: "Software",
    links: [
      { href: REPO, name: "Source on GitHub" },
      { href: PYPI, name: "Package on PyPI" },
      { href: `${REPO}/blob/main/CHANGELOG.md`, name: "Changes by version" },
      { href: `${REPO}/issues`, name: "Report a problem" },
    ],
  },
  {
    title: "Research",
    links: [
      { href: PAPER, name: "Article in SoftwareX" },
      { href: at("paper/"), name: "Abstract and citation formats" },
      { href: at("compare/pages/"), name: "Scores for each of 511 pages" },
      { href: SOFTWARE, name: "Software archive on Zenodo" },
    ],
  },
]

export function Brand() {
  return (
    <span className="text-lg font-bold tracking-tight">
      <span className="text-muted-foreground">Chrome</span>
      <span className="rounded-xs bg-mark px-0.5 text-mark-foreground">RAG</span>
    </span>
  )
}

function ThemeToggle() {
  function toggle() {
    const dark = document.documentElement.classList.toggle("dark")
    try {
      localStorage.setItem("theme", dark ? "dark" : "light")
    } catch {
      // Private windows may refuse storage; the choice then lasts for this page only.
    }
  }
  return (
    <Button variant="ghost" size="icon" className="needs-js" onClick={toggle} aria-label="Switch between light and dark">
      <MoonIcon aria-hidden className="dark:hidden" />
      <SunIcon aria-hidden className="hidden dark:block" />
    </Button>
  )
}

export function Layout({ path, children }: { path: string; children: ReactNode }) {
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground"
      >
        Skip to the text
      </a>
      <header className="border-b bg-background md:sticky md:top-0 md:z-40">
        <div className="wrap flex flex-wrap items-center gap-x-6 gap-y-1 py-2.5">
          <a href={at()} aria-label="ChromeRAG home">
            <Brand />
          </a>
          <div className="ml-auto flex items-center gap-1 md:order-last md:ml-0">
            <Button asChild variant="ghost" size="sm">
              <a href={REPO}>GitHub</a>
            </Button>
            <ThemeToggle />
          </div>
          <nav aria-label="Site" className="w-full md:ml-auto md:w-auto">
            <ul className="flex flex-wrap gap-x-4 gap-y-0.5 text-[0.94rem]">
              {NAV.map((item) => (
                <li key={item.path}>
                  <a
                    href={at(item.path)}
                    aria-current={path === item.path ? "page" : undefined}
                    className={cn(
                      "inline-block border-b-2 border-transparent py-1 text-muted-foreground hover:text-foreground",
                      path.startsWith(item.path) && "border-foreground text-foreground",
                    )}
                  >
                    {item.name}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>
      <main id="main">{children}</main>
      <footer className="mt-24 border-t bg-muted">
        <div className="wrap grid gap-8 py-12 sm:grid-cols-3">
          {FOOTER.map((group) => (
            <div key={group.title}>
              <h2 className="text-base">{group.title}</h2>
              <ul className="mt-3 space-y-2 text-[0.94rem]">
                {group.links.map((l) => (
                  <li key={l.href + l.name}>
                    <a className="link" href={l.href}>
                      {l.name}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="wrap pb-8 text-sm text-muted-foreground">
          <p className="border-t pt-6">
            ChromeRAG {VERSION}, MIT license. Written by{" "}
            <a className="link" href={ORCID}>
              Bhargava Chary Peddapudi
            </a>
            . This site sets no cookies and loads nothing from other hosts.{" "}
            <a className="link" href={at("licenses.txt")}>
              Licenses of its fonts and code
            </a>
          </p>
        </div>
      </footer>
    </>
  )
}

/** The top of every page except the home page. */
export function PageHead({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="wrap pt-12 pb-4 sm:pt-16">
      <h1 className="max-w-[22ch] text-[2.1rem] sm:text-5xl">{title}</h1>
      <div className="prose-copy mt-6 text-lg">{children}</div>
    </div>
  )
}

export function Section({
  id,
  title,
  children,
  className,
}: {
  id?: string
  title: string
  children: ReactNode
  className?: string
}) {
  return (
    <section id={id} className={cn("wrap mt-16 sm:mt-24", className)}>
      <h2 className="max-w-[28ch] text-[1.65rem] sm:text-[2.1rem]">{title}</h2>
      {children}
    </section>
  )
}
