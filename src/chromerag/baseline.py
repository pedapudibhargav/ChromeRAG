"""``chromerag baseline``: run ChromeRAG over a folder of saved pages and write predictions in the
format a content-extraction benchmark expects, so ChromeRAG can be added as a baseline.

Formats
  wcxb                          WCXB split folder (``html/*.html.gz`` + ``ground-truth/*.json``)
                                → one JSON ``{file_id: text}``, the file ``data/wcxb/evaluate.py --results`` reads.
  article-extraction-benchmark  ScrapingHub article-extraction-benchmark (``html/*.html(.gz)``)
                                → one JSON ``{id: {"articleBody": plain_text}}``.
  files                         one ``<stem>.md`` (or ``<stem>.txt`` with ``--plain``) per input page, for
                                CleanEval-style or custom harnesses.

Front matter (the YAML block ChromeRAG writes from JSON-LD) is removed by default for the two benchmark
formats: the paper's WCXB figure (balanced F1 0.884) is scored with it removed. Pages are processed in
sorted order and the output does not depend on ``--workers``. A run manifest (version, options, page
count, errors, timestamp) is written next to the output. Standard library only.
"""

from __future__ import annotations

import argparse
import gzip
import json
import platform
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from chromerag import __version__
from chromerag.chunking import _strip_front_matter
from chromerag.config import ContentPriority, PipelineConfig
from chromerag.extractor import ChromeRAG
from chromerag.textio import decode_html

FORMATS = ("wcxb", "article-extraction-benchmark", "files")
BENCHMARK_FORMATS = frozenset({"wcxb", "article-extraction-benchmark"})
HTML_SUFFIXES = (".html.gz", ".htm.gz", ".html", ".htm")
PAPER_DOI = "10.1016/j.softx.2026.103360"
SOFTWARE_DOI_ALL_VERSIONS = "10.5281/zenodo.22970289"


@dataclass(frozen=True)
class InputPage:
    page_id: str
    path: Path
    url: str | None


# --------------------------------------------------------------------------- Markdown → plain text

_FENCE = re.compile(r"^\s*(```|~~~)")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
_HRULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)(\s+#+)?\s*$")
_QUOTE = re.compile(r"^\s{0,3}(>\s?)+")
_LIST = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
_STRONG = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_EM = re.compile(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])")
_STRIKE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
_CODE = re.compile(r"`([^`]*)`")


def _inline_to_text(line: str) -> str:
    line = _IMAGE.sub(r"\1", line)
    line = _LINK.sub(r"\1", line)
    line = _AUTOLINK.sub(r"\1", line)
    line = _CODE.sub(r"\1", line)
    line = _STRONG.sub(r"\1", line)
    line = _EM.sub(r"\1", line)
    return _STRIKE.sub(r"\1", line)


def markdown_to_text(markdown: str) -> str:
    """Strip ChromeRAG's Markdown syntax and keep the words.

    Rules: code fences are dropped and their lines kept verbatim; heading ``#`` marks, blockquote ``>``
    marks, list bullets and numbers, horizontal rules and table separator rows are removed; table rows
    become their cells joined by a tab (``\\|`` unescaped); images keep their alt text and links their
    text; ``**bold**``, ``*italic*``, ``~~strike~~`` and inline code lose their markers. Underscores are
    never treated as emphasis (ChromeRAG does not emit them), so ``snake_case`` survives. Runs of blank
    lines collapse to one. Front matter is not touched here (see ``--strip-front-matter``).
    """
    out: list[str] = []
    in_code = False
    for raw in markdown.splitlines():
        if _FENCE.match(raw):
            in_code = not in_code
            continue
        if in_code:
            out.append(raw)
            continue
        line = _QUOTE.sub("", raw)
        if _TABLE_SEP.match(line) and "|" in line:
            continue
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|") and len(stripped) > 1:
            cells = re.split(r"(?<!\\)\|", stripped[1:-1])
            out.append("\t".join(_inline_to_text(c.strip().replace("\\|", "|")) for c in cells))
            continue
        if _HRULE.match(line):
            out.append("")
            continue
        heading = _HEADING.match(line)
        if heading:
            line = heading.group(1)
        line = _LIST.sub("", line)
        out.append(_inline_to_text(line).rstrip())
    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + ("\n" if text.strip() else "")


# --------------------------------------------------------------------------- input discovery


def _page_id(path: Path) -> str:
    name = path.name
    for suffix in HTML_SUFFIXES:
        if name.lower().endswith(suffix):
            return name[: -len(suffix)]
    return path.stem


