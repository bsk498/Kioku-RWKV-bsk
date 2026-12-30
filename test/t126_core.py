"""-126: Reset All to Defaults (custom.reset) puts the settings back and keeps what was done once: a Remaining Time deleted in Add-ons
stays away at the next start, and its place on the screen isn't chosen again.

    KIOKU_APP=… python3 t126_core.py
"""
import json
import os
import shutil
import sys
import tempfile
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS, COUNT = [], [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402

env = ui39.Env()
from aqt.addons import AddonManager  # noqa: E402

import kioku.custom as kit  # noqa: E402
from tools.ipa import kit as ipa_kit  # noqa: E402
from kioku.custom.rwkv import rtbox  # noqa: E402
from kioku.custom.system import builtin  # noqa: E402

root = tempfile.mkdtemp()
folder = os.path.join(root, "addons21")
os.makedirs(folder)
ipa_kit.add_addon(root, os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv"))
was, builtin.HERE = builtin.HERE, os.path.join(root, "addons", "rt_rwkv")


class Manager(AddonManager):
    def __init__(self):
        self.mw = types.SimpleNamespace(pm=types.SimpleNamespace(addonFolder=lambda: folder))


# --- the add-on that comes with the app ------------------------------------------------------------------------------
kit.config.save({"rt_built_in": 0, "rt_placed": False})
m, there = Manager(), os.path.join(folder, "rt_rwkv")
builtin.ensure(m)
check("the first start puts Remaining Time among the add-ons", os.path.exists(os.path.join(there, "__init__.py")))
shutil.rmtree(there)
builtin.ensure(m)
check("deleted there, it stays away", not os.path.exists(there))
kit.config.save({"left_handed": True, "button_height": 51})
kit.config.reset()
changed = {k for k, v in kit.config.settings().items() if v != kit.config.DEFAULTS.get(k)}
check("Reset puts every setting back", not changed - {"rt_built_in", "rt_placed"}, changed)
builtin.ensure(m)
check("... and the deleted add-on still stays away", not os.path.exists(there))

# --- the add-on that carried fixes to older apps ----------------------------------------------------------------------
for name, package in (("kioku_patch", "kioku_patch"), ("123456", "kioku_patch"), ("mine", "mine")):
    os.makedirs(os.path.join(folder, name))
    with open(os.path.join(folder, name, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"package": package, "name": name, "mod": 1}, f)
builtin.ensure(m)
check("Kioku Patch is taken out at the start, and nothing else", sorted(os.listdir(folder)) == ["123456", "mine"], os.listdir(folder))

# --- its place in landscape, chosen once -----------------------------------------------------------------------------
conf = {"bar_region_landscape": "top-left"}
rt = types.SimpleNamespace(config=types.SimpleNamespace(get=lambda: dict(conf), save=conf.update))
addon, rtbox.addon = rtbox.addon, lambda: rt
rtbox.first_place()
check("the first start moves its box to the bottom", conf["bar_region_landscape"] == "bottom-center", conf)
conf["bar_region_landscape"] = "top-right"  # in its own settings
kit.config.reset()
rtbox.first_place()
check("... Reset leaves the place chosen since", conf["bar_region_landscape"] == "top-right", conf)

rtbox.addon, builtin.HERE = addon, was
shutil.rmtree(root)
print(f"\n{COUNT[0] - len(FAILS)} of {COUNT[0]} checks passed" + (f"; failed: {FAILS}" if FAILS else ""))
sys.exit(1 if FAILS else 0)
