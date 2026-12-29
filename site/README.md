# The ChromeRAG website

Source of <https://pedapudibhargav.github.io/ChromeRAG/>: React and shadcn/ui components, rendered to static HTML at
build time. Every text, table and link is in the served HTML; JavaScript only adds the switches.

```bash
cd site
npm ci
npm run build      # writes dist/ and checks the finished HTML
npm run preview    # http://localhost:4173/ChromeRAG/
```

| Path | Content |
|---|---|
| `src/pages/` | one file per page |
| `src/routes.ts` | address, title, description and structured data of each page |
| `src/components/ui/` | shadcn/ui components (tabs and accordion changed so that closed panels stay in the HTML) |
| `src/data/` | written by the two Python scripts below; do not edit by hand |
| `examples/` | the forum thread we wrote for the home page, and the script shown on `/noisy-index/` |
| `scripts/prerender.mjs` | writes one HTML file per page, `sitemap.xml`, and copies the files from `docs/` that keep old addresses alive |
| `scripts/check-html.mjs` | stops the build on missing text, broken links inside the site, or anything loaded from another host |
| `scripts/og-image.mjs` | draws `public/og.png` with a local Chrome; run by hand |

## Numbers and example outputs

```bash
npm run data       # needs the chromerag package's dependencies in the active Python environment
```

- `scripts/build_examples.py` runs ChromeRAG from this checkout on the example pages. MarkItDown and Trafilatura run too
  if they are installed; otherwise their saved outputs stay. It stops if a sentence on the site no longer fits the output.
- `scripts/build_results.py` reads the saved files in `evaluations/` and stops if a recomputed value differs from the
  published one.

The version number on the site comes from `pyproject.toml`.

## Publishing

`.github/workflows/pages.yml` runs both scripts and the build on every push to `main` and publishes `dist/` to the
`gh-pages` branch. `package-lock.json` contains no registry addresses (see `.npmrc`), so it works with any npm registry.
