"""-36: the review ⋯ menu. Anki's own menu is built by the fork's real
Reviewer._contextMenu and _addMenuItems, then the kit's hooks run on it."""
import sys, types

import paths

paths.fakes(real_aqt=True)
import anki.lang
anki.lang.set_lang("en_US")
import aqt
from aqt.qt import QApplication, QMenu, QPoint, QWidget
from aqt.reviewer import Reviewer
from aqt.theme import Theme, theme_manager

app = QApplication.instance() or QApplication([])
from kioku import custom
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import uikit
from kioku.custom.core.state import is_night
from kioku.custom.bars import barstyle, darkmode
from kioku.custom.bars import barpages
from kioku.custom.review import cardtext, moremenu
from kioku.custom.review import awake
from kioku.custom.ui import menus

class Db:
    def execute(self, *a): pass
    def commit(self): pass
state = {"theme": Theme.LIGHT, "themes": [], "bars": 0, "screen": []}
def set_theme(theme):
    state["theme"] = theme; state["themes"].append(theme)
    theme_manager.night_mode = theme == Theme.DARK or (theme == Theme.FOLLOW_SYSTEM and state.get("phone_dark", False))
pm = types.SimpleNamespace(meta={custom.config.KEY: {"bar_tint": "slate"}}, db=Db(), _pickle=lambda m: b"", theme=lambda: state["theme"])
host = QWidget(); host.resize(393, 852)
host.flags = types.SimpleNamespace(all=lambda: [types.SimpleNamespace(label=n, index=i) for i, n in enumerate(("Red", "Orange", "Green", "Blue"), 1)])
aqt.mw = types.SimpleNamespace(pm=pm, app=app, state="review", set_theme=set_theme, screen=lambda: host.screen())
custom.core.start._backend_ready = True
barpages.redraw_bars = lambda: state.__setitem__("bars", state["bars"] + 1)
uikit.keep_screen_on = lambda keep: state["screen"].append(keep) or True
theme_manager.night_mode = False

ran = []
class FakeReviewer:
    """Enough of a Reviewer for the fork's own menu code: every method it names records its call."""
    def __init__(self):
        self.mw = host
        self.card = types.SimpleNamespace(user_flag=lambda: 2)
        self.auto_advance_enabled = False
        self.shown = 0
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return lambda *a, **k: ran.append(name)
    def showContextMenu(self): self.shown += 1
    def _contextMenu(self): return Reviewer._contextMenu(self)

def build(settings):
    pm.meta[custom.config.KEY] = dict(settings)
    r = FakeReviewer()
    m = QMenu(host)
    Reviewer._addMenuItems(r, m, Reviewer._contextMenu(r))
    stock = [a.text() if not a.isSeparator() else "—" for a in m.actions()]
    cardtext._menu(r, m); moremenu._menu(r, m)
    return r, m, stock
texts = lambda m: [a.text() if not a.isSeparator() else "—" for a in m.actions()]
def tap(m, text):
    a = next(a for a in m.actions() if a.text() == text)
    m.hide(); a.trigger()
    for _ in range(6): app.processEvents()
    from PyQt6.QtTest import QTest
    QTest.qWait(60)  # (-49: a row's work runs once the menu has gone)

r, m, stock = build({"bar_tint": "slate", "card_audio": True})
print("Anki's own:", len([t for t in stock if t != "—"]), "rows")
# Anki's list: 8 card rows, —, 5 note rows, —, 6 audio rows, Auto Advance
assert stock[8] == "—" and stock[14] == "—" and len(stock) == 22 and stock[0] == "Flag Card" and stock[15] == "Replay Audio", stock
CARD, NOTE, AUDIO = stock[0:8], stock[9:14], stock[15:21]
# (-70: with round menus A+ and A− are the rows' symbols, at the end as on every other row)
want = ["Larger Text", "Smaller Text", "Text Size 100%", "Keep Screen On", "Dark Mode", "—", "Card\t›",
        "Note\t›", "Audio\t›", "Auto Advance"]  # -63: Note › too, the three as one group
assert texts(m) == want, texts(m)
print("with the kit:", len([t for t in want if t != "—"]), "rows:", " | ".join(t.replace("\t", " ") for t in want))

