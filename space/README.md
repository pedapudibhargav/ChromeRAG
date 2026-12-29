---
title: ChromeRAG HTML to Markdown
emoji: 🧹
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 5.49.1
python_version: "3.12"
app_file: app.py
pinned: false
license: mit
short_description: Clean HTML to RAG-ready Markdown, compared side by side
tags:
  - rag
  - html-to-markdown
  - boilerplate-removal
  - web-scraping
---

# ChromeRAG demo

Paste a URL or HTML and compare the Markdown from [ChromeRAG](https://github.com/pedapudibhargav/ChromeRAG),
Trafilatura and MarkItDown side by side, with token counts. Runs on CPU.

ChromeRAG turns web pages into clean, RAG-ready Markdown: it removes most navigation, footers, cookie banners and
other site chrome and aims to keep the main content. It is a Python library (`pip install chromerag`), not a Chrome extension.

Source: [`space/` in the ChromeRAG repository](https://github.com/pedapudibhargav/ChromeRAG/tree/main/space).
