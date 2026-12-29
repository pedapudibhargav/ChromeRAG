"""Decode file bytes the way a browser would, and measure text in any script."""

from __future__ import annotations

import re
import unicodedata

from bs4.dammit import UnicodeDammit

_ASCII_ALNUM = re.compile(r"[A-Za-z0-9]")
# Chinese characters, kana and Hangul syllables: one of them carries about as much text as three Latin letters, and
# Chinese and Japanese have no spaces to count words by.
_CJK = re.compile(
    "[\u3005-\u3007\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7a3\uf900-\ufaff"
    "\U00020000-\U0003ffff]"
)
CJK_WEIGHT = 3


def decode_html(data: bytes | bytearray | str) -> str:
    """Decode HTML bytes using ``<meta charset>``, a byte-order mark or detection; never raises."""
    if isinstance(data, str):
        return data
    raw = bytes(data)
    converted = UnicodeDammit(raw, is_html=True).unicode_markup
    return converted if converted is not None else raw.decode("utf-8", errors="replace")


def cjk_count(text: str) -> int:
    """Number of Chinese characters, kana and Hangul syllables."""
    return 0 if text.isascii() else len(_CJK.findall(unicodedata.normalize("NFC", text)))


def non_ascii_letter_units(text: str) -> int:
    """Non-ASCII letters and digits of any script, in units of Latin letters.

    Vowel signs and other combining marks count when they follow a letter (Hindi and Thai write most vowels that
    way). A Chinese character, kana or Hangul syllable counts as ``CJK_WEIGHT``. Composed and decomposed accents
    count the same (NFC).
    """
    if text.isascii():
        return 0
    count = 0
    after_letter = False
    for char in unicodedata.normalize("NFC", text):
        if char.isalpha() or char.isdecimal():
            if not char.isascii():
                count += CJK_WEIGHT if _CJK.match(char) else 1
            after_letter = char.isalpha()  # not digits: keycap emoji are a digit plus marks
        elif after_letter and unicodedata.category(char)[0] == "M":
            count += 1
        else:
            after_letter = False
    return count


def letter_units(text: str) -> int:
    """Letters and digits of any script, in units of Latin letters (see ``non_ascii_letter_units``)."""
    if text.isascii():
        return len(_ASCII_ALNUM.findall(text))
    text = unicodedata.normalize("NFC", text)
    return len(_ASCII_ALNUM.findall(text)) + non_ascii_letter_units(text)
