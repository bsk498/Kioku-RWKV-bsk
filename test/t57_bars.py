"""-57: with the iOS page look, the deck list's and overview's bottom bar is always
closed and the page carries the capsules; without it, as before.
python3 test/t57_bars.py custom"""
import os, sys, types
kit = os.path.abspath(sys.argv[1])
aqt = types.ModuleType("aqt"); aqt.mw = None
sys.modules["aqt"] = aqt
sys.path.insert(0, os.path.dirname(kit))
import importlib
name = os.path.basename(kit)
custom = importlib.import_module(name)
state = {}
custom.config.settings = lambda: {**custom.config.DEFAULTS, **state}
saved = []
custom.config.save = lambda v: (saved.append(v), state.update(v))
deckbar = importlib.import_module(name + ".bars.deckbar")
capsules = importlib.import_module(name + ".decks.capsules")
ok = total = 0
def check(n, c):
    global ok, total
    total += 1; ok += bool(c); print(("ok   " if c else "FAIL ") + n)
state.update(ios_pages=True, empty_bars=[])
check("iOS pages: both bars closed", deckbar._empty_bars() == {"deck list", "overview"})
check("iOS pages: overview page gets the capsules", capsules.wanted("overview") and capsules.wanted("deck list"))
deckbar._set_empty("overview", False)
check("iOS pages: nothing saved when a check would reopen", saved == [])
state.update(ios_pages=False, empty_bars=["overview"])
check("page look off: stored state as before", deckbar._empty_bars() == {"overview"})
print(f"{ok}/{total}"); sys.exit(ok != total)
