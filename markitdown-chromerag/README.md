# markitdown-chromerag

A [MarkItDown](https://github.com/microsoft/markitdown) plugin that converts HTML with
[ChromeRAG](https://github.com/pedapudibhargav/ChromeRAG): you get the page's **main content** as Markdown, without
most of the navigation menus, footers, cookie banners and share strips that MarkItDown's built-in HTML converter keeps.

```bash
pip install markitdown-chromerag
```

```python
from markitdown import MarkItDown

md = MarkItDown(enable_plugins=True)      # plugins are off by default in MarkItDown
result = md.convert("page.html")
print(result.title)
print(result.markdown)                    # main content only
```

Command line:

```bash
markitdown --use-plugins page.html
```

## Options

Pass them to `MarkItDown(enable_plugins=True, ...)`:

| Option | Default | Meaning |
|---|---|---|
| `chromerag_priority` | `"balanced"` | `"precision"` strips more, `"coverage"` keeps more |
| `chromerag_front_matter` | `False` | keep ChromeRAG's YAML front matter (url, title, description, type) at the top |

## How it fits into MarkItDown

The converter accepts the same inputs as MarkItDown's `HtmlConverter` (`.html`, `.htm`, `text/html`,
`application/xhtml`) and registers at priority 9.0, so it runs after MarkItDown's site-specific converters
(Wikipedia, Bing search results, RSS, Office formats) and before the generic HTML and plain-text converters.
Office documents that MarkItDown converts through HTML internally (for example `.docx`) are not affected.
If ChromeRAG finds no main content on a page (for example an unrendered JavaScript shell), MarkItDown falls back to
its own HTML converter.

ChromeRAG runs on CPU with NumPy only: no GPU, no model download, no network access.

The method is described in [SoftwareX 37 (2027) 103360](https://doi.org/10.1016/j.softx.2026.103360).

## License

MIT. Source and issues: https://github.com/pedapudibhargav/ChromeRAG (folder `markitdown-chromerag/`).
