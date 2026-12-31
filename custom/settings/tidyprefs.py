"""Anki's own settings pages, fitted to a phone (`tidy_prefs`; General › Redesigned Parts).

On Preferences' form, before its pages become lists (prefswindow): rows that do nothing on iOS, or that one of the kit's
pages already sets, are hidden, long names get iOS-length ones, and the sync server's rows show once it is switched on.
Nothing is removed: Anki still saves every hidden setting as it was, and a hidden switch that is on stays in view, so it
can be turned off.

Names are changed only in English. A widget an update renamed is skipped.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import on
from ..core import guard
from . import unseen

logger = logging.getLogger(__name__)

# nothing on iOS: one drawing engine, updates come with the IPA, no window sizes, no LaTeX, no paste-as-PNG or Shift key
# without a computer's clipboard
IDLE = (
    "video_driver",
    "video_driver_label",
    "check_for_updates",
    "resetWindowSizes",
    "render_latex",
    "styleComboBox",
    "styleLabel",
    "include_beta_releases",  # (Anki's fork's own)
)
# --- what one of the kit's pages sets ---
# Cards › Hide in Reviews
BARS = {"hide_top_bar": "topBarComboBox", "hide_bottom_bar": "bottomBarComboBox"}
AUDIO = ("showPlayButtons", "interrupt_audio")
TIMEBOX = ("label_30", "timeLimit")  # Answer Bar › Timebox
COUNTS = "showProgress"  # Answer Bar › Due Counts
SCALE = ("uiSizeLabel", "uiScale")  # Appearance › Text Size, which draws no stray lines (textsize.py)
BACKUPS = ("minutes_between_backups", "label_7")  # Start and Sync › Back Up Every (`battery`)

NAMES = {
    "label_9": "Language",
    "check_for_addon_updates": "Check for Add-on Updates",
    "uiSizeLabel": "Interface Size",
    "reduce_motion": "Reduce Motion",
    "minimalist_mode": "Minimalist Mode",
    "hide_top_bar": "Hide Top Bar in Reviews",
    "hide_bottom_bar": "Hide Bottom Bar in Reviews",
    "label_23": "Next Day Starts",
    "label_24": "Learn Ahead Limit",
    "label_30": "Timebox Limit",
    "showPlayButtons": "Show Play Buttons",
    "interrupt_audio": "Stop Audio When Answering",
    "showProgress": "Show Remaining Count",
    "showEstimates": "Show Next Review Times",
    "spacebar_rates_card": "Space and Enter Answer",
    "pastePNG": "Paste Images as PNG",
    "paste_strips_formatting": "Paste as Plain Text",
    "deck_label": "Default Deck",
    "search_text_label": "Default Search",
    "ignore_accents_in_search": "Ignore Accents in Search",
    "syncMedia": "Sync Audio and Images",
    "syncOnProgramOpen": "Sync on Open and Close",
    "autoSyncMedia": "Sync Media Periodically",
    "fullSync": "One-Way Sync Next Time",
    "label_2": "Network Timeout",
    "label": "Self-Hosted Server",
    "label_7": "Minutes Between Backups",
    "label_3": "Daily Backups",
    "label_5": "Weekly Backups",
    "label_6": "Monthly Backups",
}
TITLES = {
    "uiGroup": "Interface",
    "distractionsGroup": "Display",
    "groupBox_5": "Sync",
    "preferences_answer_keys": "Keyboard Answer Keys",
}
TEXTS = {
    "backup_explanation": "Older backups are removed over time to free up space.",
    "openBackupFolder": "To restore or share a backup, go to Phone › Start and Sync.",
    "label_4": "Pictures and audio aren't included in these backups.",
}
# the rows of the sync server on Kioku's Advanced page that show while it runs
SERVER = (
    "listen",
    "port",
    "username",
    "password",
    "new_password",
    "copy",
    "use_here",
    "storage",
    "delete",
    "status",
)


def _english() -> bool:
    try:
        import anki.lang

        return str(anki.lang.current_lang or "en").lower().startswith("en")
    except Exception:
        return True


def _hide(form: Any, names: tuple[str, ...]) -> None:
    for name in names:
        w = getattr(form, name, None)
        if w is not None:
            w.setVisible(False)


@guard.safe(None)
def sync_server(prefs: Any) -> None:
    """Kioku's Advanced page: the sync server's rows follow its switch, as iOS's do."""
    tab = unseen.advanced(prefs)
    server = getattr(tab, "server", None)
    if server is None:
        return
    from aqt.qt import QFormLayout, QLabel, qconnect

    if _english():
        _name_advanced(tab, server)
    parts = [w for w in (getattr(server, name, None) for name in SERVER) if w is not None]
    parts += [w for w in server.box.findChildren(QLabel) if w not in parts]
    for form in server.box.findChildren(QFormLayout):
        for row in range(form.rowCount()):
            for role in (QFormLayout.ItemRole.LabelRole, QFormLayout.ItemRole.FieldRole):
                item = form.itemAt(row, role)
                if item is not None and item.widget() is not None and item.widget() not in parts:
                    parts.append(item.widget())

    def follow(_on: bool = False) -> None:
        # (by the switch itself: Kioku has already put it back, silently, when its question was answered No)
        shown = server.enabled.isChecked()
        for w in parts:
            try:
                w.setVisible(shown)
            except RuntimeError:
                pass

    follow()
    qconnect(server.enabled.toggled, follow)