def _url_lookup(root: Path) -> dict[str, str]:
    """URLs from the benchmark's own files, when present: WCXB ``ground-truth/<id>.json`` ("url"),
    article-extraction-benchmark ``ground-truth.json`` ({id: {"url": ...}}) and ChromeRAG fixture
    ``<id>.meta.json`` files next to the HTML. Only the URL is read, never the reference text."""
    urls: dict[str, str] = {}
    gt_dir = root / "ground-truth"
    if gt_dir.is_dir():
        for gt in sorted(gt_dir.glob("*.json")):
            try:
                url = json.loads(gt.read_text(encoding="utf-8")).get("url")
            except (OSError, ValueError, AttributeError):
                continue
            if isinstance(url, str) and url:
                urls[gt.stem] = url
    gt_file = root / "ground-truth.json"
    if gt_file.is_file():
        try:
            data = json.loads(gt_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if isinstance(data, dict):
            for pid, row in data.items():
                if isinstance(row, dict) and isinstance(row.get("url"), str):
                    urls.setdefault(str(pid), row["url"])
    return urls


def discover_pages(input_dir: Path) -> list[InputPage]:
    """HTML pages under ``input_dir/html/`` (or ``input_dir`` itself), sorted by id."""
    html_dir = input_dir / "html" if (input_dir / "html").is_dir() else input_dir
    urls = _url_lookup(input_dir)
    found: dict[str, Path] = {}
    for path in sorted(html_dir.iterdir()):
        if not path.is_file() or not path.name.lower().endswith(HTML_SUFFIXES):
            continue
        pid = _page_id(path)
        if pid in found:
            raise ValueError(f"two input files share the id {pid!r}: {found[pid].name}, {path.name}")
        found[pid] = path
    pages = []
    for pid in sorted(found):
        url = urls.get(pid)
        meta = html_dir / f"{pid}.meta.json"
        if url is None and meta.is_file():
            try:
                url = json.loads(meta.read_text(encoding="utf-8")).get("url")
            except (OSError, ValueError, AttributeError):
                url = None
        pages.append(InputPage(pid, found[pid], url if isinstance(url, str) and url else None))
    return pages


def read_html(path: Path) -> str:
    """Read a page as text; ``.gz`` files are decompressed. UTF-8 first (every WCXB file is UTF-8, so the
    text matches what the paper's harness read); other encodings go through ``decode_html``."""
    data = gzip.decompress(path.read_bytes()) if path.name.lower().endswith(".gz") else path.read_bytes()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        # Not UTF-8: honour <meta charset> / detection the way `chromerag extract` does.
        return decode_html(data)


# --------------------------------------------------------------------------- extraction

_EXTRACTORS: dict[str, ChromeRAG] = {}


def _extract_one(job: tuple[str, str, str | None, str, bool, bool]) -> tuple[str, str, str | None]:
    """Worker: returns (page_id, output_text, error). Errors give empty output, as a failed tool would."""
    page_id, path, url, mode, strip_fm, plain = job
    try:
        extractor = _EXTRACTORS.get(mode)
        if extractor is None:
            extractor = ChromeRAG(config=PipelineConfig.from_priority(mode))
            _EXTRACTORS[mode] = extractor
        md = extractor.extract(read_html(Path(path)), url=url).markdown
        if strip_fm:
            md = _strip_front_matter(md)
        return page_id, (markdown_to_text(md) if plain else md), None
    except Exception as exc:  # noqa: BLE001 - one bad page must not stop a benchmark run
        return page_id, "", f"{type(exc).__name__}: {exc}"


def _default_manifest_path(output: Path) -> Path:
    return output.parent / f"{output.stem if output.suffix == '.json' else output.name}.manifest.json"


def run_baseline(args: argparse.Namespace) -> int:
    input_dir = Path(args.input_dir)
    if not input_dir.is_dir():
        sys.stderr.write(f"Not a directory: {input_dir}\n")
        return 2
    fmt = args.format
    strip_fm = fmt in BENCHMARK_FORMATS if args.strip_front_matter is None else bool(args.strip_front_matter)
    plain = True if fmt == "article-extraction-benchmark" else bool(args.plain)
    try:
        pages = discover_pages(input_dir)
    except ValueError as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    if not pages:
        sys.stderr.write(f"No *.html / *.htm / *.html.gz files in {input_dir} (or its html/ folder)\n")
        return 2
    output = Path(args.output)
    if fmt == "files":
        if output.exists() and not output.is_dir():
            sys.stderr.write(f"--format files needs an output directory; {output} is a file\n")
            return 2
        output.mkdir(parents=True, exist_ok=True)
    else:
        if output.is_dir():
            sys.stderr.write(f"--format {fmt} writes one JSON file; {output} is a directory\n")
            return 2
        output.parent.mkdir(parents=True, exist_ok=True)

    jobs = [(p.page_id, str(p.path), p.url, args.mode, strip_fm, plain) for p in pages]
    n = len(jobs)
    step = max(1, n // 20)
    results: list[tuple[str, str, str | None]] = []
    sys.stderr.write(f"chromerag {__version__} baseline: {n} pages, format {fmt}, mode {args.mode}\n")

    def _progress(done: int) -> None:
        if done % step == 0 or done == n:
            sys.stderr.write(f"  {done}/{n}\n")

    if args.workers and args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for done, res in enumerate(pool.map(_extract_one, jobs, chunksize=4), 1):
                results.append(res)
                _progress(done)
    else:
        for done, job in enumerate(jobs, 1):
            results.append(_extract_one(job))
            _progress(done)

    errors = [{"id": pid, "error": err} for pid, _, err in results if err]
    for row in errors:
        sys.stderr.write(f"ERROR {row['id']}: {row['error']}\n")

    if fmt == "files":
        ext = ".txt" if plain else ".md"
        for pid, text, _ in results:
            (output / f"{pid}{ext}").write_text(text, encoding="utf-8")
    else:
        if fmt == "wcxb":
            payload: dict[str, object] = {pid: text for pid, text, _ in results}
        else:
            payload = {pid: {"articleBody": text} for pid, text, _ in results}
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    manifest_path = Path(args.manifest) if args.manifest else _default_manifest_path(output)
    manifest = {
        "tool": "chromerag",
        "chromerag_version": __version__,
        "command": "baseline",
        "format": fmt,
        "options": {
            "mode": args.mode,
            "strip_front_matter": strip_fm,
            "plain_text": plain,
            "workers": args.workers or 1,
            "site_model": None,
        },
        "input": str(input_dir),
        "output": str(output),
        "pages": n,
        "pages_with_url": sum(1 for p in pages if p.url),
        "empty_outputs": sum(1 for _, text, _ in results if not text.strip()),
        "errors": errors,
        "timestamp_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "python": platform.python_version(),
        "cite": {"paper_doi": PAPER_DOI, "software_doi_all_versions": SOFTWARE_DOI_ALL_VERSIONS},
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    sys.stderr.write(
        f"wrote {output} ({n} pages, {len(errors)} errors) and {manifest_path}\n"
        f"Please cite doi:{PAPER_DOI} and the ChromeRAG {__version__} software DOI (see README, Citation).\n"
    )
    return 1 if errors else 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "baseline",
        help="Run ChromeRAG over a benchmark folder and write predictions in its format",
        description=(
            "Run ChromeRAG over a folder of saved pages and write predictions for a content-extraction "
            "benchmark. Input: INPUT_DIR/html/ (or INPUT_DIR) with *.html, *.htm or *.html.gz files; page "
            "URLs are read from WCXB ground-truth/<id>.json, a ground-truth.json {id: {url}} or <id>.meta.json "
            "when present (reference text is never read). No site model is used."
        ),
    )
    p.add_argument("input_dir", help="Benchmark folder (e.g. a WCXB split folder such as data/wcxb/test)")
    p.add_argument(
        "--format",
        required=True,
        choices=FORMATS,
        help=(
            "wcxb: one JSON {file_id: text} for WCXB's evaluate.py --results; "
            'article-extraction-benchmark: one JSON {id: {"articleBody": plain text}}; '
            "files: one <stem>.md (.txt with --plain) per page in the output directory"
        ),
    )
    p.add_argument("-o", "--output", required=True, help="Output JSON file (wcxb, article-extraction-benchmark) or directory (files)")
    p.add_argument(
        "--mode",
        "--priority",
        dest="mode",
        choices=[c.value for c in ContentPriority],
        default=ContentPriority.BALANCED.value,
        help="precision | coverage | balanced (default), the same presets as `chromerag extract --priority`",
    )
    p.add_argument(
        "--strip-front-matter",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Remove the YAML front matter ChromeRAG writes from JSON-LD. Default: on for wcxb and "
            "article-extraction-benchmark (the paper's WCXB F1 of 0.884 is scored with front matter "
            "removed; raw output scores 0.853), off for files"
        ),
    )
    p.add_argument(
        "--plain",
        action="store_true",
        help="Strip Markdown syntax to plain text (always on for article-extraction-benchmark; wcxb default "
        "is Markdown, as scored in the paper)",
    )
    p.add_argument("--workers", type=int, default=1, help="Worker processes (default 1); output order is unchanged")
    p.add_argument("--manifest", help="Run manifest path (default: <output stem>.manifest.json next to the output)")
    p.set_defaults(func=run_baseline)
