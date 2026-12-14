"""HTTP server for Open WebUI's "External" web loader.

    pip install "chromerag[ui,fetch]"
    CHROMERAG_API_KEY=change-me chromerag serve --openwebui --host 0.0.0.0 --port 8080

Open WebUI (``backend/open_webui/retrieval/loaders/external_web.py``) sends
``POST <External Web Loader URL>`` with ``Authorization: Bearer <External Web Loader API Key>`` and
the JSON body ``{"urls": [...]}``, and reads back a JSON list of
``{"page_content": str, "metadata": dict}``, one item per loaded page. This server fetches each URL,
runs ChromeRAG and returns the main content as Markdown, with the page's front matter (title,
description, type, dates) and ``source`` in ``metadata``.

A URL that cannot be fetched or extracted is left out of the list and logged; the other URLs in
the same request are still returned, and the response header ``X-ChromeRAG-Failed`` gives the count.
"""

# No ``from __future__ import annotations`` here: FastAPI must see the real annotation objects of the
# routes defined inside ``create_openwebui_app``.
import hmac
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from chromerag import __version__
from chromerag.config import ContentPriority, PipelineConfig
from chromerag.extractor import ChromeRAG
from chromerag.fetch import DEFAULT_MAX_BYTES, DEFAULT_TIMEOUT, FetchedPage, FetchError, fetch_html
from chromerag.integrations._metadata import body_markdown, result_metadata

log = logging.getLogger("chromerag.server")

Fetcher = Callable[[str], FetchedPage]


def load_urls(
    urls: list[str],
    *,
    extractor: ChromeRAG,
    fetcher: Fetcher,
    workers: int = 8,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Fetch and extract each URL. Returns (documents in input order, failures)."""

    def one(url: str) -> dict[str, Any]:
        page = fetcher(url)
        result = extractor.extract(page.html, url=page.final_url)
        content = body_markdown(result.markdown).strip()
        if not content:
            raise FetchError(f"no main content extracted from {url}")
        metadata = result_metadata(result, source=url)
        if page.final_url != url:
            metadata["final_url"] = page.final_url
        metadata["extractor"] = f"chromerag {__version__}"
        return {"page_content": content, "metadata": metadata}

    docs: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    if not urls:
        return docs, failures
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(urls)))) as pool:
        futures = [pool.submit(one, url) for url in urls]
        for url, future in zip(urls, futures):
            try:
                docs.append(future.result())
            except Exception as exc:  # one bad URL must not fail the batch
                log.warning("chromerag: skipped %s: %s", url, exc)
                failures.append({"url": url, "error": str(exc)})
    return docs, failures


def create_openwebui_app(
    *,
    api_key: str | None,
    priority: ContentPriority | str = ContentPriority.BALANCED,
    fetcher: Fetcher | None = None,
    allow_private: bool = False,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_urls: int = 50,
    workers: int = 8,
) -> Any:
    """Build the FastAPI app. ``api_key=None`` disables authentication (only for local testing)."""
    try:
        from fastapi import FastAPI, Header, HTTPException, Response
        from pydantic import BaseModel
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise ImportError('The server needs FastAPI: pip install "chromerag[ui,fetch]"') from exc

    if fetcher is None:

        def fetcher(url: str) -> FetchedPage:
            return fetch_html(url, timeout=timeout, max_bytes=max_bytes, allow_private=allow_private)

    extractor = ChromeRAG(config=PipelineConfig.from_priority(priority))

    class LoadRequest(BaseModel):
        urls: list[str]

    app = FastAPI(title="ChromeRAG web loader", version=__version__)

    def authorize(authorization: str | None) -> None:
        if api_key is None:
            return
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(token.strip().encode(), api_key.encode()):
            raise HTTPException(status_code=401, detail="missing or wrong bearer token")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "chromerag": __version__}

    @app.post("/")
    def load(
        body: LoadRequest, response: Response, authorization: str | None = Header(default=None)
    ) -> list[dict[str, Any]]:
        authorize(authorization)
        if len(body.urls) > max_urls:
            raise HTTPException(status_code=413, detail=f"at most {max_urls} URLs per request")
        docs, failures = load_urls(body.urls, extractor=extractor, fetcher=fetcher, workers=workers)
        response.headers["X-ChromeRAG-Failed"] = str(len(failures))
        return docs

    return app
