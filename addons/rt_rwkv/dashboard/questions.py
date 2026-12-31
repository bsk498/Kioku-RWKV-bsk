"""The start of a card's question in plain words, for a list of cards.

It is put together from the note: the fields its front shows, in the order it shows them. Drawn as a card, a question
begins with whatever its template puts there (tags, the deck's name, a button), and add-ons' filters would run, here on
another thread.
"""

from __future__ import annotations

import html
import re
import unicodedata

LONGEST = 100  # characters, two or three lines on a phone (a wide one, 漢, counts as two)
IMAGE, SOUND, GAP = "[Image]", "[Sound]", "[…]"
NOTHING = "No Text"
CLOZE_TYPE = 1  # a notetype's "type"
NO_FIELDS = {"Tags", "Type", "Deck", "Subdeck", "Card", "CardFlag", "CardID", "FrontSide"}  # Anki's own names

_FIELD = re.compile(r"\{\{\s*([^{}#^/!][^{}]*?)\s*\}\}")  # {{filter:Field}}, not {{#Field}}
_UNSEEN = re.compile(r"<!--.*?-->|<(style|script)\b.*?</\1\s*>", re.S | re.I)
_OPENS = r"\{\{c[\d,]+::"
_FORMULA = rf"\\\((?:(?!{_OPENS}|\\\)).)*\\\)|\\\[(?:(?!{_OPENS}|\\\]).)*\\\]"  # MathJax with no deletion in it
# The innermost deletion. As for Anki, a "}}" in a formula doesn't end one that began before it. (In [$]…[/$] it does.)
_CLOZE = re.compile(
    r"\{\{c([\d,]+)::((?:" + _FORMULA + r"|(?!" + _OPENS + r"|\}\}|\\\(.*?\\\)|\\\[.*?\\\]).)*)\}\}", re.S
)
_IMAGE = re.compile(r"<img\b[^>]*>|<svg\b.*?</svg\s*>", re.S | re.I)
_SOUND = re.compile(r"\[sound:[^\]]*\]|<(audio|video)\b.*?</\1\s*>", re.S | re.I)
_BREAK = re.compile(r"</?(?:br|div|p|li|ul|ol|tr|td|th|table|h\d|hr|blockquote|pre)\b[^>]*>", re.I)
_TAG = re.compile(r"<[^>]*>")
_MATH = re.compile(r"\\[()\[\]]|\[/?(?:latex|\$\$?)\]")
_REPEATED = re.compile(r"(\[(?:Image|Sound)\])(?: \1)+")


def starts(col, cards: list[int]) -> dict[int, str]:
    """By card id."""
    if not cards:
        return {}
    rows = col.db.all(
        "select c.id, c.ord, n.mid, n.flds from cards c join notes n on n.id = c.nid "
        f"where c.id in ({','.join(str(int(cid)) for cid in cards)})"
    )
    return {cid: _question(col.models.get(mid), order, fields.split("\x1f")) for cid, order, mid, fields in rows}


def _question(notetype: dict | None, order: int, fields: list[str]) -> str:
    shown = " ".join(_on_front(notetype, order, fields)) if notetype else ""
    text = " ".join(shown.split()) or plain(fields[0]) or NOTHING
    text = _REPEATED.sub(r"\1", text)
    return _cut(text)


def _cut(text: str) -> str:
    """No longer than LONGEST, and ended at a word where there are any. The page doesn't cut it: a phone's WebKit gets
    the height of clamped lines wrong in more places than one."""
    room = LONGEST
    for at, char in enumerate(text):
        room -= 2 if unicodedata.east_asian_width(char) in "WF" else 1
        if room < 0:
            words = text[:at].rsplit(" ", 1)[0]
            return (words if len(words) > at // 2 else text[:at]).rstrip() + "…"
    return text


def _on_front(notetype: dict, order: int, fields: list[str]) -> list[str]:
    """What each field on the front of that card says there, in its order."""
    clozes = notetype.get("type") == CLOZE_TYPE
    templates = notetype["tmpls"]
    template = templates[0 if clozes or order >= len(templates) else order]
    texts = {f["name"]: text for f, text in zip(notetype["flds"], fields)}
    out: dict[str, str] = {}
    for tag in _FIELD.findall(_UNSEEN.sub("", template.get("bqfmt") or template["qfmt"])):
        *filters, name = (part.strip() for part in tag.split(":"))
        if name in NO_FIELDS or out.get(name, SOUND) != SOUND or not texts.get(name):
            continue  # (one that was only read aloud so far may still be shown)
        cloze = "cloze" in filters
        if "hint" in filters or ("type" in filters and not cloze):
            continue  # (there to be opened, or typed: the answer)
        if any(f.startswith("tts ") for f in filters):
            out[name] = SOUND
        else:
            out[name] = plain(_hidden(texts[name], order + 1) if cloze else texts[name])
    return list(out.values())


def _hidden(text: str, number: int) -> str:
    """The field on the card of that cloze: its deletions as gaps, the others as they are. "" of a field that has none
    of them, which shows nothing on that card. (An occlusion's shapes are drawn over its image: no text either.)"""
    asked = False

    def one(m: re.Match) -> str:
        nonlocal asked
        said, _, hint = m[2].partition("::")
        if said.startswith("image-occlusion:"):
            return ""
        if str(number) not in m[1].split(","):
            return said
        asked = True
        return f"[{hint}]" if hint else GAP

    while _CLOZE.search(text):
        text = _CLOZE.sub(one, text)
    return text if asked else ""


def plain(text: str) -> str:
    """HTML as one line of text, its images and sounds named."""
    text = _IMAGE.sub(f" {IMAGE} ", _UNSEEN.sub(" ", text))
    text = _BREAK.sub(" ", _SOUND.sub(f" {SOUND} ", text))
    return " ".join(_MATH.sub("", html.unescape(_TAG.sub("", text))).split())
