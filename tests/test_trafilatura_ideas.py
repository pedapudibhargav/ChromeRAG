"""Tests for Trafilatura-inspired density heuristics."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from bs4 import BeautifulSoup

from chromerag import ChromeRAG
from chromerag.trafilatura_ideas import _alnum_count, apply_trafilatura_ideas


def _cfg(**kwargs):
    defaults = {"trafilatura_link_blocks": True, "trafilatura_micro": True}
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_link_blocks_drop_high_link_density_short_nav() -> None:
    html = (
        "<html><body><main>"
        '<div class="nav-chrome"><a href="/a">One</a> <a href="/b">Two</a> '
        '<a href="/c">Three</a></div>'
        "<p>Real article body with enough words to survive pruning and stay in output.</p>"
        "</main></body></html>"
    )
    soup = BeautifulSoup(html, "lxml")
    main = soup.find("main")
    removed = apply_trafilatura_ideas(soup, _cfg(), main)
    assert removed["link_blocks"] >= 1
    text = soup.get_text(" ", strip=True).lower()
    assert "real article body" in text
    assert "one" not in text or "two" not in text


def test_link_blocks_keep_editorial_list_in_main() -> None:
    html = (
        "<html><body><main><ul>"
        "<li><a href='/1'>Short</a></li>"
        "<li><a href='/2'>Also</a></li>"
        "<li><a href='/3'>Tiny</a></li>"
        "<li><a href='/4'>Links</a></li>"
        "<li><a href='/5'>Here</a></li>"
        "</ul><p>Article paragraph with substantive analysis of the topic.</p></main></body></html>"
    )
    soup = BeautifulSoup(html, "lxml")
    main = soup.find("main")
    removed = apply_trafilatura_ideas(soup, _cfg(), main)
    assert removed["link_blocks"] == 0
    assert soup.find("ul") is not None


def test_micro_drops_tiny_leaf_nodes() -> None:
    html = (
        "<html><body><main>"
        "<p>ok</p>"
        "<p>Substantive paragraph that should remain after micro-text cleanup runs.</p>"
        "</main></body></html>"
    )
    soup = BeautifulSoup(html, "lxml")
    main = soup.find("main")
    removed = apply_trafilatura_ideas(soup, _cfg(), main)
    assert removed["micro"] >= 1
    assert "substantive paragraph" in soup.get_text(" ", strip=True).lower()


def test_flags_disable_passes() -> None:
    html = (
        "<html><body><main><span>x</span>"
        '<div class="x"><a href="/">Link</a></div>'
        "<p>Keep this paragraph with enough words for the guard checks.</p>"
        "</main></body></html>"
    )
    soup = BeautifulSoup(html, "lxml")
    main = soup.find("main")
    off = apply_trafilatura_ideas(
        soup, _cfg(trafilatura_link_blocks=False, trafilatura_micro=False), main
    )
    assert off == {}


# (language, long paragraph, short sentence, two-word list item)
NON_LATIN = [
    ("zh", "城市图书馆的新大楼去年春天开放。大楼有三层阅览室，还有一个供学生使用的安静大厅。", "图书馆星期一闭馆。", "开放时间"),
    ("ja", "市立図書館の新しい建物は昨年の春に開館しました。三つの階に閲覧室があります。", "月曜日は休館です。", "開館時間"),
    ("ko", "시립 도서관의 새 건물은 지난봄에 문을 열었습니다. 세 개 층에 열람실이 있습니다.", "월요일은 휴관입니다.", "이용 시간"),
    ("ru", "Новое здание городской библиотеки открылось прошлой весной. На трёх этажах есть залы.", "Сад закрывается на закате.", "Часы работы"),
    ("hi", "शहर के पुस्तकालय का नया भवन पिछले वसंत में खुला। तीन मंज़िलों पर पढ़ने के कमरे हैं।", "पुस्तकालय सोमवार को बंद रहता है।", "छपाई सेवा"),
    ("ar", "افتتح المبنى الجديد لمكتبة المدينة في الربيع الماضي. توجد قاعات للقراءة في ثلاثة طوابق.", "المكتبة مغلقة يوم الاثنين.", "ساعات العمل"),
]


@pytest.mark.parametrize("lang,long_text,short_text,item", NON_LATIN, ids=[row[0] for row in NON_LATIN])
def test_micro_keeps_non_latin_text(lang: str, long_text: str, short_text: str, item: str) -> None:
    # Up to 0.1.8 this pass counted ASCII letters only and dropped all of these.
    html = (
        f"<html><body><main><p>{long_text}</p><p>{long_text}</p><p>{long_text}</p><p>{short_text}</p>"
        f"<ul><li>{item}</li><li>{short_text}</li></ul></main></body></html>"
    )
    soup = BeautifulSoup(html, "lxml")
    before = soup.get_text()
    assert apply_trafilatura_ideas(soup, _cfg(), soup.find("main"))["micro"] == 0
    assert soup.get_text() == before


@pytest.mark.parametrize("lang,long_text,short_text,item", NON_LATIN, ids=[row[0] for row in NON_LATIN])
def test_non_latin_paragraphs_reach_the_markdown(lang: str, long_text: str, short_text: str, item: str) -> None:
    # Paragraphs only: whether a short list item stays is up to the learned filter, which is trained mostly on English.
    paragraphs = "".join(f"<p>{long_text} {i}</p>" for i in range(4))
    html = (
        f'<html lang="{lang}"><head><title>{item}</title></head><body><main><h1>{item}</h1>'
        f"{paragraphs}<p>{short_text}</p></main></body></html>"
    )
    md = ChromeRAG().extract(html).markdown
    for text in [*(f"{long_text} {i}" for i in range(4)), short_text]:
        assert text in md


@pytest.mark.parametrize(
    "text,count",
    [
        ("", 0),
        ("Reply 12", 7),
        ("— · —", 0),
        ("★★★★★★★★★", 0),
        ("1️⃣2️⃣3️⃣", 3),
        ("½²", 0),  # neither letters nor decimal digits
        ("Ответ", 5),
        ("回复", 6),
        ("价格表", 9),
        ("छपाई सेवा", 8),  # 5 letters and 3 vowel signs
    ],
)
def test_alnum_count_any_script(text: str, count: int) -> None:
    assert _alnum_count(text) == count


def test_micro_still_drops_tiny_non_latin_leaves() -> None:
    html = "<html><body><main><p>回复</p><p>Ответ</p><p>★★★★★★★★★</p><p>" + "Обычный абзац текста. " * 5 + "</p></main></body></html>"
    soup = BeautifulSoup(html, "lxml")
    removed = apply_trafilatura_ideas(soup, _cfg(), soup.find("main"))
    assert removed["micro"] == 3
    assert "Обычный абзац" in soup.get_text()
