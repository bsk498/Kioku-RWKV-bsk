"""A theme change without the work that changes nothing (Phone › General › Quick Theme Change, `quick_theme`).

Dark Mode, Preferences › Appearance › Theme and a sunset all end in Anki's `ThemeManager.apply_style`: a new Fusion
style for the whole app, for which Qt unpolishes and polishes every widget in every window, then the palette, then the
app's style sheet, every widget again. Between light and dark the new style is the same one, so the first step is left
out (a third to a half of the time with Preferences open). A change of Preferences › Appearance › Style still makes
the new one.

Anki's `set_theme` also starts another repeating timer that follows the system's theme, each time; here it applies the
style alone. Theme › Follow System: Anki asks iOS every 5 minutes; here also as Kioku comes to the front and when iOS
reports the change, so the switch at sunset shows at once.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import guard, patch
from ..core.state import watch_front
from .timers import later

_keep_style = False  # while a change of light and dark alone is applied


def _same_style(manager: Any) -> bool:
    """This apply_style() changes light and dark only."""
    import aqt

    try:
        current = manager._current_widget_style
        return current is not None and bool(manager._default_style) and current == aqt.mw.pm.get_widget_style()
    except Exception:
        return False


@guard.safe(None)
def _follow(*_args: Any) -> None:
    """Theme › Follow System: a look at iOS's appearance now."""
    import aqt
    from aqt.theme import Theme, theme_manager

    pm = getattr(aqt.mw, "pm", None)
    if pm is not None and on("quick_theme") and pm.theme() == Theme.FOLLOW_SYSTEM:
        # (after the event that asked; apply_style returns at once when nothing changed)
        later(0, theme_manager.apply_style)


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state == Qt.ApplicationState.ApplicationActive:
        _follow()


def _watch() -> None:
    from aqt.qt import QGuiApplication

    watch_front(_app_state)
    signal = getattr(QGuiApplication.styleHints(), "colorSchemeChanged", None)
    if signal is not None:
        signal.connect(_follow)


def install() -> None:
    from aqt import gui_hooks
    from aqt.main import AnkiQt
    from aqt.theme import ThemeManager, theme_manager

    from ..core import compat
    from ..review.askonce import instead

    missing = compat.missing(ThemeManager, "apply_style", "_apply_style", "_current_widget_style", "_default_style")
    if missing:
        raise RuntimeError("Anki's theme manager changed: " + ", ".join(missing))

    @patch.around(ThemeManager, "apply_style")
    def apply_style(plain: Any, self: Any) -> Any:
        global _keep_style
        _keep_style = on("quick_theme") and _same_style(self)
        try:
            return plain(self)
        finally:
            _keep_style = False

    @patch.around(ThemeManager, "_apply_style")
    def apply_sheet(plain: Any, self: Any, app: Any) -> Any:
        if not _keep_style:
            return plain(self, app)
        with instead(app, "setStyle", lambda *_a, **_k: None):
            return plain(self, app)

    @patch.around(AnkiQt, "set_theme")
    def set_theme(plain: Any, self: Any, theme: Any) -> None:
        if not on("quick_theme"):
            plain(self, theme)
            return
        self.pm.set_theme(theme)
        theme_manager.apply_style()

    gui_hooks.main_window_did_init.append(_watch)
