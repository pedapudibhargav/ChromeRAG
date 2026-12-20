"""Identifiers with underscores survive unescaped in code blocks and inline code.

Regression guard for the failure reported to local-deep-research (issue #7538): an extractor that escapes
Markdown characters inside ``<pre>``/``<code>`` turns ``def hello_world_function`` into
``def hello\\_world\\_function``, which breaks code in RAG answers.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from chromerag import ChromeRAG, ContentPriority, PipelineConfig

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "code" / "underscores.html"

HIGHLIGHTED = """<html><body><main><article><h1>Highlighted code</h1>
<p>Sphinx and Pygments wrap every token in a span, which is where escaping bugs usually appear.</p>
<div class="highlight"><pre><span></span><span class="k">def</span> <span class="nf">hello_world_function</span><span
class="p">(</span><span class="n">user_name</span><span class="p">):</span>
    <span class="k">return</span> <span class="n">user_name</span>
</pre></div>
<p>Inline: <code class="docutils literal"><span class="pre">snake_case_name</span></code> is documented above.</p>
</article></main></body></html>"""


@pytest.mark.parametrize("priority", list(ContentPriority))
def test_code_identifiers_keep_underscores(priority: ContentPriority) -> None:
    md = ChromeRAG(config=PipelineConfig.from_priority(priority)).extract(
        FIXTURE.read_text(encoding="utf-8"), url="https://example.com/tutorial/functions"
    ).markdown
    assert "\\_" not in md
    assert "def hello_world_function(user_name: str) -> str:" in md
    assert '__all__ = ["hello_world_function"]' in md
    assert "`hello_world_function`" in md and "`MAX_RETRY_COUNT`" in md
    # the blank line inside the first code block is kept
    assert "    return greeting_text\n\n__all__" in md
    if priority is ContentPriority.PRECISION:
        return  # precision may drop the short second block; underscores are checked above
    assert "def retry_with_backoff(max_attempts=MAX_RETRY_COUNT):" in md
    assert '`__name__ == "__main__"`' in md and "`**kwargs`" in md


def test_highlighted_code_keeps_underscores() -> None:
    md = ChromeRAG().extract(HIGHLIGHTED).markdown
    assert "\\_" not in md
    assert "def hello_world_function(user_name):" in md
    assert "`snake_case_name`" in md
