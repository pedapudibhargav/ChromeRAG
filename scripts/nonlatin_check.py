"""How much text of small synthetic non-Latin pages survives `ChromeRAG().extract` (behaviour check, not an evaluation).

One page per language (Chinese, Japanese, Korean, Russian, Hindi, Arabic, Thai, and English as a control) and layout:

  long        <h1>, then paragraphs of several sentences
  short       <h1>, then one-sentence paragraphs
  list        <h1>, one long paragraph, then a <ul> of short items (two to four words each)
  mixed       <h1>, long paragraphs, short paragraphs and the list, plus menu, footer and share strip

All text was written for this check; it is not third-party text and was not reviewed by native speakers. Each text
fragment is searched in the Markdown body, so the result is exact: kept or not. Run it once per version, with
PYTHONPATH set to that version's src/:

    PYTHONPATH=src python scripts/nonlatin_check.py --out result.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import warnings
from pathlib import Path

import chromerag
from chromerag import ChromeRAG

# language: (title, long paragraphs, one-sentence paragraphs, list items)
TEXT: dict[str, tuple[str, list[str], list[str], list[str]]] = {
    "en": (
        "City library guide",
        [
            "The city library opened its new building last spring. It has reading rooms on three floors, a quiet hall for students and a small garden. Visitors can borrow books, films and music.",
            "Membership is free for residents. Bring an identity card and proof of address to the desk on the ground floor. The card is ready in a few minutes and works in every branch.",
            "The library also runs weekly events. On Tuesdays there is a story hour for children, and on Thursdays volunteers help visitors with computers. Places are limited, so please register early.",
        ],
        ["The library is closed on Mondays.", "Books can be kept for four weeks.", "Please return films on time.", "The garden closes at sunset."],
        ["Reading room", "Children's books", "Printing service", "Opening hours", "Lost cards"],
    ),
    "zh": (
        "城市图书馆指南",
        [
            "城市图书馆的新大楼去年春天开放。大楼有三层阅览室，还有一个供学生使用的安静大厅和一个小花园。读者可以借阅图书、电影和音乐。",
            "本市居民可以免费办理借书证。请携带身份证和住址证明到一楼服务台办理。几分钟后就可以领取借书证，并且在所有分馆都能使用。",
            "图书馆每周还举办活动。星期二有儿童故事时间，星期四有志愿者帮助读者使用电脑。名额有限，请尽早报名。",
        ],
        ["图书馆星期一闭馆。", "图书可以借阅四个星期。", "请按时归还电影光盘。", "花园在日落时关闭。"],
        ["阅览室", "儿童图书", "打印服务", "开放时间", "挂失补办"],
    ),
    "ja": (
        "市立図書館の案内",
        [
            "市立図書館の新しい建物は昨年の春に開館しました。三つの階に閲覧室があり、学生のための静かなホールと小さな庭もあります。本や映画や音楽を借りることができます。",
            "市民は無料で利用者カードを作ることができます。身分証明書と住所を確認できる書類を一階の受付にお持ちください。カードは数分でできあがり、すべての分館で使えます。",
            "図書館では毎週の催しも行っています。火曜日は子どものためのお話の時間、木曜日はボランティアによるパソコン相談があります。席に限りがあるので早めにお申し込みください。",
        ],
        ["月曜日は休館です。", "本は四週間借りられます。", "映画は期日までに返してください。", "庭は日没に閉まります。"],
        ["閲覧室", "子どもの本", "印刷サービス", "開館時間", "カードの紛失"],
    ),
    "ko": (
        "시립 도서관 안내",
        [
            "시립 도서관의 새 건물은 지난봄에 문을 열었습니다. 세 개 층에 열람실이 있고 학생을 위한 조용한 홀과 작은 정원도 있습니다. 방문자는 책과 영화와 음악을 빌릴 수 있습니다.",
            "시민은 무료로 회원증을 만들 수 있습니다. 신분증과 주소를 확인할 수 있는 서류를 일 층 안내대로 가져오세요. 회원증은 몇 분 안에 나오며 모든 분관에서 쓸 수 있습니다.",
            "도서관은 매주 행사도 엽니다. 화요일에는 어린이 이야기 시간이 있고 목요일에는 자원봉사자가 컴퓨터 사용을 도와줍니다. 자리가 한정되어 있으니 일찍 신청하세요.",
        ],
        ["월요일은 휴관입니다.", "책은 사 주 동안 빌릴 수 있습니다.", "영화는 제때 반납해 주세요.", "정원은 해 질 때 닫습니다."],
        ["열람실", "어린이 책", "인쇄 서비스", "이용 시간", "회원증 분실"],
    ),
    "ru": (
        "Путеводитель по городской библиотеке",
        [
            "Новое здание городской библиотеки открылось прошлой весной. На трёх этажах есть читальные залы, тихий зал для студентов и небольшой сад. Посетители могут брать книги, фильмы и музыку.",
            "Для жителей города запись бесплатная. Принесите удостоверение личности и подтверждение адреса на стойку первого этажа. Билет готов через несколько минут и действует во всех филиалах.",
            "Каждую неделю библиотека проводит мероприятия. По вторникам для детей читают сказки, а по четвергам волонтёры помогают посетителям с компьютерами. Число мест ограничено, записывайтесь заранее.",
        ],
        ["По понедельникам библиотека закрыта.", "Книги выдаются на четыре недели.", "Возвращайте фильмы вовремя.", "Сад закрывается на закате."],
        ["Читальный зал", "Детские книги", "Услуги печати", "Часы работы", "Утеря билета"],
    ),
    "hi": (
        "शहर पुस्तकालय मार्गदर्शिका",
        [
            "शहर के पुस्तकालय का नया भवन पिछले वसंत में खुला। तीन मंज़िलों पर पढ़ने के कमरे हैं, छात्रों के लिए एक शांत हॉल है और एक छोटा बगीचा भी है। पाठक किताबें, फ़िल्में और संगीत ले जा सकते हैं।",
            "शहर के निवासियों के लिए सदस्यता मुफ़्त है। पहचान पत्र और पते का प्रमाण भूतल के काउंटर पर लाएँ। कार्ड कुछ ही मिनटों में बन जाता है और हर शाखा में काम करता है।",
            "पुस्तकालय हर सप्ताह कार्यक्रम भी करता है। मंगलवार को बच्चों के लिए कहानी का समय होता है और गुरुवार को स्वयंसेवक कंप्यूटर चलाने में मदद करते हैं। जगह सीमित है, इसलिए जल्दी नाम लिखवाएँ।",
        ],
        ["पुस्तकालय सोमवार को बंद रहता है।", "किताबें चार सप्ताह तक रखी जा सकती हैं।", "कृपया फ़िल्में समय पर लौटाएँ।", "बगीचा सूर्यास्त पर बंद होता है।"],
        ["पढ़ने का कमरा", "बच्चों की किताबें", "छपाई सेवा", "खुलने का समय", "खोया हुआ कार्ड"],
    ),
    "ar": (
        "دليل مكتبة المدينة",
        [
            "افتتح المبنى الجديد لمكتبة المدينة في الربيع الماضي. توجد قاعات للقراءة في ثلاثة طوابق وقاعة هادئة للطلاب وحديقة صغيرة. يمكن للزوار استعارة الكتب والأفلام والموسيقى.",
            "العضوية مجانية لسكان المدينة. أحضر بطاقة الهوية وإثبات العنوان إلى المكتب في الطابق الأرضي. تصبح البطاقة جاهزة خلال دقائق وتعمل في جميع الفروع.",
            "تنظم المكتبة أيضا أنشطة كل أسبوع. يوم الثلاثاء ساعة قصص للأطفال ويوم الخميس يساعد المتطوعون الزوار في استخدام الحاسوب. الأماكن محدودة لذلك يرجى التسجيل مبكرا.",
        ],
        ["المكتبة مغلقة يوم الاثنين.", "يمكن الاحتفاظ بالكتب أربعة أسابيع.", "يرجى إعادة الأفلام في موعدها.", "تغلق الحديقة عند الغروب."],
        ["قاعة القراءة", "كتب الأطفال", "خدمة الطباعة", "ساعات العمل", "فقدان البطاقة"],
    ),
    "th": (
        "คู่มือห้องสมุดเมือง",
        [
            "อาคารใหม่ของห้องสมุดเมืองเปิดเมื่อฤดูใบไม้ผลิปีที่แล้ว มีห้องอ่านหนังสือสามชั้น มีห้องเงียบสำหรับนักเรียนและมีสวนเล็ก ๆ ผู้ใช้สามารถยืมหนังสือ ภาพยนตร์ และเพลงได้",
            "ชาวเมืองสมัครสมาชิกได้ฟรี กรุณานำบัตรประชาชนและหลักฐานที่อยู่มาที่เคาน์เตอร์ชั้นล่าง บัตรจะเสร็จภายในไม่กี่นาทีและใช้ได้ทุกสาขา",
            "ห้องสมุดจัดกิจกรรมทุกสัปดาห์ วันอังคารมีชั่วโมงเล่านิทานสำหรับเด็ก และวันพฤหัสบดีมีอาสาสมัครช่วยสอนใช้คอมพิวเตอร์ ที่นั่งมีจำกัด กรุณาลงทะเบียนล่วงหน้า",
        ],
        ["ห้องสมุดปิดวันจันทร์", "ยืมหนังสือได้สี่สัปดาห์", "กรุณาคืนภาพยนตร์ตรงเวลา", "สวนปิดเวลาพระอาทิตย์ตก"],
        ["ห้องอ่านหนังสือ", "หนังสือเด็ก", "บริการพิมพ์", "เวลาเปิดทำการ", "บัตรหาย"],
    ),
}
LAYOUTS = ("long", "short", "list", "mixed")


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def build(lang: str, layout: str) -> tuple[str, list[tuple[str, str]]]:
    """HTML of one page and its (kind, text) fragments."""
    title, longs, shorts, items = TEXT[lang]
    frags: list[tuple[str, str]] = []
    if layout in ("long", "mixed"):
        frags += [("long paragraph", t) for t in longs]
    if layout == "list":
        frags += [("long paragraph", longs[0])]
    if layout in ("short", "mixed"):
        frags += [("short paragraph", t) for t in shorts]
    body = "".join(f"<p>{t}</p>\n" for _, t in frags)
    if layout in ("list", "mixed"):
        frags += [("list item", t) for t in items]
        body += "<ul>" + "".join(f"<li>{t}</li>\n" for t in items) + "</ul>\n"
    before = after = ""
    if layout == "mixed":
        before = '<header><nav><a href="/">Home</a> <a href="/news">News</a> <a href="/contact">Contact</a></nav></header>\n'
        after = '<div class="share"><a href="#">Facebook</a> <a href="#">Twitter</a></div>\n<footer><a href="/privacy">Privacy</a></footer>\n'
    html = (
        f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><title>{title}</title></head><body>\n'
        f"{before}<main><h1>{title}</h1>\n{body}</main>\n{after}</body></html>"
    )
    return html, frags


def check(lang: str, layout: str) -> dict:
    html, frags = build(lang, layout)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = ChromeRAG().extract(html, url="https://example.com/guide")
    md = _squash(result.markdown)
    kinds: dict[str, dict[str, int]] = {}
    lost = []
    for kind, text in frags:
        row = kinds.setdefault(kind, {"in": 0, "kept": 0})
        row["in"] += 1
        if _squash(text) in md:
            row["kept"] += 1
        else:
            lost.append(text)
    chars = sum(len(t) for _, t in frags)
    return {
        "fragments": kinds,
        "chars_in": chars,
        "chars_kept": chars - sum(len(t) for t in lost),
        "lost": lost,
        "thin_input_flag": bool(result.input_quality.get("is_thin")),
        "warnings": len(result.warnings),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", default="", help="what was measured, when the version string does not say (unreleased code)")
    ap.add_argument("--out", help="write the result as JSON")
    args = ap.parse_args()
    sys.stderr.write(f"chromerag {chromerag.__version__} from {chromerag.__file__}\n")
    rows = {lang: {layout: check(lang, layout) for layout in LAYOUTS} for lang in TEXT}
    for lang, layouts in rows.items():
        cells = []
        for layout, r in layouts.items():
            kinds = ", ".join(f"{k.split()[0]} {v['kept']}/{v['in']}" for k, v in r["fragments"].items())
            cells.append(f"{layout}: {kinds}{' THIN' if r['thin_input_flag'] else ''}")
        print(lang, "|", " | ".join(cells))
    if args.out:
        payload = {
            "check": "Kept text on synthetic non-Latin pages (behaviour check, not an evaluation)",
            "script": "scripts/nonlatin_check.py",
            "chromerag_version": chromerag.__version__,
            "label": args.label,
            "priority": "balanced (default)",
            "rows": rows,
        }
        Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
