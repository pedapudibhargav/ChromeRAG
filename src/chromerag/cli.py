"""ChromeRAG CLI — HTML → RAG Markdown (fetch is not a core concern).

Subcommands:
  extract  — single HTML file → markdown
  learn    — mine site-chrome model from a directory of HTML fixtures
  batch    — extract a directory; with --chrome-model applies a saved site model,
             with --learn mines one from the input pages first (no learning by default)
  baseline — extract a benchmark folder and write predictions in its format (WCXB,
             article-extraction-benchmark, or one file per page)

These commands read saved HTML files and never download pages. Two commands fetch URLs:
`mcp` (MCP server, tool fetch_clean) and `serve --openwebui` (HTTP server).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
from pathlib import Path

from chromerag import __version__
from chromerag.baseline import add_parser as add_baseline_parser
from chromerag.batch import BatchPage, learn_chrome, learn_then_extract
from chromerag.config import ContentPriority, PipelineConfig, Strictness
from chromerag.extractor import ChromeRAG
from chromerag.site_chrome import load_chrome_models, save_chrome_models
from chromerag.textio import decode_html


def _build_config(args: argparse.Namespace) -> PipelineConfig:
    overrides = dict(
        enable_dvdf=not getattr(args, "no_dvdf", False),
        enable_schema=not getattr(args, "no_schema", False),
        enable_tables=not getattr(args, "no_tables", False),
        enable_stce=not getattr(args, "no_stce", False),
        enable_rules=not getattr(args, "no_rules", False),
        enable_lbc=not getattr(args, "no_lbc", False),
        inject_heading_paths=getattr(args, "heading_paths", False),
        include_links=getattr(args, "links", False),
        table_format=getattr(args, "table_format", "markdown"),
    )
    if getattr(args, "priority", None):
        return PipelineConfig.from_priority(args.priority, **overrides)
    if getattr(args, "strictness", None):
        return PipelineConfig.from_strictness(args.strictness, **overrides)
    return PipelineConfig.from_priority(ContentPriority.BALANCED, **overrides)


def _add_shared_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--priority",
        choices=[c.value for c in ContentPriority],
        default=None,
        help="precision | coverage | balanced (default)",
    )
    p.add_argument(
        "--strictness",
        choices=[s.value for s in Strictness],
        default=None,
        help="Legacy alias for priority",
    )
    p.add_argument("--no-dvdf", action="store_true")
    p.add_argument("--no-schema", action="store_true")
    p.add_argument("--no-tables", action="store_true")
    p.add_argument("--no-stce", action="store_true")
    p.add_argument("--no-rules", action="store_true")
    p.add_argument("--no-lbc", action="store_true", help="use the 0.1.2 density filter instead of the learned block filter")
    p.add_argument("--heading-paths", action="store_true")
    p.add_argument("--links", action="store_true", help="keep link targets as [text](url)")
    p.add_argument(
        "--table-format",
        choices=("markdown", "linearized"),
        default="markdown",
        help="table output: GFM pipe (markdown) or legacy linearized KV (linearized)",
    )


def _load_fixture_dir(raw_dir: Path) -> list[BatchPage]:
    pages: list[BatchPage] = []
    for meta_path in sorted(raw_dir.glob("*.meta.json")):
        if meta_path.name.startswith("_"):
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        html_path = raw_dir / f"{meta['id']}.html"
        if not html_path.exists():
            continue
        pages.append(
            BatchPage(
                html=decode_html(html_path.read_bytes()),
                url=meta.get("url"),
                page_id=meta["id"],
            )
        )
    if not pages:
        # Fallback: bare *.html without meta
        for html_path in sorted(raw_dir.glob("*.html")):
            pages.append(
                BatchPage(
                    html=decode_html(html_path.read_bytes()),
                    url=None,
                    page_id=html_path.stem,
                )
            )
    return pages


def _missing_chrome_model(path: str | None) -> bool:
    if path and not Path(path).is_file():
        sys.stderr.write(
            f"Chrome model not found: {path}\n"
            "Create one first with: chromerag learn <html_dir> -o <model.json>\n"
        )
        return True
    return False


_URL = re.compile(r"https?://", re.I)


def _url_message(url: str) -> str:
    quoted = shlex.quote(url)
    return (
        f"This is a URL, not a file: {url}\n"
        "`chromerag extract` reads a saved HTML file and never downloads pages. Save the page first:\n"
        f"  curl -L -o page.html {quoted}\n"
        f"  chromerag extract page.html --url {quoted}\n"
        "Two commands do fetch URLs, as servers for other programs: `chromerag mcp` (MCP server for AI agents) "
        "and `chromerag serve --openwebui` (HTTP loader for Open WebUI).\n"
    )


def cmd_extract(args: argparse.Namespace) -> int:
    if _URL.match(args.html):  # before exists(), which raises on very long names on Python 3.12
        sys.stderr.write(_url_message(args.html))
        return 2
    path = Path(args.html)
    if not path.exists():
        sys.stderr.write(
            f"File not found: {path}\n"
            "`chromerag extract` reads one saved HTML file; it does not download pages.\n"
        )
        return 2
    if _missing_chrome_model(args.chrome_model):
        return 2
    html = decode_html(path.read_bytes())
    cfg = _build_config(args)
    model = None
    if args.chrome_model and not args.no_stce:
        models = load_chrome_models(args.chrome_model)
        from chromerag.site_chrome import select_model_for_url

        model = select_model_for_url(models, args.url)
    extractor = ChromeRAG(config=cfg, site_chrome=model)
    result = extractor.extract(html, url=args.url)

    for warning in result.warnings:
        sys.stderr.write(f"WARNING: {warning}\n")

    if getattr(args, "explain", False):
        removed = result.diagnostics.get("removed") or []
        for item in removed:
            sys.stderr.write(f"removed {item['rule']}: {item['chars']} chars\n")
        total = result.diagnostics.get("removed_total", 0)
        if total:
            sys.stderr.write(f"removed total: {total} chars ({result.diagnostics.get('removed_rules', 0)} rules)\n")

    if getattr(args, "chunks", False):
        lines = []
        for chunk in result.chunks():
            row = chunk.to_dict()
            row["url"] = result.url
            lines.append(json.dumps(row, ensure_ascii=False))
        payload = "\n".join(lines) + ("\n" if lines else "")
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
    elif args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(result.markdown, encoding="utf-8")
    else:
        sys.stdout.write(result.markdown)

    if args.json_meta:
        meta = {
            "url": result.url,
            "tokens_estimate": result.tokens_estimate,
            "n_blocks_in": result.n_blocks_in,
            "n_blocks_kept": result.n_blocks_kept,
            "n_tables": result.n_tables,
            "front_matter": result.front_matter,
            "warnings": result.warnings,
            "input_quality": result.input_quality,
            "diagnostics": result.diagnostics,
        }
        sys.stderr.write(json.dumps(meta, indent=2) + "\n")
    # Non-zero only on hard failures; thin JS shells warn but still exit 0 so
    # pipelines can log and decide. Use --fail-on-thin to hard-fail.
    if getattr(args, "fail_on_thin", False) and result.input_quality.get("is_thin"):
        return 3
    return 0


def cmd_learn(args: argparse.Namespace) -> int:
    if not Path(args.html_dir).is_dir():
        sys.stderr.write(f"Not a directory: {args.html_dir}\n")
        return 2
    pages = _load_fixture_dir(Path(args.html_dir))
    if len(pages) < 2:
        sys.stderr.write("Need at least 2 HTML pages to learn chrome patterns.\n")
        return 2
    cfg = _build_config(args)
    models = learn_chrome(
        pages,
        config=cfg,
        min_pages=args.min_pages,
        path_prefix_depth=args.path_prefix_depth,
    )
    out = Path(args.output)
    save_chrome_models(models, out)
    active = {k: len(m.signatures) for k, m in models.items() if m.signatures}
    sys.stderr.write(
        json.dumps(
            {
                "pages": len(pages),
                "groups": {k: m.n_pages for k, m in models.items()},
                "chrome_signatures": active,
                "wrote": str(out),
            },
            indent=2,
        )
        + "\n"
    )
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    """Extract a directory of pages.

    Default: no site model (STCE off). ``--chrome-model`` applies a saved site model;
    ``--learn`` mines one from the input pages first, then extracts with it.
    ``--no-learn`` is a deprecated no-op kept for 0.1.6 scripts.
    """
    if not Path(args.html_dir).is_dir():
        sys.stderr.write(f"Not a directory: {args.html_dir}\n")
        return 2
    if args.learn and args.chrome_model:
        sys.stderr.write(
            "--learn and --chrome-model cannot be combined: --learn mines a new site model from "
            "the input pages, --chrome-model applies a saved one. Pass only one.\n"
        )
        return 2
    if args.learn and args.no_learn:
        sys.stderr.write("--learn and --no-learn cannot be combined.\n")
        return 2
    if _missing_chrome_model(args.chrome_model):
        return 2
    if args.no_learn:
        sys.stderr.write(
            "WARNING: --no-learn is deprecated and has no effect: since 0.1.7 batch does not learn "
            "a site model unless --learn is given. It will be removed in a later release.\n"
        )
    pages = _load_fixture_dir(Path(args.html_dir))
    if not pages:
        sys.stderr.write(f"No HTML fixtures in {args.html_dir}\n")
        return 2
    cfg = _build_config(args)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    chrome_models = None
    if args.chrome_model:
        chrome_models = load_chrome_models(args.chrome_model)
    learn = bool(args.learn)

    results, models = learn_then_extract(
        pages,
        config=cfg,
        chrome_models=chrome_models,
        learn=learn,
        path_prefix_depth=args.path_prefix_depth,
    )

    if args.save_chrome:
        save_chrome_models(models, args.save_chrome)

    summary = []
    failed = 0
    for br in results:
        pid = br.page_id or "page"
        if br.result is None:
            failed += 1
            sys.stderr.write(f"ERROR {pid}: {br.error}\n")
            summary.append({"id": pid, "url": br.url, "error": br.error})
            continue
        page_out = out_dir / pid
        page_out.mkdir(parents=True, exist_ok=True)
        (page_out / "chromerag.md").write_text(br.result.markdown, encoding="utf-8")
        iq = br.result.input_quality or {}
        row = {
            "id": pid,
            "url": br.url,
            "tokens": br.result.tokens_estimate,
            "stce_applied": br.stce_applied,
            "chrome_group": br.chrome_group,
            "stce_removed": br.result.diagnostics.get("stce_removed", 0),
            "priority": br.result.diagnostics.get("content_priority"),
            "json_ld": br.result.diagnostics.get("schema_sources", {}).get("json_ld_count", 0),
            "input_thin": bool(iq.get("is_thin")),
            "likely_js_shell": bool(iq.get("likely_js_shell")),
            "warnings": list(br.result.warnings or []),
        }
        summary.append(row)
        flag = " THIN" if row["input_thin"] else ""
        if row["likely_js_shell"]:
            flag = " JS_SHELL"
        print(
            f"{pid:28s} tok={row['tokens']:6d} stce={row['stce_applied']} "
            f"rm={row['stce_removed']} jsonld={row['json_ld']}{flag}"
        )
        for warning in br.result.warnings or []:
            sys.stderr.write(f"WARNING [{pid}]: {warning}\n")

    (out_dir / "batch_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if failed:
        sys.stderr.write(f"{failed} of {len(results)} pages failed; see batch_summary.json\n")
        return 1
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    if not args.openwebui:
        sys.stderr.write("chromerag serve: choose a protocol, for example --openwebui\n")
        return 2
    api_key = args.api_key or os.environ.get("CHROMERAG_API_KEY") or None
    if api_key is None and not args.no_auth:
        sys.stderr.write(
            "chromerag serve: set an API key with --api-key or CHROMERAG_API_KEY "
            "(Open WebUI sends it as 'Authorization: Bearer <key>'), or pass --no-auth for local testing\n"
        )
        return 2
    try:
        import uvicorn

        from chromerag.server import create_openwebui_app
    except ImportError:
        sys.stderr.write('chromerag serve needs extra packages: pip install "chromerag[ui,fetch]"\n')
        return 2
    app = create_openwebui_app(
        api_key=None if args.no_auth else api_key,
        priority=args.priority,
        allow_private=args.allow_private_hosts,
        timeout=args.timeout,
        max_urls=args.max_urls,
    )
    sys.stderr.write(
        f"ChromeRAG Open WebUI loader on http://{args.host}:{args.port}/ "
        f"(auth {'off' if args.no_auth else 'on'}, priority {args.priority})\n"
    )
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


def main(argv: list[str] | None = None) -> int:
    args_in = sys.argv[1:] if argv is None else list(argv)
    if args_in[:1] == ["mcp"]:
        from chromerag.mcp_server import main as mcp_main

        return mcp_main(args_in[1:])
    parser = argparse.ArgumentParser(
        prog="chromerag",
        description=(
            "ChromeRAG: ingest-time elimination of site template noise "
            "for enterprise web RAG. Pass HTML files — do not use as a crawler."
        ),
    )
    parser.add_argument("--version", action="version", version=f"chromerag {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ex = sub.add_parser("extract", help="Extract one HTML file to Markdown")
    p_ex.add_argument("html", help="Path to a saved .html file (not a URL)")
    p_ex.add_argument("-o", "--output", help="Write markdown to path")
    p_ex.add_argument("--url", help="Canonical URL (for page-type + STCE group)")
    p_ex.add_argument("--chrome-model", help="Path to learned chrome JSON from `chromerag learn`")
    p_ex.add_argument("--json-meta", action="store_true")
    p_ex.add_argument("--explain", action="store_true", help="Print removed rule ids to stderr")
    p_ex.add_argument(
        "--fail-on-thin",
        action="store_true",
        help="Exit 3 when input HTML looks thin / like a JS shell (still prints WARNINGs by default)",
    )
    p_ex.add_argument(
        "--chunks",
        action="store_true",
        help="Write JSONL chunks (one object per line) instead of Markdown",
    )
    _add_shared_flags(p_ex)
    p_ex.set_defaults(func=cmd_extract)

    p_learn = sub.add_parser(
        "learn",
        help="Mine site-chrome patterns from a directory of HTML (run BEFORE batch extract)",
    )
    p_learn.add_argument("html_dir", help="Directory with *.html (+ optional *.meta.json)")
    p_learn.add_argument("-o", "--output", required=True, help="Write chrome model JSON here")
    p_learn.add_argument("--min-pages", type=int, default=3)
    p_learn.add_argument("--path-prefix-depth", type=int, default=1)
    _add_shared_flags(p_learn)
    p_learn.set_defaults(func=cmd_learn)

    p_batch = sub.add_parser(
        "batch",
        help="Extract a directory (site model only with --chrome-model or --learn)",
    )
    p_batch.add_argument("html_dir", help="Directory with HTML fixtures")
    p_batch.add_argument("-o", "--output-dir", required=True, help="Output directory")
    p_batch.add_argument(
        "--chrome-model",
        help="Use a previously learned chrome model (cannot be combined with --learn)",
    )
    p_batch.add_argument(
        "--learn",
        action="store_true",
        help=(
            "Experimental: first learn a site model (STCE) from the input pages, then extract "
            "with it. Off by default; last measured with version 0.1.4"
        ),
    )
    p_batch.add_argument(
        "--save-chrome",
        help="With --learn, also write the mined chrome model to this path",
    )
    p_batch.add_argument(
        "--no-learn",
        action="store_true",
        help="Deprecated, no effect: batch no longer learns unless --learn is given (removed in a later release)",
    )
    p_batch.add_argument("--path-prefix-depth", type=int, default=1)
    _add_shared_flags(p_batch)
    p_batch.set_defaults(func=cmd_batch)

    add_baseline_parser(sub)

    p_serve = sub.add_parser(
        "serve",
        help="Run an HTTP server that fetches URLs and returns clean Markdown (Open WebUI web loader)",
    )
    p_serve.add_argument(
        "--openwebui",
        action="store_true",
        help="Speak Open WebUI's External Web Loader protocol: POST {\"urls\": [...]} -> [{page_content, metadata}]",
    )
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind address (default 127.0.0.1; 0.0.0.0 in Docker)")
    p_serve.add_argument("--port", type=int, default=8080)
    p_serve.add_argument("--api-key", help="Bearer key Open WebUI must send (default: $CHROMERAG_API_KEY)")
    p_serve.add_argument("--no-auth", action="store_true", help="Accept requests without a key (local testing only)")
    p_serve.add_argument(
        "--priority",
        choices=[p.value for p in ContentPriority],
        default=ContentPriority.BALANCED.value,
    )
    p_serve.add_argument(
        "--allow-private-hosts",
        action="store_true",
        help="Also fetch URLs whose host resolves to a private, loopback or link-local address, and use proxy settings",
    )
    p_serve.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="Seconds to wait for each connection attempt and each read; a whole page may take about three times as long",
    )
    p_serve.add_argument("--max-urls", type=int, default=50, help="Most URLs accepted in one request")
    p_serve.set_defaults(func=cmd_serve)

    sub.add_parser(
        "mcp",
        help="Run the MCP server on stdio (fetch_clean tool); same as chromerag-mcp",
        add_help=False,
    )

    args = parser.parse_args(args_in)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
