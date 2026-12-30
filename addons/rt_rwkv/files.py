"""The add-on's own files, in user_files (which Anki keeps when it updates an add-on).

A file is written beside its place and then moved there, so that an app ended in the middle of a write
leaves the old one whole; what can't be read counts as not there.
"""

from __future__ import annotations

import json
import os
from typing import Any

from .tasks import log

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
USER_FILES = os.path.join(HERE, "user_files")


def user_file(name: str) -> str:
    return os.path.join(USER_FILES, name)


def web_text(name: str) -> str:
    """A style sheet or script of the web folder."""
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


def read_text(path: str) -> str | None:
    """None when it isn't there or can't be read."""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except Exception:
        return None


def read_json(path: str) -> Any:
    """What the file holds, or None when it isn't there or can't be read."""
    try:
        return json.loads(read_text(path) or "")
    except Exception:
        return None


def write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    beside = path + ".tmp"
    with open(beside, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(beside, path)


def save_json(path: str, data: Any) -> None:
    save_text(path, json.dumps(data))  # (dumps is written in C; json.dump writes piece by piece in Python)


def save_text(path: str, text: str) -> None:
    """Failures (a full disk) are logged: nothing kept here is worth stopping a review for."""
    try:
        write_text(path, text)
    except Exception as e:
        log("saving", os.path.basename(path), "failed:", e)
