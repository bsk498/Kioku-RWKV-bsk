"""-143: the kit's settings from one device to another by way of the collection, -145: without the top bar and the answer bar
unless the device that takes them wants those too (settings/handover.py,
settings/pages/devices.py). Settings is the web page with real taps, the collection Anki's real one: the copy is in its
configuration, which Anki syncs. Needs KIOKU_APP, KIOKU_REAL and Playwright.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undo130 import aqt, b, check, col, done, press, rt_rwkv, said  # noqa: E402

from kioku.custom import config as kit  # noqa: E402
from kioku.custom.config import DEFAULTS, save, settings  # noqa: E402
from kioku.custom.settings import handover, styles  # noqa: E402

asked, answer = [], [True]
aqt.utils.askUser = lambda text, *a, **k: asked.append(text) and False or answer[0]


class Rt:
    """Remaining Time: its own settings' code, over a store of the test's."""

    store = {}
    told = []

    class config:  # noqa: N801
        DEFAULTS = rt_rwkv.config.DEFAULTS
        get = staticmethod(lambda: rt_rwkv.config._checked({**rt_rwkv.config.DEFAULTS, **Rt.store}))
        save = staticmethod(lambda conf: Rt.store.update(conf))

    class addon:  # noqa: N801
        on_settings_saved = staticmethod(lambda keys: Rt.told.append(set(keys)))


styles._rt = lambda: Rt
check("every setting left out is a setting", handover.OWN <= DEFAULTS.keys() and handover.RT_OWN <= Rt.config.DEFAULTS.keys(),
      handover.OWN - DEFAULTS.keys(), handover.RT_OWN - Rt.config.DEFAULTS.keys())
check("a setting without a kind (None) is never carried", not [k for k, v in DEFAULTS.items() if v is None and k not in handover.OWN])

# --- the first device
phone_has = {"usage_bar": "cards", "usage_bar_2": "correct", "usage_bar_3": "minutes", "accent": "purple", "heat_span": "half",
             "cap_button_height": 52, "covers": {"1": "red"}, "heat_left_out": [1], "looks": {"classic": {
                 "button_height": 31, "bottom_padding": 3, "rt": {"bar_font_size": 15, "bar_x": 7}}}}
its_own = {"cap_bottom_padding": 11, "rwkv_threads": 2, "tone_night": 70, "drain_last": 4.5}
save({**phone_has, **its_own})
Rt.store = {"bar_font_size": 17, "bar_fields": ["done"], "bar_x": 9, "save_data": False}
b.open()
b.tap("General")
b.tap("Copy to Another Device")
check("its page", b.rows() == ["Last Saved", "Save This iPhone's Settings", "Use Saved Settings…", "Include Top Bar and Answer Bar"], b.rows())
check("nothing saved yet: said, and nothing to use", "None Yet" in b.row("Last Saved").inner_text(), b.row("Last Saved").inner_text())
b.tap("Use Saved Settings…")
check("... a tap on it does nothing", not asked)
b.tap("Save This iPhone's Settings")
sent = col.get_config(handover.KEY)
check("saved: in the collection, with what differs from the defaults", sent["kit"].items() >= {
    k: v for k, v in phone_has.items() if k != "looks"}.items() and sent["rt"] == {"bar_font_size": 17, "bar_fields": ["done"]}, sent)
check("... without the device's own", not (its_own.keys() & sent["kit"].keys())
      and sent["kit"]["looks"] == {"classic": {"button_height": 31, "rt": {"bar_font_size": 15}}}, sent["kit"].get("looks"))
check("... small", len(json.dumps(sent)) < 3000, len(json.dumps(sent)))
check("... and the page says when", "iPhone, Today" in b.row("Last Saved").inner_text(), b.row("Last Saved").inner_text())
check("... and what to do next", said and "Sync this device" in said[-1][0], said)

# --- the other device: the same collection, other settings
kit.reset()
save({"bar_style": "capsule", "cap_bottom_padding": 4, "tone_night": 90, "density": "roomy"})
b.host.prefs.kioku_nav.phone.show(set(DEFAULTS)) if hasattr(b.host, "prefs") else b.prefs.kioku_nav.phone.show(set(DEFAULTS))
Rt.store = {"bar_x": 60, "bar_opacity": 50}
before, rt_before = dict(settings()), dict(Rt.config.get())
handover.device = lambda: "iPad"
answer[0] = False
b.tap("Use Saved Settings…")
check("asks first, naming both, and says that the bars stay; No changes nothing", len(asked) == 1 and "iPad" in asked[0]
      and "iPhone" in asked[0] and "answer bar stay" in asked[0] and settings() == before and Rt.config.get() == rt_before, asked)
answer[0] = True
bars = {"usage_bar", "usage_bar_2", "usage_bar_3", "cap_button_height", "looks"}
b.tap("Use Saved Settings…")
now = settings()
check("Yes: the settings are the phone's, but for the bars", all(now[k] == v for k, v in phone_has.items() if k not in bars), now)
check("... the top bar and the answer bar are this device's still", bars <= handover.BARS and all(now[k] == before[k] for k in handover.BARS),
      {k: now[k] for k in handover.BARS if now[k] != before[k]})
check("... one Undo takes it back", press()[0] == ["Settings from iPhone undone"] and settings() == before and Rt.config.get() == rt_before, said)
Rt.told.clear()
b.tap("Include Top Bar and Answer Bar")
check("Include Top Bar and Answer Bar: on, and nothing else", settings() == {**before, "copy_bars": True})
before["copy_bars"] = True
b.tap("Use Saved Settings…")
check("... the question leaves the bars out of what stays", "stay" not in asked[-1], asked[-1])
now = settings()
check("... then all the settings are the phone's", all(now[k] == v for k, v in phone_has.items() if k != "looks"), now)
check("... what the phone had at its default too", now["density"] == DEFAULTS["density"], now["density"])
check("... this device's own stay", (now["cap_bottom_padding"], now["tone_night"], now["rwkv_threads"]) == (4, 90, 0))
conf = Rt.config.get()
check("... Remaining Time's as well, its place aside", (conf["bar_font_size"], conf["bar_fields"], conf["bar_opacity"], conf["bar_x"],
      conf["save_data"]) == (17, ["done"], 100, 60, True) and Rt.told == [{"bar_font_size", "bar_fields", "bar_opacity"}], conf, Rt.told)
check("one Undo takes all of it back", press()[0] == ["Settings from iPhone undone"] and settings() == before
      and Rt.config.get() == rt_before, said)

# --- which settings are the bars'
import re  # noqa: E402

from kioku.custom.settings.pages import bars as bars_page  # noqa: E402

with open(bars_page.__file__, encoding="utf-8") as f:
    rows = {k for k in re.findall(r'"(\w+)"', f.read()) if k in DEFAULTS}
from kioku.custom.review import barsettings  # noqa: E402

rows |= {k for group in barsettings.SIZE_ROWS.values() for k in group} | {"cap_" + k for group in barsettings.SIZE_ROWS.values() for k in group}
rows &= DEFAULTS.keys()
check("every row of Settings › Top Bar and Answer Bar is", len(rows) > 40 and rows <= handover.BARS | handover.OWN, len(rows), rows - handover.BARS - handover.OWN)
check("... and Join the Answer Bar, which changes its shape", "rt_join" in handover.BARS)
others = {"accent", "density", "covers", "page_tint", "heat_list", "swipe_grade", "card_font", "card_zoom", "auto_sync", "text_size", "rt_look"}
check("... and nothing of the others", not others & handover.BARS and others <= DEFAULTS.keys(), others & handover.BARS)

# --- copies that aren't as they should be
phone = b.prefs.kioku_nav.phone
col.set_config(handover.KEY, {"from": "iPhone", "at": 1, "kit": {"accent": 5, "covers": "x", "unknown": 1, "usage_bar": "cards"}})
handover.use(handover.found(), phone)
now = settings()
check("another kind of value, or a setting this version doesn't know: left out", now["accent"] == DEFAULTS["accent"]
      and now["covers"] == {} and "unknown" not in now and now["usage_bar"] == "cards")
check("the defaults stay as they are", DEFAULTS["covers"] == {} and DEFAULTS["heat_left_out"] == [])
# --- Redesigned Parts › Settings off: a menu in place of the page
from kioku.custom.settings.pages import devices  # noqa: E402
from kioku.custom.ui import menus  # noqa: E402

shown, changed = [], []
keep, menus.show = menus.show, lambda _parent, rows, *_a, **_k: shown.append(rows)
save({"copy_bars": False})
devices._open(type("Phone", (), {"nav": None, "scroll": None, "changed": staticmethod(lambda *a: changed.append(a))}))
menus.show = keep
last = shown[0][-1]
last[1]()
check("as a menu it has the switch too", [r[0] for r in shown[0]] == ["Save This Device's Settings", "Use Saved Settings…", "Include Top Bar and Answer Bar"]
      and last[2] is False and changed == [("copy_bars", True)], shown, changed)

for junk in ("x", [], {"kit": 3}):
    col.set_config(handover.KEY, junk)
    check(f"no copy in {junk!r}", handover.found() is None)
check("nothing failed", not b.host.web.errors, b.host.web.errors)
done()
