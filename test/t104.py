"""-104, from the phone's logs of -101: whose a tap is (floatviews.Native.touched), Anki's new editor in Browse (editorahead,
quietsaves), the history check once per build (history).
"""
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
import aqt.editor  # noqa: E402
from aqt import gui_hooks  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import guard  # noqa: E402
from kioku.custom.bars import floating, floatviews  # noqa: E402
from kioku.custom.browse import editorahead  # noqa: E402
from kioku.custom.system import history  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


class V:
    """A view of iOS's."""

    def __init__(self, name, parent=None):
        self.objc_class, self.parent = types.SimpleNamespace(name=name), parent


def touched(hit, web):
    n = floatviews.Native.__new__(floatviews.Native)
    n.Point = lambda x, y: (x, y)
    n.parent = lambda v: v.parent
    n.same = lambda a, b: a is b
    return n.touched(types.SimpleNamespace(hitTest_withEvent_=lambda p, e: hit), web, 1, 1)


def try_touched(tag):
    window = V("QUIView")
    web = V("WKWebView", window)
    scroll = V("WKScrollView", web)
    check(f"{tag}: a tap on the page is the page's", touched(V("WKContentView", scroll), web) == (True, "WKContentView"))
    check(f"{tag}: a plain view in the page: the page's as well (-105)", touched(V("UIView", scroll), web) == (True, "UIView"))
    check(f"{tag}: another view's tap", touched(V("UIView", V("QUIView", window)), web) == (False, "UIView in QUIView in QUIView"))
    check(f"{tag}: no view at all", touched(None, web) == (False, "nothing"))


def try_upright(tag):
    """-105: the main screen upright is laid out as with the switch off, a review isn't."""
    calls = []
    kept = {k: vars(floating._s)[k] for k in ("on", "native", "noted")}
    state, views, top, stop = aqt.mw.state, floating._views, floating._safe_top, floating.stop
    floating._views = lambda: calls.append("placed") or None
    floating.stop = lambda: (calls.append("stopped"), vars(floating._s).update(on=False))
    kit.config.save({"page_behind": True, "bar_style": "capsule"})
    vars(floating._s).update(native=object(), broken="", noted=False)
    try:
        for clock, now, was_on, want in ((59, "deckBrowser", True, "stopped"), (59, "overview", True, "stopped"), (59, "deckBrowser", False, ""),
                                         (59, "review", False, "placed"), (0, "deckBrowser", False, "placed")):
            calls.clear()
            floating._safe_top = lambda _c=clock: _c
            aqt.mw.state = now
            vars(floating._s).update(on=was_on, key=None)
            gui_hooks.state_did_change(now, "")
            check(f"{tag}: {now}, clock {clock}, {'on' if was_on else 'off'}: {want or 'left alone'}", (calls[:1] or [""]) == [want], calls)
    finally:
        aqt.mw.state, floating._views, floating._safe_top, floating.stop = state, views, top, stop
        vars(floating._s).update(kept)


def try_editors(tag):
    """The hook, as Anki runs it, with the new editor (no `note`) and the old one."""
    guard._caught.clear()
    new = aqt.editor.NewEditor.__new__(aqt.editor.NewEditor)
    new.mw, new.addMode, new.web = aqt.mw, False, object()
    new.editorMode = aqt.editor.EditorMode.BROWSER
    gui_hooks.editor_did_load_note(new)
    check(f"{tag}: Browse's new editor: no error caught", not guard._caught, dict(guard._caught))
    before = {k: list(v) for k, v in editorahead._plan.opened.items()}
    old = type("Old", (types.SimpleNamespace,), {})(mw=aqt.mw, addMode=True, web=object(),  # (its own class: weak references, as to an editor)
                                                    editorMode=aqt.editor.EditorMode.ADD_CARDS, note=types.SimpleNamespace(mid=4711))
    gui_hooks.editor_did_load_note(old)
    after = editorahead._plan.opened.get(aqt.mw.state, [])
    check(f"{tag}: the other editor is still counted", after and after[-1][1] == 4711 and not guard._caught, before, after, dict(guard._caught))


guard.wrap_hooks()
try_touched("the kit")
try_upright("the kit")
try_editors("the kit")

# --- the history check, once for each build ----------------------------------------------------------------------
folder = tempfile.mkdtemp()


def try_history(tag):
    path = os.path.join(folder, history.FILE)
    if os.path.exists(path):
        os.remove(path)
    aqt.mw.pm.profileFolder = lambda: folder

    def start():
        kept = history.History()
        kept.load()
        return kept

    def look(kept, rows):  # (a kept answer is compared with what a full read gives)
        return kept._check(None, "", lambda db, sql: [[1, 2]], rows)

    kept = start()
    check(f"{tag}: nothing kept: to be checked", not kept.checked)
    kept.entries["k"] = history.Entry([[1, 2]], n=1, hi=1, sig=None, cost=.5)
    look(kept, [[1, 2]])
    kept.save()
    kept = start()
    check(f"{tag}: the same build again: not checked again", kept.checked and "k" in kept.entries)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    data["checked"] = "an older build"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    kept = start()
    check(f"{tag}: a new build: checked once more", not kept.checked and "k" in kept.entries)
    look(kept, [[9, 9]])
    check(f"{tag}: a wrong answer still ends it", kept.off and not kept.entries)


try_history("the kit")

print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
