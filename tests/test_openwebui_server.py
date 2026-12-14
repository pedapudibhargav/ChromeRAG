"""Open WebUI External Web Loader adapter (``chromerag serve --openwebui``).

The protocol mirrors open-webui ``backend/open_webui/retrieval/loaders/external_web.py``:
``POST {"urls": [...]}`` with ``Authorization: Bearer <key>`` -> ``[{"page_content", "metadata"}]``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from chromerag import ChromeRAG
from chromerag.cli import main
from chromerag.fetch import FetchedPage, FetchError
from chromerag.server import load_urls

PRICING = (Path(__file__).resolve().parents[1] / "examples" / "site" / "pricing.html").read_text(encoding="utf-8")


def fake_fetcher(url: str) -> FetchedPage:
    if "broken" in url:
        raise FetchError(f"HTTP 500 for {url}")
    if "empty" in url:
        return FetchedPage(url=url, final_url=url, status=200, html="<html><body></body></html>")
    final = url.replace("/old", "/new")
    return FetchedPage(url=url, final_url=final, status=200, html=PRICING)


def test_load_urls_keeps_order_and_skips_failures() -> None:
    urls = ["https://docs.example.com/docs/pricing", "https://broken.example/x", "https://empty.example/",
            "https://docs.example.com/old/pricing"]
    docs, failures = load_urls(urls, extractor=ChromeRAG(), fetcher=fake_fetcher)
    assert [d["metadata"]["source"] for d in docs] == [urls[0], urls[3]]
    assert {f["url"] for f in failures} == {urls[1], urls[2]}
    first = docs[0]
    assert set(first) == {"page_content", "metadata"}
    assert first["page_content"].startswith("# Plans and pricing")
    assert not first["page_content"].startswith("---")
    assert "| Team | 20,000 | 49 |" in first["page_content"]
    for chrome in ("Accept all cookies", "Talk to sales"):
        assert chrome not in first["page_content"]
    assert first["metadata"]["title"] == "Plans and pricing"
    assert all(isinstance(v, (str, int, float, bool)) for v in first["metadata"].values())
    assert docs[1]["metadata"]["final_url"] == "https://docs.example.com/new/pricing"


def test_load_urls_empty() -> None:
    assert load_urls([], extractor=ChromeRAG(), fetcher=fake_fetcher) == ([], [])


def test_serve_needs_protocol_and_key(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CHROMERAG_API_KEY", raising=False)
    assert main(["serve"]) == 2
    assert "--openwebui" in capsys.readouterr().err
    assert main(["serve", "--openwebui"]) == 2
    assert "CHROMERAG_API_KEY" in capsys.readouterr().err


@pytest.fixture
def client():
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from chromerag.server import create_openwebui_app

    return TestClient(create_openwebui_app(api_key="s3cret", fetcher=fake_fetcher, max_urls=3))


def test_openwebui_protocol(client) -> None:
    headers = {
        "Authorization": "Bearer s3cret",
        "User-Agent": "Open WebUI (https://github.com/open-webui/open-webui) External Web Loader",
    }
    response = client.post("/", json={"urls": ["https://docs.example.com/docs/pricing", "https://broken.example/"]},
                           headers=headers)
    assert response.status_code == 200
    assert response.headers["X-ChromeRAG-Failed"] == "1"
    body = response.json()
    assert isinstance(body, list) and len(body) == 1
    assert body[0]["metadata"]["source"] == "https://docs.example.com/docs/pricing"
    assert "Plans and pricing" in body[0]["page_content"]


def test_openwebui_auth(client) -> None:
    payload = {"urls": ["https://docs.example.com/docs/pricing"]}
    assert client.post("/", json=payload).status_code == 401
    assert client.post("/", json=payload, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post("/", json=payload, headers={"Authorization": "Basic s3cret"}).status_code == 401
    assert client.post("/", json=payload, headers={"Authorization": "bearer s3cret"}).status_code == 200


def test_openwebui_limits_and_validation(client) -> None:
    headers = {"Authorization": "Bearer s3cret"}
    assert client.post("/", json={"urls": ["https://a.example/"] * 4}, headers=headers).status_code == 413
    assert client.post("/", json={"url": "https://a.example/"}, headers=headers).status_code == 422
    assert client.post("/", json={"urls": []}, headers=headers).json() == []
    assert client.get("/health").json()["status"] == "ok"
