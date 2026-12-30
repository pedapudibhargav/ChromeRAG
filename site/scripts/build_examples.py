"""Run ChromeRAG on the example pages and save what the site shows (site/src/data/examples.json).

Inputs: site/examples/forum-thread.html (written by hand for the site) and examples/site/*.html.
Everything about ChromeRAG is computed here, from the code in this repository. The outputs of MarkItDown and
Trafilatura are computed too when those packages are installed; otherwise the saved copies are kept, with their
version numbers, so that the site can be built without them.

    PYTHONPATH=src python site/scripts/build_examples.py
"""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

from bs4 import BeautifulSoup

import chromerag
from chromerag import ChromeRAG, ContentPriority, PipelineConfig
from chromerag.blockfeatures import block_features, find_blocks
from chromerag.treestats import TreeStats

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "site" / "src" / "data" / "examples.json"
THREAD = ROOT / "site" / "examples" / "forum-thread.html"
THREAD_URL = "https://forum.example.com/viewtopic.php?t=2417"
PRESETS = ("precision", "balanced", "coverage")
DOC_PAGES = ("pricing", "configuration")
REPEATED = ROOT / "site" / "examples" / "find_repeated.py"

# The parts of the thread, in reading order: CSS selector, and what the part is.
# "post" parts are what people wrote (plus the title); everything else belongs to the site.
PARTS = (
    ("div.cookie-banner p", "Cookie notice"),
    ("div.cookie-banner button", "Cookie notice"),
    ("header a.logo", "Site menu"),
    ("header li", "Site menu"),
    ("ul.breadcrumbs li", "Breadcrumbs"),
    ("h1", "post"),
    ("div.action-bar", "Thread controls"),
    ("dl.postprofile dt", "Member details"),
    ("dl.postprofile dd", "Member details"),
    ("p.author", "Author and date"),
    ("div.content > p", "post"),
    ("div.content li", "post"),
    ("div.signature", "Signature"),
    ("ul.post-buttons li", "Post buttons"),
    ("div.sponsored p", "Advertisement"),
    ("div.related-topics h3", "Similar topics"),
    ("div.related-topics li", "Similar topics"),
    ("div.login-box p", "Log-in prompt"),
    ("footer p", "Footer"),
    ("footer li", "Footer"),
)


def norm(text: str) -> str:
    """Letters and digits only, lower case, single spaces."""
    return " ".join(re.findall(r"\w+", text.lower().replace("_", " ")))


def words(text: str) -> int:
    return len(text.split())


class Recorder(ChromeRAG):
    """ChromeRAG that also notes the score and the fate of every block the learned filter sees."""

    seen: list[dict]

    def _drop_by_classifier(self, soup, body, content_root, cfg):  # noqa: ANN001, ANN202
        stats = TreeStats(body)
        blocks = find_blocks(body, stats)
        features, _ = block_features(blocks, body, stats, content_root if hasattr(content_root, "name") else None)
        scores = self.lbc_model.first.predict_proba(features.astype("float64"))
        out = super()._drop_by_classifier(soup, body, content_root, cfg)
        self.seen = [
            {"text": norm(b.text), "score": round(float(p), 3), "kept": not b.tag.decomposed}
            for b, p in zip(blocks, scores, strict=True)
        ]
        return out


def extractor(preset: str, cls: type[ChromeRAG] = ChromeRAG) -> ChromeRAG:
    return cls(config=PipelineConfig.from_priority(ContentPriority(preset)))


