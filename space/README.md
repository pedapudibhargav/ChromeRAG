---
title: ChromeRAG HTML to Markdown
emoji: 🧹
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
pinned: false
license: mit
short_description: "Web pages to clean Markdown: before and after"
tags:
  - rag
  - html-to-markdown
  - boilerplate-removal
  - web-scraping
---

# ChromeRAG: before and after

Two example pages, a forum thread and a pricing page, before and after
[ChromeRAG](https://github.com/pedapudibhargav/ChromeRAG) 0.1.10. The left side shows all visible text on the page, with
the lines ChromeRAG removed struck through. The right side shows the Markdown it returns. We wrote both pages for this
demo; the companies, people and posts are invented.

ChromeRAG is a Python library (`pip install chromerag`), not a Chrome extension. It removes most navigation, footers,
cookie banners and other site chrome and aims to keep the main content. It runs on CPU and needs no API key and no model
download.

- Paper: [SoftwareX 37 (2027) 103360](https://doi.org/10.1016/j.softx.2026.103360)
- Documentation: https://pedapudibhargav.github.io/ChromeRAG/
- Source of this demo: [`space/`](https://github.com/pedapudibhargav/ChromeRAG/tree/main/space)

## Try your own HTML

This page is static, so it cannot process your input. The same script runs a small local page where you can paste HTML
(Python 3.12 or newer for the pinned versions):

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:7860. It accepts pasted HTML only and never fetches a URL.

`python app.py --build` writes `index.html` again from the files in `examples/`.
