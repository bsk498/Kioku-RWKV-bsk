"""What the kit does to Anki and Kioku, written down, so that two versions of it can be compared.

    python3 snapshot.py OUT.json            # of the kit beside this folder
    python3 snapshot.py --diff A.json B.json

For a rewrite that is meant to change nothing, and for a new Kioku: which of Anki's functions are patched and by what, who
listens to which hook, what each page is given (with each switch flipped, in light and in dark), what the answer bar is
told, and every row of Settings with its text. Names are without the kit's module, so moving code isn't a difference.
"""
from __future__ import annotations

import difflib
import hashlib
import importlib
import json
import os
import re
import sys
import types


def diff(a: str, b: str) -> int:
    old, new = (json.load(open(p, encoding="utf-8")) for p in (a, b))
    count = 0
    for part in sorted({*old, *new}):
        x, y = old.get(part, {}), new.get(part, {})
        if part == "texts":
            continue
        for key in sorted({*x, *y}):
            if x.get(key) == y.get(key):
                continue
            count += 1
            if count > 60:
                continue
            print(f"\n== {part}: {key}")
            left, right = (texts.get(v, v) if isinstance(v, str) else v for texts, v in ((old["texts"], x.get(key)), (new["texts"], y.get(key))))
            left, right = (v if isinstance(v, str) else json.dumps(v, indent=1, ensure_ascii=False) for v in (left, right))
            lines = [line[:300] for line in difflib.unified_diff(left.split("\n"), right.split("\n"), lineterm="", n=1)][2:]
            print("\n".join(lines[:40]) + (f"\n… {len(lines) - 40} lines more" if len(lines) > 40 else ""))
    print(f"\n{count} differences")
    return 1 if count else 0


if sys.argv[1:2] == ["--diff"]:
    sys.exit(diff(*sys.argv[2:4]))

OUT = os.path.abspath(sys.argv[1])
sys.argv = sys.argv[:1]
from run import slot  # noqa: E402

place = slot()
place.__enter__()  # (one of the tests' places: they measure time)
import ui39  # noqa: E402

env = ui39.Env(settings={"one_list": True})
import aqt  # noqa: E402
import aqt.browser  # noqa: E402
import aqt.deckbrowser  # noqa: E402
import aqt.overview  # noqa: E402
import aqt.reviewer  # noqa: E402
import aqt.toolbar  # noqa: E402
from aqt import gui_hooks  # noqa: E402

import kioku.custom as kit  # noqa: E402

config = getattr(kit, "config", kit)
PREFIX = "kioku.custom"


def module(name: str):
    """A module of the kit, wherever it is."""
    for full in sys.modules:
        if full.startswith(PREFIX + ".") and full.rpartition(".")[2] == name:
            return sys.modules[full]
    return importlib.import_module(f"{PREFIX}.{name}")


texts: dict[str, str] = {}


def tidy(text: str) -> str:
    """Without the line breaks and indentation that neither CSS nor JavaScript minds: a statement a line."""
    return re.sub(r" ?([{};]) ?", r"\1\n", re.sub(r"\s+", " ", text))


def kept(text: str) -> str:
    key = hashlib.sha256(text.encode()).hexdigest()[:16]
    texts[key] = text
    return key


def patches() -> dict[str, str]:
    """Anki's and Kioku's names that lead to a function of the kit."""
    found: dict[str, str] = {}

    def look(owner, where: str) -> None:
        for name, value in list(vars(owner).items()):
            fn = value.fget if isinstance(value, property) else value.__func__ if isinstance(value, (classmethod, staticmethod)) else value
            # (by its globals: functools.wraps gives a wrapper the name and the module of what it wraps)
            if isinstance(fn, types.FunctionType) and fn.__globals__.get("__name__", "").startswith(PREFIX):
                found[f"{where}.{name}"] = "patched"

    for name, there in sorted(sys.modules.items()):
        if there is None or not name.startswith(("aqt", "anki", "kioku")) or name.startswith((PREFIX, "aqt.forms", "kioku_platform")):
            continue
        look(there, name)
        for cls in list(vars(there).values()):
            if isinstance(cls, type) and cls.__module__ == name:
                look(cls, f"{name}.{cls.__name__}")
    return found