def page_parts(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    kind_of = {id(tag): kind for selector, kind in PARTS for tag in soup.select(selector)}
    parts = []
    for tag in soup.body.find_all(True):
        if id(tag) not in kind_of:
            continue
        kind = kind_of[id(tag)]
        post = tag.find_parent("div", class_="post")
        parts.append(
            {
                "tag": tag.name,
                "kind": kind,
                "post": post["id"] if post else None,
                "text": " ".join(tag.get_text(" ", strip=True).split()),
            }
        )
    covered = sum(words(p["text"]) for p in parts)
    if covered != words(soup.body.get_text(" ", strip=True)):
        raise SystemExit("PARTS does not cover every word of the thread")
    return parts


def kept_flags(parts: list[dict], output: str) -> list[bool]:
    """Which parts are present in a tool's output, in reading order (repeated texts are matched one by one)."""
    text = norm(output)
    flags, pos = [], 0
    for part in parts:
        target = norm(part["text"])
        hit = re.compile(rf"(?<!\w){re.escape(target)}(?!\w)").search(text, pos)
        # A short text such as "Quote" must appear before the next long kept text, or it is a later copy.
        flags.append(hit is not None)
        if hit and len(target) >= 25:
            pos = hit.end()
    # Second pass for short texts: look only between the neighboring long kept texts.
    long_at: dict[int, tuple[int, int]] = {}
    pos = 0
    for i, part in enumerate(parts):
        target = norm(part["text"])
        if len(target) >= 25 and flags[i]:
            hit = re.compile(rf"(?<!\w){re.escape(target)}(?!\w)").search(text, pos)
            long_at[i] = hit.span()
            pos = hit.end()
    cursor = 0
    for i, part in enumerate(parts):
        if i in long_at:
            cursor = long_at[i][1]
            continue
        target = norm(part["text"])
        if len(target) >= 25:
            continue
        end = next((long_at[j][0] for j in range(i + 1, len(parts)) if j in long_at), len(text))
        hit = re.compile(rf"(?<!\w){re.escape(target)}(?!\w)").search(text, cursor, end)
        flags[i] = hit is not None
        if hit:
            cursor = hit.end()
    return flags


def tool_entry(name: str, version: str, settings: str, parts: list[dict], markdown: str) -> dict:
    body = re.sub(r"\A---\n.*?\n---\n+", "", markdown, flags=re.S)
    kept = kept_flags(parts, re.sub(r"\]\([^)]*\)", "] ", body))  # link targets are not page text
    post = [i for i, p in enumerate(parts) if p["kind"] == "post"]
    return {
        "name": name,
        "version": version,
        "settings": settings,
        "markdown": markdown.strip(),
        "kept": kept,
        "postWordsKept": sum(words(parts[i]["text"]) for i in post if kept[i]),
        "otherWordsKept": sum(words(p["text"]) for i, p in enumerate(parts) if kept[i] and p["kind"] != "post"),
    }


def baselines(html: str, parts: list[dict], saved: dict) -> dict:
    out = {}
    try:
        from markitdown import MarkItDown

        text = MarkItDown().convert(str(THREAD)).text_content
        out["markitdown"] = tool_entry(
            "MarkItDown", metadata.version("markitdown"), "default settings", parts, text.replace("\\_", "_")
        )
    except ImportError:
        out["markitdown"] = saved["markitdown"]
    try:
        import trafilatura

        text = trafilatura.extract(
            html, url=THREAD_URL, output_format="markdown", include_tables=True, include_comments=True
        )
        out["trafilatura"] = tool_entry(
            "Trafilatura", metadata.version("trafilatura"), "comments on", parts, text or ""
        )
    except ImportError:
        out["trafilatura"] = saved["trafilatura"]
    return out


def thread_scores(html: str, parts: list[dict]) -> list[dict]:
    """Score of each part from the balanced run, and whether each preset keeps it.

    A part without a score was removed by the rules before the model ran.
    """
    runs = {}
    for preset in PRESETS:
        rec = extractor(preset, Recorder)
        rec.extract(html, url=THREAD_URL)
        runs[preset] = copy.deepcopy(rec.seen)
    rows = []
    cursors = dict.fromkeys(PRESETS, 0)
    for part in parts:
        target = norm(part["text"])
        row: dict = {"score": None}
        for preset in PRESETS:
            seen = runs[preset]
            at = next((i for i in range(cursors[preset], len(seen)) if seen[i]["text"] == target), None)
            # Short repeated texts: only accept a match before the next long part.
            row[preset] = False
            if at is None:
                continue
            row[preset] = seen[at]["kept"]
            if preset == "balanced":
                row["score"] = seen[at]["score"]
            cursors[preset] = at + 1
        rows.append(row)
    return rows


def check_copy(parts: list[dict], tools: dict, noisy: dict) -> None:
    """Stop when an output no longer matches a sentence that is written by hand on the site."""
    posts = [i for i, p in enumerate(parts) if p["kind"] == "post"]
    first = [i for i in posts if parts[i]["post"] == "p101"]
    facts = {
        "ChromeRAG keeps all five posts": all(tools["chromerag"]["kept"][i] for i in posts),
        "MarkItDown keeps everything": all(tools["markitdown"]["kept"]),
        "Trafilatura keeps the first post and drops every reply": first
        == [i for i in posts if tools["trafilatura"]["kept"][i]],
        "Rules remove the cookie notice, the menu and the footer": all(
            p["score"] is None for p in parts if p["kind"] in {"Cookie notice", "Site menu", "Footer"}
        ),
        "The title is below the threshold and is kept": parts[posts[0]]["score"] < 0.5 and parts[posts[0]]["balanced"],
        "Five lines repeat on all four pages before cleaning, none after": noisy["before"]["output"].count("4 of 4") == 5
        and noisy["after"]["output"] == "",
    }
    wrong = [text for text, true in facts.items() if not true]
    if wrong:
        raise SystemExit("The site says this, but the output no longer shows it: " + "; ".join(wrong))


def find_repeated(rows: list[dict]) -> str:
    """Run the script printed on the site on these chunks and return what it prints."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "chunks.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        done = subprocess.run([sys.executable, str(REPEATED), str(path)], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def noisy_index(saved: dict | None) -> dict:
    """The four pages of examples/site, chunked from MarkItDown output and from ChromeRAG output."""
    sources = sorted((ROOT / "examples" / "site").glob("*.html"))
    after = []
    for source in sources:
        page = extractor("balanced").extract(source.read_text(encoding="utf-8"))
        after += [{"source": source.stem, "text": c.text} for c in page.chunks()]
    try:
        from markitdown import MarkItDown

        converter, before = MarkItDown(), []
        for source in sources:
            tokens = re.split(r"(?<=\s)", converter.convert(str(source)).text_content)
            before += [{"source": source.stem, "text": "".join(tokens[i : i + 200])} for i in range(0, len(tokens), 200)]
        plain = {"words": sum(words(r["text"]) for r in before), "output": find_repeated(before)}
    except ImportError:
        plain = saved["before"]
    return {
        "pages": [s.name for s in sources],
        "before": plain,
        "after": {"words": sum(words(r["text"]) for r in after), "output": find_repeated(after)},
    }


def main() -> None:
    saved = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"thread": {"tools": {}}}
    html = THREAD.read_text(encoding="utf-8")
    parts = page_parts(html)
    result = extractor("balanced").extract(html, url=THREAD_URL)
    tools = {
        **baselines(html, parts, saved["thread"]["tools"]),
        "chromerag": tool_entry("ChromeRAG", chromerag.__version__, "balanced preset, the default", parts, result.markdown),
    }
    scores = thread_scores(html, parts)
    for part, row in zip(parts, scores, strict=True):
        part.update(row)
    chunk_pages = [
        {
            "id": "forum-thread",
            "title": "Forum thread",
            "source": "site/examples/forum-thread.html",
            "chunks": [c.to_dict() for c in result.chunks()],
        }
    ]
    for name in DOC_PAGES:
        source = ROOT / "examples" / "site" / f"{name}.html"
        url = json.loads(source.with_suffix(".meta.json").read_text(encoding="utf-8"))["url"]
        page = extractor("balanced").extract(source.read_text(encoding="utf-8"), url=url)
        chunk_pages.append(
            {
                "id": name,
                "title": page.front_matter["title"],
                "source": f"examples/site/{name}.html",
                "chunks": [c.to_dict() for c in page.chunks()],
            }
        )
    data = {
        "made_by": "site/scripts/build_examples.py",
        "chromerag_version": chromerag.__version__,
        "thread": {
            "source": "site/examples/forum-thread.html",
            "url": THREAD_URL,
            "words": sum(words(p["text"]) for p in parts),
            "postWords": sum(words(p["text"]) for p in parts if p["kind"] == "post"),
            "thresholds": {p: PipelineConfig.from_priority(ContentPriority(p)).lbc_threshold for p in PRESETS},
            "parts": parts,
            "tools": tools,
        },
        "chunks": chunk_pages,
        "noisyIndex": noisy_index(saved.get("noisyIndex")),
    }
    check_copy(parts, tools, data["noisyIndex"])
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} with ChromeRAG {chromerag.__version__}")


if __name__ == "__main__":
    main()
