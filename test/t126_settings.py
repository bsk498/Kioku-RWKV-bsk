"""-126: Settings, what its review found: a question answered No puts the sync server's rows and the switch back, the
space under the bar is the bar style's in use, a choice that isn't taken leaves the page, and the Phone page by plain
widgets (Redesigned Parts > Settings off) takes every change. The page runs in Chromium (web94)."""
import sys

import ui39
import web94

import aqt.utils
from aqt.qt import QComboBox

import kioku.custom as kc
from kioku.custom.config import settings
from kioku.custom.review import barsettings
from kioku.custom.settings import controls, webprefs

failed = []
count = 0


def check(name, ok, *more):
    global count
    count += 1
    print(("ok   " if ok else "FAIL ") + name, *more, flush=True)
    if not ok:
        failed.append(name)


web94.FakeWeb.motion = "reduce"
b = web94.Bench(settings={"bar_style": "capsule"})
p = b.open()
phone = p.kioku_nav.phone
asked = []
aqt.utils.askUser = lambda *a, **k: asked.append(a) and False


def is_on(name):
    return b.row(name).locator(".sw.on").count() == 1


# --- a switch whose question is answered No
b.tap("General")
server = p.kioku_advanced.server
before = b.rows()
for name in ("Run on This Device", "Keep Running in the Background"):
    asked.clear()
    b.tap(name)
    check(f"{name}: No is asked for once, and the switch is off again on the page", len(asked) == 1 and not is_on(name), len(asked))
check("... and the server's rows stay away", not server.enabled.isChecked() and server.port.isHidden() and b.rows() == before,
      len(before), len(b.rows()))
b.back()

# --- Sizes
b.tap("Answer Bar")
b.tap("Sizes")
size = b.row("Size")
was = phone.widgets["bar_preset"].value()
size.locator("select").select_option(label=barsettings.PRESET_NAMES["custom"])
b.settle()
shown = size.locator(".pick > span").inner_text()
check("Custom, which only the rows under it make: the page shows the size in use again",
      phone.widgets["bar_preset"].value() == was and shown == barsettings.PRESET_NAMES[was], was, shown)


def space():
    return settings()["cap_bottom_padding_portrait"], settings()["bottom_padding_portrait"]


kc.config.save({"cap_bottom_padding_portrait": 16, "bottom_padding_portrait": 24})
phone.refresh({"cap_bottom_padding_portrait", "bottom_padding_portrait"})
phone.changed("bar_style", "classic")
b.host.changed()
b.settle()
field = b.row("Portrait")
now = field.locator("input").input_value()
check("Classic: Space Under the Bar shows Classic's", now == "24 px", now)
field.locator(".step i").last.tap()
b.settle()
check("... and + changes Classic's only", space() == (16, 25), space())
check("nothing failed", not b.host.web.errors, b.host.web.errors)
web94.stop()

# --- the Phone page by plain widgets
webprefs._s.update(host=None, test=False)
env = ui39.Env(settings={"ankimobile": False, "bar_style": "capsule"})
phone = env.preferences().kioku_phone
check("Redesigned Parts > Settings off: plain lists", phone.nav is None and isinstance(phone.widgets["bar_preset"], QComboBox))
applied = []
apply_change = controls.apply_change
controls.apply_change = lambda keys: (applied.append(keys), apply_change(keys))[1]
aqt.utils.askUser = lambda *a, **k: True


raised = []
sys.excepthook = lambda _t, e, _tb: raised.append(e)  # (what a tap's own slot raises)


def does(name, work, right):
    raised.clear()
    try:
        work()
    except AttributeError as e:
        raised.append(e)
    error = str(raised[0]) if raised else ""
    held = [k for k, w in phone.widgets.items() if w.signalsBlocked()]
    check(f"{name}, and every row still works", not error and right() and not held, error, held)
    for k in held:
        phone.widgets[k].blockSignals(False)


def picked(name):
    return phone.widgets[name].currentData()


does("another bar style", lambda: phone.changed("bar_style", "classic"), lambda: picked("bar_style") == "classic")
does("a size: Size says Custom", lambda: phone.widgets["size_button_height"].buttons.stepped.emit(1), lambda: picked("bar_preset") == "custom")
does("the counts dragged", lambda: phone.changed_all({"counts_at": "left"}), lambda: picked("counts_at_row") == "left")
applied.clear()
does("Reset All", phone.reset_all, lambda: applied and picked("bar_style") == kc.config.DEFAULTS["bar_style"]
     and picked("counts_at_row") == kc.config.DEFAULTS["counts_at"])
print(f"{count - len(failed)}/{count}")
sys.exit(bool(failed))