def hooks() -> dict[str, list[str]]:
    out = {}
    for name in dir(gui_hooks):
        callbacks = getattr(getattr(gui_hooks, name), "_hooks", None)
        ours = [getattr(fn, "fn", fn) for fn in callbacks or ()]
        ours = [fn.__qualname__ for fn in ours if (getattr(fn, "__module__", "") or "").startswith(PREFIX)]
        if ours and name not in ("webview_will_set_content", "webview_did_receive_js_message"):  # (the pages show what those do)
            out[name] = ours
    return out


CONTEXTS = {
    "DeckBrowser": aqt.deckbrowser.DeckBrowser, "DeckBrowserBottomBar": aqt.deckbrowser.DeckBrowserBottomBar,
    "Overview": aqt.overview.Overview, "OverviewBottomBar": aqt.overview.OverviewBottomBar,
    "Reviewer": aqt.reviewer.Reviewer, "ReviewerBottomBar": aqt.reviewer.ReviewerBottomBar,
    "TopToolbar": aqt.toolbar.TopToolbar, "Editor": type("Editor", (), {}), "other": type("Other", (), {}),
}
STATES = {"Reviewer": "review", "ReviewerBottomBar": "review", "Overview": "overview", "OverviewBottomBar": "overview"}


def context(name: str):
    made = object.__new__(CONTEXTS[name])
    made.__dict__.update(mw=aqt.mw, web=types.SimpleNamespace(), state="question")
    return made


def page(name: str) -> str:
    aqt.mw.state = STATES.get(name, "deckBrowser")
    content = types.SimpleNamespace(head="<!--head-->", body="<!--body-->", css=["css/a.css"], js=["js/a.js"])
    gui_hooks.webview_will_set_content(content, context(name))
    return kept(tidy("\n".join(["CSS " + " ".join(content.css), "JS " + " ".join(content.js), content.head, content.body])))


def as_set() -> dict[str, str]:
    out = {name: page(name) for name in CONTEXTS}
    aqt.mw.state = "review"
    out["the answer bar's settings"] = kept(json.dumps(module("bottombar").live_settings(), indent=1, sort_keys=True, default=str))
    return out


def pages() -> dict[str, str]:
    out = {}
    start = {**config.DEFAULTS}
    looks = {"": {}, "classic ": {"bar_style": "classic"}, "stock ": {"enabled": False}}
    for night in (False, True):
        env.theme(night)
        for look, values in looks.items():
            config.save({**start, **values})
            for name, text in as_set().items():
                out[f"{look}{name}, {'dark' if night else 'light'}"] = text
    env.theme(False)
    config.save(start)
    usual = as_set()
    for key, value in sorted(start.items()):
        if not isinstance(value, bool) or key == "enabled":
            continue
        config.save({**start, key: not value})
        for name, text in as_set().items():
            if text != usual[name]:
                out[f"{name}, {key} {'off' if value else 'on'}"] = text
    config.save(start)
    aqt.mw.state = "deckBrowser"
    return out


def settings() -> dict[str, object]:
    """Every page of Settings as its web page is told it, and what the search knows."""
    from kioku.custom.settings import webreader

    config.save({**config.DEFAULTS, "slide_pages": False})
    prefs = env.preferences()
    nav = prefs.kioku_nav
    out: dict[str, object] = {"search": [[e.title, e.path] for e in nav.search.index()]}
    seen = set()
    for e in nav.search.index():
        e.go()
        env.settle(1)
        top = nav.pages.currentWidget() if hasattr(nav, "pages") else nav.tabs.currentWidget()
        if id(top) in seen:
            continue
        seen.add(id(top))
        try:
            told = webreader.Reader(390, {}).page(top)
        except webreader.Unsuited as why:
            told = {"unsuited": str(why)}
        text = json.dumps(told, indent=1, ensure_ascii=False, sort_keys=True, default=str)
        out[f"page of {e.path} › {e.title}"] = kept(re.sub(r"data:image/[^\"]+", "(picture)", text))
    prefs.close()
    return out


module("tone").sun_level = lambda *_a: 40  # (else by the hour)
result = {"patches": patches(), "hooks": hooks(), "pages": pages(), "settings": settings(), "defaults": config.DEFAULTS}
result["texts"] = texts
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=1, ensure_ascii=False, sort_keys=True, default=str)
print({part: len(v) for part, v in result.items()})
sys.stdout.flush()
os._exit(0)
