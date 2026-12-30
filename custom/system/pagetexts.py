"""Anki's texts for a page, sent once instead of twice (`window_process`, on; no row).

Every page of Anki's own (Statistics, Deck Options, the editor...) asks for its texts as it opens. They come as the
app's language and as the one to fall back on, 155 kB each, and in English both are the same; the page reads and joins
them.
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache, wraps
from typing import Any

from ..config import on
from ..core.start import after_backend

logger = logging.getLogger(__name__)


@lru_cache(maxsize=8)
def once(answer: bytes) -> bytes:
    """The same answer, with a text that has come before left empty."""
    from anki.generic_pb2 import Json

    found = json.loads(Json.FromString(answer).json)
    texts = found["resources"]
    fewer = [text if texts.index(text) == i else "" for i, text in enumerate(texts)]
    if fewer == texts:
        return answer
    return Json(json=json.dumps({**found, "resources": fewer}, ensure_ascii=False).encode()).SerializeToString()


def _patch() -> None:
    from aqt import mediasrv

    ask = mediasrv.post_handlers["i18nResources"]  # (a table's entry: not for patch.around)

    @wraps(ask)
    def texts() -> Any:
        answer = ask()
        try:
            return once(answer) if on("window_process") and isinstance(answer, bytes) else answer
        except Exception:
            logger.exception("a page's texts")
            return answer

    mediasrv.post_handlers["i18nResources"] = texts


def install() -> None:
    after_backend("a page's texts once", _patch)