def _name_advanced(tab: Any, server: Any) -> None:
    from aqt.qt import QLabel

    server.box.setTitle("Sync Server")
    for part, name, text in (
        (server, "enabled", "Run on This Device"),
        (server, "copy", "Copy Address"),
        (server, "use_here", "Use for This Profile"),
        (server, "delete", "Delete Server Data…"),
        (getattr(tab, "gamepad", None), "enabled", "Use Game Controllers"),
        (getattr(tab, "background", None), "enabled", "Keep Running in the Background"),
    ):
        w = getattr(part, name, None)
        if w is not None:
            w.setText(text)
    box = getattr(getattr(tab, "background", None), "box", server.box)
    for label in box.findChildren(QLabel):
        if label.text().startswith("iOS pauses Kioku"):
            label.setText(
                "Lets add-ons such as AnkiConnect keep answering. Kioku asks for location access to "
                "stay active, never stores your location, and uses some battery."
            )
            break


@guard.safe(None)
def prepare(prefs: Any) -> None:
    """On Preferences' form, before its pages become lists."""
    if not on("tidy_prefs"):
        return
    _leave_out(prefs.form)
    if _english():
        _name(prefs, prefs.form)
    sync_server(prefs)  # (or once that page is made: unseen.Advanced)


def _leave_out(form: Any) -> None:
    _hide(form, IDLE)
    for name, choice in BARS.items():
        box = getattr(form, name, None)
        if box is not None and not box.isChecked():
            _hide(form, (name, choice))
    if not on("card_audio"):
        _hide(form, AUDIO)
    if on("battery"):
        _hide(form, BACKUPS)
    if on("bottombar"):
        _hide(form, TIMEBOX)
        counts = getattr(form, COUNTS, None)
        if counts is not None and counts.isChecked():
            _hide(form, (COUNTS,))
    scale = getattr(form, SCALE[1], None)
    if scale is not None and callable(getattr(scale, "value", None)) and scale.value() == 100:
        _hide(form, SCALE)


def _name(prefs: Any, form: Any) -> None:
    from aqt.qt import QLabel, QLineEdit

    from . import onelist

    for name, text in {**NAMES, **TEXTS}.items():
        w = getattr(form, name, None)
        if w is not None and w.text():
            w.setText(text)
    for name, text in TITLES.items():
        w = getattr(form, name, None)
        if w is not None and w.title():
            w.setTitle(text)
    if onelist.wanted():  # (one row under a header of its own; Backups' header is over the kit's rows)
        where = getattr(form, "openBackupFolder", None)
        if where is not None:
            where.setText("To restore or share a backup, choose Restore or Share above.")
        for name in ("generalGroup", "updatesGroup", "groupBox_8"):
            w = getattr(form, name, None)
            if w is not None:
                w.setTitle("")
    # (long switches: Kioku moved their text to a label beside them, which knows its switch)
    for label in [] if unseen.unseen(prefs) else prefs.findChildren(QLabel):
        button = getattr(label, "_button", None)
        renamed = NAMES.get(button.objectName()) if button is not None else None
        if renamed:
            label.setText(renamed)
    deck = getattr(form, "useCurrent", None)
    if deck is not None and deck.count() == 2:
        deck.setItemText(0, "Current Deck")
        deck.setItemText(1, "Based on Note Type")
    server = getattr(form, "custom_sync_url", None)
    if server is not None:
        server.setPlaceholderText("None")
    keys = getattr(form, "preferences_answer_keys", None)
    for field in keys.findChildren(QLineEdit) if keys is not None else ():
        field.setPlaceholderText("None")  # (its long hint put each key on a second line)
