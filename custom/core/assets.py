"""The style and script the pages get: read from web/, and without what is only for whoever reads them.

A page's CSS and JavaScript are files of their own under web/ (web/review/swipegrade.js is review/swipegrade.py's), so
an editor and `node --check` know what they are. What Python has to put in is a name between double underscores, a
valid word in both languages: `script("review/swipegrade.js", CONFIG=config())` puts the value in as JSON where the
file says `__CONFIG__`, `style("review/bottombar.css", PAD=14)` as it is where the file says `__PAD__px`. A value left
out, or one the file doesn't have, is an error at once, not a page that looks wrong.

Comments and indentation are taken out once per text, so the sources say as much as they like and WebKit gets only what
does something. Careful by design: whole /* */ comments in CSS, and in scripts only lines that are nothing but a //
comment. Nothing is renamed or joined.
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../Kioku.app/app/kioku/custom
WEB = os.path.join(KIT, "web")

_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_LINE_START = re.compile(r"\n\s*")
_VALUE = re.compile(r"__([A-Z][A-Z0-9_]*?)__")


@lru_cache(maxsize=256)
def css(text: str) -> str:
    return _LINE_START.sub("\n", _CSS_COMMENT.sub("", text)).strip()


@lru_cache(maxsize=256)
def js(text: str) -> str:
    lines = (line.strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line and not line.startswith("//"))


@lru_cache(maxsize=256)
def _text(name: str) -> str:
    with open(os.path.join(WEB, *name.split("/")), encoding="utf-8") as f:
        text = f.read()
    return css(text) if name.endswith(".css") else js(text)


def as_js(value: object) -> str:
    """value as JSON that may stand in a page's <script>."""
    return json.dumps(value).replace("</", "<\\/")


def load(name: str, **values: object) -> str:
    """web/<name> as the page gets it, its __VALUE__s put in: as JSON in a script, as they are in a style."""
    text = _text(name)
    wanted = set(_VALUE.findall(text))
    if wanted != set(values):
        raise ValueError(f"{name}: the file has {sorted(wanted)}, given were {sorted(values)}")
    put = as_js if name.endswith(".js") else str
    return _VALUE.sub(lambda m: put(values[m[1]]), text) if values else text


def style(name: str, **values: object) -> str:
    return f"<style>{load(name, **values)}</style>"


def script(name: str, **values: object) -> str:
    return f"<script>{load(name, **values)}</script>"
