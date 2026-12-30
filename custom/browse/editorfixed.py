"""An editor's page keeps the screen's width (no setting).

iOS zooms a page in on a field that takes the cursor while its text is under 16 points on the screen, unless the page
doesn't allow it. Anki's editor does, and Edit opens with the cursor in the first field. The zoomed page is wider than
the screen and moves sideways, and iOS leaves it so. Here no editor's page allows it (Add, Edit, Browse), as the top
bar and the kit's own pages don't: it is drawn at the one scale the interface size gives it (Kioku's
webscripts.ZOOM_JS, which starts from what the page says for 100%).

What is wider than the screen in a note stays within it: a long tag ends in … (it pushed the whole page wide, and its
own bin off the screen), and a table with a width of its own moves inside its field.

The zoom can't be tried without an iPhone, so what the first page of a session came to goes to the log. One that is
zoomed after all is logged too, and set back.
"""

from __future__ import annotations

import logging
import weakref
from typing import Any

from ..config import on
from ..core import assets, guard

logger = logging.getLogger(__name__)

LOOK_MS = 1200  # (the keyboard is up by then)
_logged = {"fine": 0, "zoomed": 0}


def fixed_js() -> str:
    return assets.load("browse/editorfixed.js", CSS=assets.load("browse/editorfixed.css"))


@guard.safe(None)
def _page(_buttons: list[str], editor: Any) -> None:
    """Before its note comes, and the cursor with it."""
    if on("enabled"):
        editor.web.eval(fixed_js())


@guard.safe(None)
def _loaded(editor: Any) -> None:
    if not on("enabled") or getattr(editor, "_kc_looking", False):
        return
    from aqt.qt import QTimer

    editor._kc_looking = True
    kept = weakref.ref(editor)

    @guard.safe(None)
    def look() -> None:
        e = kept()
        if e is not None:
            e._kc_looking = False
            if getattr(e, "web", None) is not None:  # (else closed meanwhile)
                e.web.evalWithCallback(assets.load("browse/editorlook.js"), lambda got: _told(got, kept()))

    QTimer.singleShot(LOOK_MS, look)


@guard.safe(None)
def _told(got: Any, editor: Any = None) -> None:
    if not isinstance(got, list) or len(got) != 5:
        return
    zoomed = abs(got[0] - 1) > 0.02 or got[3] > 1
    key = "zoomed" if zoomed else "fine"
    _logged[key] += 1
    if _logged[key] <= (3 if zoomed else 1):
        (logger.warning if zoomed else logger.info)(
            "an editor's page %s: %.2f times its size, %.0f of %.0f px across, from %.0f; the cursor in %s",
            "is zoomed" if zoomed else "is as wide as the screen",
            *got,
        )
    if zoomed and editor is not None:  # (no finger could undo it now)
        _put_back(editor)


def _put_back(editor: Any) -> None:
    from ..bars import floating

    n = floating._native()
    scroll = n.prop(editor.web.page()._web.webview, "scrollView")
    scroll.setZoomScale_(float(n.prop(scroll, "minimumZoomScale")))
    at = n.prop(scroll, "contentOffset")
    scroll.setContentOffset_(n.Point(0, float(at.y)))


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.editor_did_init_buttons.append(_page)
    gui_hooks.editor_did_load_note.append(_loaded)
