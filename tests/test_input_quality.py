"""Tests for thin / JS-shell input quality warnings."""

from __future__ import annotations

from pathlib import Path

import pytest

from chromerag import ChromeRAG
from chromerag.cli import main
from chromerag.density import parse_html
from chromerag.input_quality import (
    _visible_text,
    _visible_text_from_soup,
    assess_input_html,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def docs_html() -> str:
    return (FIXTURES / "docs_page.html").read_text(encoding="utf-8")


def test_visible_text_matches_legacy_on_fixtures(docs_html: str) -> None:
    legacy_text, legacy_script = _visible_text(docs_html)
    soup = parse_html(docs_html)
    new_text, new_script = _visible_text_from_soup(soup)
    assert new_text == legacy_text
    assert new_script == legacy_script
    assert assess_input_html(docs_html).visible_chars == assess_input_html(docs_html, soup=soup).visible_chars


def test_js_shell_triggers_warning() -> None:
    html = """<!doctype html><html><head><title>App</title></head>
    <body><div id="root"></div>
    <noscript>Please enable JavaScript to continue.</noscript>
    <script>window.__BOOT__=true;""" + ("x" * 2000) + """</script>
    </body></html>"""
    report = assess_input_html(html)
    assert report.is_thin
    assert report.likely_js_shell
    assert report.warnings
    assert "Playwright" in report.warnings[0] or "render" in report.warnings[0].lower()


def test_rich_html_has_no_thin_warning() -> None:
    body = " ".join(["Bandwidth SLA is 99.99 percent for enterprise customers."] * 20)
    html = f"""<!doctype html><html><body>
    <main><article><h1>SLA</h1><p>{body}</p></article></main>
    <nav>Sign in</nav><footer>Cookie settings</footer>
    </body></html>"""
    report = assess_input_html(html)
    assert not report.is_thin
    assert not report.likely_js_shell
    assert report.warnings == []


def test_extract_result_surfaces_warnings() -> None:
    html = """<!doctype html><html><body>
    <div id="__next"></div>
    <script src="/bundle.js"></script>
    </body></html>"""
    result = ChromeRAG(enable_dvdf=False).extract(html, url="https://example.com/app")
    assert result.warnings
    assert result.input_quality.get("is_thin") is True
    assert result.input_quality.get("likely_js_shell") is True


def test_empty_html_warns() -> None:
    report = assess_input_html("")
    assert report.is_thin
    assert report.warnings


# language: (title, menu, two paragraphs of an ordinary short page)
PAGES = {
    "zh": (
        "城市图书馆指南",
        ["首页", "新闻", "联系我们"],
        [
            "城市图书馆的新大楼去年春天开放。大楼有三层阅览室，还有一个供学生使用的安静大厅和一个小花园。读者可以借阅图书、电影和音乐。",
            "本市居民可以免费办理借书证。请携带身份证和住址证明到一楼服务台办理。几分钟后就可以领取借书证，并且在所有分馆都能使用。",
        ],
    ),
    "ru": (
        "Путеводитель по библиотеке",
        ["Главная", "Новости", "Контакты"],
        [
            "Новое здание городской библиотеки открылось прошлой весной. На трёх этажах есть читальные залы и небольшой сад.",
            "Для жителей города запись бесплатная. Принесите удостоверение личности и подтверждение адреса на стойку первого "
            "этажа. Билет готов через несколько минут и действует во всех филиалах.",
        ],
    ),
    "hi": (
        "पुस्तकालय मार्गदर्शिका",
        ["होम", "समाचार", "संपर्क"],
        [
            "शहर के पुस्तकालय का नया भवन पिछले वसंत में खुला। तीन मंज़िलों पर पढ़ने के कमरे हैं और एक छोटा बगीचा भी है।",
            "शहर के निवासियों के लिए सदस्यता मुफ़्त है। पहचान पत्र और पते का प्रमाण भूतल के काउंटर पर लाएँ। कार्ड कुछ ही "
            "मिनटों में बन जाता है और हर शाखा में काम करता है।",
        ],
    ),
    "th": (
        "คู่มือห้องสมุด",
        ["หน้าแรก", "ข่าว", "ติดต่อ"],
        [
            "อาคารใหม่ของห้องสมุดเมืองเปิดเมื่อฤดูใบไม้ผลิปีที่แล้ว มีห้องอ่านหนังสือสามชั้น มีห้องเงียบสำหรับนักเรียนและมีสวนเล็ก ๆ",
            "ชาวเมืองสมัครสมาชิกได้ฟรี กรุณานำบัตรประชาชนและหลักฐานที่อยู่มาที่เคาน์เตอร์ชั้นล่าง บัตรจะเสร็จภายในไม่กี่นาทีและใช้ได้ทุกสาขา",
        ],
    ),
}


def _page(lang: str, shell: bool) -> str:
    title, menu, paragraphs = PAGES[lang]
    nav = "".join(f'<a href="/{i}">{label}</a> ' for i, label in enumerate(menu))
    if shell:
        body = f'<nav>{nav}</nav><div id="root"></div><script>{"x" * 2000}</script>'
    else:
        body = f"<nav>{nav}</nav><main><h1>{title}</h1>" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</main>"
    return f'<html lang="{lang}"><head><title>{title}</title></head><body>{body}</body></html>'


@pytest.mark.parametrize("lang", PAGES)
def test_real_non_latin_page_is_not_thin(lang: str, tmp_path: Path) -> None:
    # Up to 0.1.8 only ASCII words counted, so every such page was reported as thin.
    html = _page(lang, shell=False)
    assert not assess_input_html(html).is_thin
    page = tmp_path / "page.html"
    page.write_text(html, encoding="utf-8")
    assert main(["extract", str(page), "-o", str(tmp_path / "out.md"), "--fail-on-thin"]) == 0
    assert PAGES[lang][2][0] in (tmp_path / "out.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("lang", PAGES)
def test_empty_non_latin_shell_is_thin(lang: str, tmp_path: Path) -> None:
    html = _page(lang, shell=True)
    report = assess_input_html(html)
    assert report.is_thin and report.likely_js_shell
    page = tmp_path / "shell.html"
    page.write_text(html, encoding="utf-8")
    assert main(["extract", str(page), "-o", str(tmp_path / "out.md"), "--fail-on-thin"]) == 3
