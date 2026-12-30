"""Change Notes: what each build changed, the newest five first, the rest behind View Older. Texts: whatsnew.py."""

from __future__ import annotations

from typing import Any

from .. import onelist

SHOWN = 5  # builds on the first page


def newest(page: Any, phone: Any) -> None:
    from ..whatsnew import WHATS_NEW

    _builds(page, WHATS_NEW[:SHOWN])
    if phone.nav is not None and len(WHATS_NEW) > SHOWN:
        page.section().nav("View Older", lambda: phone.go("Older Changes"))


def older(page: Any, _phone: Any) -> None:
    from ..whatsnew import WHATS_NEW

    page.note("Some settings have moved since these builds. Search in Preferences finds them.")
    _builds(page, WHATS_NEW[SHOWN:])


def _builds(page: Any, builds: list[tuple[str, list[tuple[str, str]]]]) -> None:
    one = onelist.wanted()
    for build, items in builds:
        card = page.section(build)
        for title, where in items:
            if one:  # (the texts name the kit's pages as they are without the one list: under Phone)
                where = where.replace("Settings › Phone › ", "Settings › ").replace("Phone › ", "Settings › ")
            card.note_row(title, where)
