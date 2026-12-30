"""ChromeRAG before/after demo.

    python app.py            # local page at http://127.0.0.1:7860 where you can paste HTML
    python app.py --build    # write index.html, the static page shown in the Hugging Face Space

Only pasted HTML is accepted. The demo never fetches a URL, so it cannot be used to reach other hosts.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from dataclasses import dataclass
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from bs4 import BeautifulSoup, NavigableString

from chromerag import ChromeRAG, __version__

HERE = Path(__file__).resolve().parent
EXAMPLES = (  # title, file, note
    (
        "Forum thread",
        "forum.html",
        "All five posts stay. The result is not perfect: the sponsored line and two Quote buttons are still there.",
    ),
    ("Pricing page", "pricing.html", "The price table stays a table."),
)
MAX_BODY_BYTES = 3_000_000
# Nothing on the page may run scripts or load anything from another host.
CSP = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'"

_NOT_VISIBLE = ("head", "script", "style", "noscript", "template", "svg")
_INLINE = frozenset(
    "a abbr b bdi bdo button cite code data dfn em i img input kbd label mark q s samp small span strong sub sup "
    "td th time u var".split()
)

CSS = """
:root { color-scheme: light dark; --line: #8886; --soft: #8881; --gone: #b3261e; --link: #0b57d0; }
@media (prefers-color-scheme: dark) { :root { --gone: #ff9c94; --link: #a8c7fa; } }
* { box-sizing: border-box; }
body { margin: 0 auto; max-width: 1200px; padding: 24px 16px; font: 16px/1.5 system-ui, sans-serif; }
a { color: var(--link); }
h1 { font-size: 26px; margin: 0 0 8px; }
h2 { font-size: 20px; margin: 32px 0 4px; }
h3 { font-size: 15px; margin: 0; padding: 8px 12px; border-bottom: 1px solid var(--line); }
.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }
.panel { border: 1px solid var(--line); border-radius: 8px; min-width: 0; }
pre { margin: 0; padding: 12px; font: 13px/1.55 ui-monospace, Menlo, Consolas, monospace; white-space: pre-wrap;
  overflow-wrap: anywhere; }
del { color: var(--gone); }
label { display: block; margin: 16px 0 4px; }
textarea { width: 100%; font: 13px/1.5 ui-monospace, Menlo, Consolas, monospace; padding: 8px; }
button { font: inherit; padding: 6px 16px; margin-top: 8px; }
.error { color: var(--gone); }
footer { margin-top: 32px; padding-top: 12px; border-top: 1px solid var(--line); font-size: 14px; }
@media (max-width: 760px) { .pair { grid-template-columns: 1fr; } }
"""


@dataclass(frozen=True)
class Comparison:
    before: list[tuple[str, bool]]  # (visible line, still in the Markdown)
    markdown: str
    warnings: list[str]

    @property
    def words_before(self) -> int:
        return sum(len(line.split()) for line, _ in self.before)

    @property
    def words_removed(self) -> int:
        return sum(len(line.split()) for line, kept in self.before if not kept)


def visible_lines(html: str) -> list[str]:
    """The text a reader sees on the whole page, one line per block element or table row."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(_NOT_VISIBLE):
        tag.decompose()
    # Line breaks in the source are only spaces to a reader; line breaks come from block elements.
    for text in soup.find_all(string=True):
        if type(text) is NavigableString:  # not a comment or doctype; get_text() skips those
            text.replace_with(re.sub(r"\s+", " ", text))
    for tag in soup.find_all(True):
        separator = " " if tag.name in _INLINE else "\n"
        if tag.name not in _INLINE or tag.name in ("td", "th"):
            tag.insert_before(separator)
            tag.insert_after(separator)
    lines = (" ".join(line.split()) for line in soup.get_text().split("\n"))
    return [line for line in lines if line]


def _words(text: str) -> str:
    return " " + " ".join(re.findall(r"\w+", text.lower())) + " "


def mark_kept(lines: list[str], markdown: str) -> list[tuple[str, bool]]:
    """Say for each visible line whether the Markdown still has it.

    Lines of four or more words are looked up anywhere in the Markdown. Shorter lines ("Quote", "Search") must be a
    whole Markdown line or cell, and each one there accounts for one line on the page.
    """
    body = re.sub(r"\A---\n.*?\n---\n", "", markdown, flags=re.S)
    everything = _words(body)
    whole: Counter[str] = Counter()
    for line in body.splitlines():
        line = re.sub(r"^\s*\d+\.\s", "", line)  # list numbers are not on the page as text
        whole.update({_words(part) for part in (line, *re.split(r"\*\*:|\|", line))})
    marked = []
    for line in lines:
        words = _words(line)
        if len(words.split()) >= 4:
            kept = words in everything
        else:
            kept = whole[words] > 0
            whole[words] -= 1
        marked.append((line, kept))
    return marked


def compare(html: str) -> Comparison:
    result = ChromeRAG().extract(html)
    return Comparison(
        before=mark_kept(visible_lines(html), result.markdown),
        markdown=result.markdown.strip(),
        warnings=list(result.warnings),
    )


def render_comparison(title: str, comparison: Comparison, note: str = "") -> str:
    before = "\n".join(escape(line) if kept else f"<del>{escape(line)}</del>" for line, kept in comparison.before)
    warnings = "".join(f'<p class="error">{escape(w)}</p>' for w in comparison.warnings)
    return f"""<section>
<h2>{escape(title)}</h2>
<p>{comparison.words_before:,} visible words on the page. ChromeRAG removed {comparison.words_removed:,} of them.
{escape(note)}</p>
{warnings}<div class="pair">
<div class="panel"><h3>Before: all visible text (removed lines struck through)</h3><pre>{before}</pre></div>
<div class="panel"><h3>After: Markdown from ChromeRAG</h3><pre>{escape(comparison.markdown)}</pre></div>
</div>
</section>
"""


def render_page(body: str, *, form: bool = False, pasted: str = "") -> str:
    paste_form = f"""<form method="post" action="/">
<label for="html">Paste the HTML source of a page</label>
<textarea id="html" name="html" rows="8" required>{escape(pasted)}</textarea>
<button type="submit">Clean this HTML</button>
</form>
"""
    try_it = (
        ""
        if form
        else "<p>This page is static. To paste your own HTML, run <code>app.py</code> from the Files tab on your computer.</p>\n"
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<title>ChromeRAG {__version__}: before and after</title>
<style>{CSS}</style>
</head>
<body>
<h1>ChromeRAG {__version__}: HTML to clean Markdown</h1>
<p>ChromeRAG is a Python library that turns web pages into Markdown and chunks for RAG. It removes most navigation,
footers, cookie banners and other site chrome and aims to keep the main content. It runs on CPU and needs no API key and
no model download.</p>
<pre class="panel">pip install chromerag</pre>
{try_it}{paste_form if form else ""}{body}<footer>
<p>We wrote both example pages for this demo; the companies, people and posts are invented. The removed lines are found by
comparing words, so a mark can be wrong now and then.</p>
<p><a href="https://github.com/pedapudibhargav/ChromeRAG" target="_blank" rel="noopener">GitHub</a> ·
<a href="https://pedapudibhargav.github.io/ChromeRAG/" target="_blank" rel="noopener">Documentation</a> ·
<a href="https://doi.org/10.1016/j.softx.2026.103360" target="_blank" rel="noopener">Paper: SoftwareX 37 (2027) 103360</a></p>
</footer>
</body>
</html>
"""


def render_examples() -> str:
    return "".join(
        render_comparison(title, compare((HERE / "examples" / name).read_text(encoding="utf-8")), note)
        for title, name, note in EXAMPLES
    )


def answer_form(body: bytes) -> tuple[int, str]:
    """HTTP status and page for one submitted form."""
    if len(body) > MAX_BODY_BYTES:
        return 413, render_page('<p class="error">That page is too large for this demo.</p>\n', form=True)
    try:
        html = parse_qs(body.decode("utf-8", "replace"), max_num_fields=4).get("html", [""])[0]
    except ValueError:
        html = ""
    if not html.strip():
        return 400, render_page('<p class="error">Paste some HTML first.</p>\n', form=True)
    return 200, render_page(render_comparison("Your page", compare(html)), form=True, pasted=html)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _send(self, status: int, page: str) -> None:
        data = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path != "/":
            self.send_error(404)
            return
        self._send(200, render_page(render_examples(), form=True))

    def do_POST(self) -> None:
        length = self.headers.get("Content-Length", "")
        if not length.isdigit():
            self.send_error(411)
            return
        # Read at most one byte over the limit; answer_form reports the size error.
        self._send(*answer_form(self.rfile.read(min(int(length), MAX_BODY_BYTES + 1))))


def main() -> None:
    parser = argparse.ArgumentParser(description="ChromeRAG before/after demo (pasted HTML only)")
    parser.add_argument("--build", action="store_true", help="write index.html and exit")
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()
    if args.build:
        (HERE / "index.html").write_text(render_page(render_examples()), encoding="utf-8")
        print(f"wrote {HERE / 'index.html'} with chromerag {__version__}")
        return
    print(f"http://127.0.0.1:{args.port}")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
