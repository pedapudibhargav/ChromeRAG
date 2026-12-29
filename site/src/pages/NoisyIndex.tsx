import { Code } from "@/components/Code"
import { PageHead, Section } from "@/components/Layout"
import { noisyIndex } from "@/data/examples.json"
import { at, source } from "@/lib/site"
import script from "../../examples/find_repeated.py?raw"

export default function NoisyIndex() {
  return (
    <>
      <PageHead title="Why your search returns cookie banners and footers">
        <p>
          If every page of a site is stored with its menu, cookie notice and footer, the same text sits in many chunks. A
          question about privacy or contact details can then match the footer of any page.
        </p>
        <p>First find out how much of your index is repeated text. The check below works with any extractor.</p>
      </PageHead>

      <Section title="Find the repeated text">
        <div className="mt-5 grid gap-x-14 gap-y-6 lg:grid-cols-[1fr_1.9fr]">
          <div className="space-y-4">
            <p>
              Export your chunks as one JSON object per line, with the page they came from. This script lists every line that
              appears on at least three pages and on a quarter of all pages. It needs only Python.
            </p>
            <p>
              Read the list before you act on it. A license notice in a code sample repeats for a good reason. A cookie notice
              does not.
            </p>
          </div>
          <Code label="find_repeated.py" text={script.trimEnd()} />
        </div>
      </Section>

      <Section title="What it prints on four example pages">
        <p className="prose-copy mt-5">
          The repository contains <a href={source("examples/README.md")}>four small pages</a> of an invented documentation
          site. We converted them twice and ran the script on both sets of chunks.
        </p>
        <div className="mt-6 grid gap-8 lg:grid-cols-[1.6fr_1fr]">
          <div className="min-w-0">
            <h3 className="mb-2 text-lg">Whole pages converted with MarkItDown</h3>
            <Code label={`${noisyIndex.before.words} words in the chunks`} text={noisyIndex.before.output} wrap copy={false} />
          </div>
          <div className="min-w-0">
            <h3 className="mb-2 text-lg">The same pages through ChromeRAG</h3>
            <Code label={`${noisyIndex.after.words} words in the chunks`} text={noisyIndex.after.output || "(no repeated lines)"} wrap copy={false} />
          </div>
        </div>
        <p className="prose-copy mt-5">
          These pages are simple and were written for a demonstration. Expect some repeated text to stay on real sites.
        </p>
      </Section>

      <Section title="Three ways to fix it, the easiest first">
        <ol className="mt-6 max-w-[52rem] space-y-8">
          <li>
            <h3 className="text-xl">Select the main element yourself</h3>
            <p className="mt-2">
              If all your pages come from one site, look at its HTML. Often the content sits in one element such as{" "}
              <code>main</code> or <code>article</code>. Taking only that element is fast, exact and needs no new tool.
            </p>
          </li>
          <li>
            <h3 className="text-xl">Put an extractor before the splitter</h3>
            <p className="mt-2">
              For pages from many sites, use a tool that finds the main text: Trafilatura for news and articles, ChromeRAG for
              forum threads, and either of them or rs-trafilatura for the rest.{" "}
              <a className="link" href={at("compare/")}>
                The comparison shows why.
              </a>
            </p>
            <Code
              className="mt-4"
              label="Terminal"
              text={`pip install chromerag
chromerag batch saved-pages/ -o clean/`}
            />
          </li>
          <li>
            <h3 className="text-xl">Drop the repeated lines after the fact</h3>
            <p className="mt-2">
              If you cannot process the pages again, use the list from the script as a filter: remove those lines from each
              chunk, delete chunks that become empty, and embed the changed ones again.
            </p>
          </li>
        </ol>
      </Section>

      <Section title="Check that you lost nothing">
        <div className="prose-copy mt-5">
          <p>
            Every cleaning step can remove real content. Take twenty pages you know, write one question for each that the page
            answers, and check that the sentence with the answer is still in the cleaned text. Do this for tables and code as
            well.
          </p>
          <p>
            Then run the script again and compare search results before and after. In our own test a smaller index did not
            measurably change the answers. <a href={at("rag-answers/")}>That test and its limits</a>
          </p>
        </div>
      </Section>
    </>
  )
}
