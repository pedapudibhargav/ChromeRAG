# The ChromeRAG website

Source of <https://pedapudibhargav.github.io/ChromeRAG/>: React and shadcn/ui components, rendered to static HTML at
build time. Every text, table and link is in the served HTML; JavaScript only adds the switches.

```bash
cd site
npm ci --ignore-scripts
npm run build        # checks the version, writes dist/ and checks the finished HTML
npm run build:draft  # the same, but a wrong version only prints a warning; for local previews
npm run preview      # http://localhost:4173/ChromeRAG/
```

| Path | Content |
|---|---|
| `src/pages/` | one file per page |
| `src/routes.ts` | address, title, description and structured data of each page |
| `src/components/ui/` | shadcn/ui components (tabs and accordion changed so that closed panels stay in the HTML) |
| `src/data/` | written by the two Python scripts below; do not edit by hand |
| `examples/` | the forum thread we wrote for the home page, and the script shown on `/noisy-index/` |
| `scripts/check-version.mjs` | stops the build when the site, `pyproject.toml` and the example outputs name different versions |
| `scripts/prerender.mjs` | writes one HTML file per page, `404.html`, `sitemap.xml`, and copies the files from `docs/` that keep old addresses alive |
| `scripts/check-html.mjs` | stops the build on missing text, broken links inside the site, or anything loaded from another host |
| `scripts/licenses.mjs` | writes `licenses.txt`: the licenses of the fonts and of the packages in the page code |
| `scripts/og-image.mjs` | draws `public/og.png` with a local Chrome; run by hand |

## Numbers and example outputs

```bash
npm run data       # needs the chromerag package's dependencies in the active Python environment
```

- `scripts/build_examples.py` runs ChromeRAG from this checkout on the example pages. MarkItDown and Trafilatura run too
  if they are installed; otherwise their saved outputs stay. It stops if a sentence on the site no longer fits the output.
- `scripts/build_results.py` reads the saved files in `evaluations/` and stops if a recomputed value differs from the
  published one.

## Version

The pages describe one release: `version` in `site/package.json`. The build stops unless `pyproject.toml` and
`src/data/examples.json` name the same version. For a new release, set the version in both files, run `npm run data`,
read the pages for sentences that no longer hold, and commit.

## Publishing

`.github/workflows/pages.yml` runs both scripts and the build on every push to `main` and on pull requests,
without publishing. To publish, release the version on PyPI, then start the workflow by hand on `main` (Actions, pages,
Run workflow). It stops if the version is not on PyPI, and otherwise puts `dist/` on the `gh-pages` branch.

`package-lock.json` contains no registry addresses (see `.npmrc`), so it works with any npm registry.

## Known advisory

`npm audit` may report `picomatch` 4.0.7 (CVE-2026-138148). On 2026-12-28 no fixed version was available. Only the build
tools (Vite) use it, on file names from this folder. It is not part of the published pages. Update it when a fix exists.