# Card: its own list, Anki's functions, Back returns to the same menu
m.popup(QPoint(40, 300)); app.processEvents()
tap(m, "Card\t›")
card = menus._open[0]
# (-50: a list starts with its own name, not "‹  Back")
assert texts(card) == ["Card", "—", "Flag Card\t›", *CARD[1:]], texts(card)
del ran[:]; tap(card, "Bury Card"); assert ran == ["bury_current_card"], ran
m.popup(QPoint(40, 300)); tap(m, "Card\t›"); tap(menus._open[0], "Flag Card\t›")
flags = menus._open[0]
ticked = [a.text() for a in flags.actions() if a.isChecked()]
assert len([a for a in flags.actions() if a.isCheckable()]) >= 1 and len(ticked) == 1, texts(flags)
print("flag list:", [t for t in texts(flags) if t not in ("Flag Card", "—")], "ticked:", ticked)
tap(flags, "Flag Card"); assert texts(menus._open[0])[2] == "Flag Card\t›"
tap(menus._open[0], "Card"); app.processEvents()
assert m.isVisible() and r.shown == 0                       # the ⋯ menu itself, where it was
m.hide()
# Note (-63)
m.popup(QPoint(40, 300)); tap(m, "Note\t›")
note = menus._open[0]
assert texts(note) == ["Note", "—", *NOTE], texts(note)
del ran[:]; tap(note, NOTE[1]); assert ran == ["bury_current_note"], ran
# Audio
m.popup(QPoint(40, 300)); tap(m, "Audio\t›")
audio = menus._open[0]
assert texts(audio) == ["Audio", "—", *AUDIO], texts(audio)
del ran[:]; tap(audio, "Audio +5s"); assert ran == ["on_seek_forward"], ran

# the switch off: Anki's rows as they were, under the kit's five
r, m, stock = build({"bar_tint": "slate", "more_condense": False})
assert texts(m)[6:] == stock and texts(m)[:6] == want[:6]
# text size rows off: the two switches lead, then a separator
r, m, stock = build({"zoom_menu": False})
assert texts(m)[:4] == ["Keep Screen On", "Dark Mode", "—", "Card\t›"], texts(m)[:5]
# everything off
r, m, stock = build({"enabled": False}); assert texts(m) == stock

# Keep Screen On (While Reviewing off: the switch alone, as before -48)
r, m, stock = build({"bar_tint": "slate", "awake_review": False})
assert not next(a for a in m.actions() if a.text() == "Keep Screen On").isChecked()
tap(m, "Keep Screen On")
assert custom.config.on("keep_awake") and state["screen"] == [True]
r, m, stock = build(pm.meta[custom.config.KEY])
assert next(a for a in m.actions() if a.text() == "Keep Screen On").isChecked()
awake.apply(force=True); assert state["screen"] == [True, True]  # after a sync, on return to the front
awake.apply(); assert state["screen"] == [True, True]             # unchanged: iOS not asked again (-48)
tap(m, "Keep Screen On"); assert not custom.config.on("keep_awake") and state["screen"][-1] is False
awake.apply(force=True); assert len(state["screen"]) == 3       # off and ours no longer: left alone
# While Reviewing (-48): ticked during a review; unticking lets the screen lock (both off)
r, m, stock = build(dict(pm.meta[custom.config.KEY], awake_review=True))
assert next(a for a in m.actions() if a.text() == "Keep Screen On").isChecked()
tap(m, "Keep Screen On")
assert not custom.config.on("keep_awake") and not custom.config.on("awake_review") and state["screen"][-1] is False

# Dark Mode: from Slate, and back to Slate
assert barstyle.coloured() and not is_night()
r, m, stock = build(pm.meta[custom.config.KEY]); tap(m, "Dark Mode"); darkmode.finish_pending()
assert is_night() and barstyle.coloured() and state["theme"] == Theme.DARK  # (-85: Slate is a bar colour, kept)
bars = state["bars"]
assert custom.config.settings()["light_before"] == {"theme": Theme.LIGHT.value}
r, m, stock = build(pm.meta[custom.config.KEY])
assert next(a for a in m.actions() if a.text() == "Dark Mode").isChecked()
tap(m, "Dark Mode"); darkmode.finish_pending()
assert barstyle.coloured() and not is_night() and state["theme"] == Theme.LIGHT and state["bars"] == bars
# from plain Light (no Slate) and back to plain Light
pm.meta[custom.config.KEY] = {"bar_tint": "theme"}
darkmode.set_dark(True); darkmode.finish_pending(); assert state["theme"] == Theme.DARK
darkmode.set_dark(False); darkmode.finish_pending(); assert state["theme"] == Theme.LIGHT and not barstyle.coloured()
# from "follow the phone" on a light phone: back to following; on a dark phone: Light
state["theme"] = Theme.FOLLOW_SYSTEM; theme_manager.night_mode = False
darkmode.set_dark(True); darkmode.set_dark(False); darkmode.finish_pending(); assert state["theme"] == Theme.FOLLOW_SYSTEM
state["phone_dark"] = True
darkmode.set_dark(True); darkmode.set_dark(False); darkmode.finish_pending(); assert state["theme"] == Theme.LIGHT and not theme_manager.night_mode
# dark already when first used (nothing remembered): Light
pm.meta[custom.config.KEY] = {}; state["theme"] = Theme.DARK; theme_manager.night_mode = True
darkmode.set_dark(False); darkmode.finish_pending(); assert state["theme"] == Theme.LIGHT
print("t36: ok")
