"""ChromeRAG demo for Hugging Face Spaces (Gradio, CPU only).

Paste a URL or HTML and compare the Markdown from ChromeRAG, Trafilatura and MarkItDown side by side,
with token counts. Run locally with ``pip install -r requirements.txt && python app.py``.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chromerag import ChromeRAG, ContentPriority, PipelineConfig
from chromerag import __version__ as CHROMERAG_VERSION
from chromerag.fetch import FetchError, fetch_html

HERE = Path(__file__).resolve().parent
MAX_HTML_BYTES = 5_000_000
EXAMPLE_HTML = (HERE / "examples" / "pricing.html").read_text(encoding="utf-8")
EXAMPLE_URLS = [
    "https://docs.readthedocs.com/platform/latest/tutorial/index.html",
    "https://developer.mozilla.org/en-US/docs/Web/API/WebSocket",
    "https://docs.python.org/3/library/json.html",
]
TOOLS = ("ChromeRAG", "Trafilatura", "MarkItDown")


def _token_counter() -> tuple[Any, str]:
    """cl100k_base tokens when tiktoken can load its vocabulary; otherwise characters / 4."""
    try:
        import tiktoken

        encoding = tiktoken.get_encoding("cl100k_base")
        return (lambda text: len(encoding.encode(text, disallowed_special=()))), "tokens (cl100k_base)"
    except Exception:
        return (lambda text: max(0, len(text) // 4)), "tokens (estimated: characters / 4)"


COUNT_TOKENS, TOKEN_LABEL = _token_counter()


@dataclass
class Output:
    tool: str
    markdown: str
    tokens: int
    error: str | None = None


def run_chromerag(html: str, url: str | None, priority: str) -> str:
    return ChromeRAG(config=PipelineConfig.from_priority(priority)).extract(html, url=url).markdown


def run_trafilatura(html: str, url: str | None) -> str:
    import trafilatura

    # The settings used in ChromeRAG's evaluation (poc/baselines.py).
    out = trafilatura.extract(
        html, url=url, include_tables=True, include_comments=False, include_links=False, output_format="markdown"
    )
    return out or ""


def run_markitdown(html: str, url: str | None) -> str:
    from markitdown import MarkItDown, StreamInfo

    stream = io.BytesIO(html.encode("utf-8"))
    return MarkItDown().convert_stream(stream, stream_info=StreamInfo(extension=".html", charset="utf-8", url=url)).markdown


def compare(url: str = "", html: str = "", priority: str = ContentPriority.BALANCED.value) -> tuple[list[Output], str]:
    """Return one Output per tool and a status line. Pasted HTML wins over the URL when both are given."""
    url = (url or "").strip()
    html = html or ""
    if not html.strip():
        if not url:
            return [], "Paste HTML or enter a URL."
        try:
            page = fetch_html(url, max_bytes=MAX_HTML_BYTES)
        except FetchError as exc:
            return [], f"Could not fetch the page: {exc}"
        html, url = page.html, page.final_url
    elif len(html.encode("utf-8")) > MAX_HTML_BYTES:
        return [], f"HTML larger than {MAX_HTML_BYTES:,} bytes."
    runners = {
        "ChromeRAG": lambda: run_chromerag(html, url or None, priority),
        "Trafilatura": lambda: run_trafilatura(html, url or None),
        "MarkItDown": lambda: run_markitdown(html, url or None),
    }
    outputs = []
    for tool in TOOLS:
        try:
            markdown = runners[tool]()
            outputs.append(Output(tool, markdown, COUNT_TOKENS(markdown)))
        except Exception as exc:  # show the failure in that tool's panel; the others still run
            outputs.append(Output(tool, "", 0, error=f"{type(exc).__name__}: {exc}"))
    html_tokens = COUNT_TOKENS(html)
    status = f"Input HTML: {html_tokens:,} {TOKEN_LABEL}. " + " · ".join(
        f"{o.tool}: {o.tokens:,}" if o.error is None else f"{o.tool}: failed" for o in outputs
    )
    return outputs, status


def _ui_compare(url: str, html: str, priority: str) -> tuple[str, ...]:
    outputs, status = compare(url, html, priority)
    if not outputs:
        return (status, "", "", "")
    panels = [o.markdown if o.error is None else f"[{o.error}]" for o in outputs]
    return (status, *panels)


def build_demo() -> Any:
    import gradio as gr

    with gr.Blocks(title="ChromeRAG: HTML to RAG-ready Markdown") as demo:
        gr.Markdown(
            f"# ChromeRAG {CHROMERAG_VERSION}: HTML to RAG-ready Markdown\n"
            "Compare the Markdown that **ChromeRAG**, **Trafilatura** and **MarkItDown** produce from the same page. "
            "ChromeRAG removes most navigation, footers, cookie banners and other site chrome and aims to keep the main content. "
            "It is a Python library (`pip install chromerag`), not a Chrome extension. "
            "JavaScript is not run: pages that render in the browser may come back empty. "
            "[GitHub](https://github.com/pedapudibhargav/ChromeRAG) · "
            "[Using ChromeRAG? Tell us](https://github.com/pedapudibhargav/ChromeRAG/issues/new?template=using-chromerag.yml)"
        )
        with gr.Row():
            url = gr.Textbox(label="Page URL", placeholder="https://...", scale=3)
            priority = gr.Radio(
                [p.value for p in ContentPriority], value=ContentPriority.BALANCED.value, label="ChromeRAG priority"
            )
        html = gr.Textbox(label="…or paste HTML (used instead of the URL when filled)", lines=6, max_lines=12)
        run = gr.Button("Compare", variant="primary")
        status = gr.Markdown()
        with gr.Row():
            panels = [gr.Textbox(label=tool, lines=28, max_lines=28) for tool in TOOLS]
        gr.Examples(examples=[[u, "", "balanced"] for u in EXAMPLE_URLS], inputs=[url, html, priority],
                    label="Public pages")
        gr.Examples(examples=[["", EXAMPLE_HTML, "balanced"]], inputs=[url, html, priority],
                    label="Synthetic docs page (from the repository's examples/site)")
        run.click(_ui_compare, inputs=[url, html, priority], outputs=[status, *panels])
        gr.Markdown(
            "Token counts use OpenAI's cl100k_base tokenizer when available. Trafilatura runs with tables on, comments "
            "and links off, as in ChromeRAG's evaluation. Pages are fetched from public hosts only and are not stored."
        )
    return demo


if __name__ == "__main__":
    build_demo().queue(max_size=16).launch()
