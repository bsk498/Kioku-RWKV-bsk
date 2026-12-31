"""Remaining Time's dashboard on ui39's phone: its real window, its page in Chromium, beside a real collection (stock
Anki's engine) with a made-up log. For t135_insight.py and for pictures:

    python3 board135.py OUT [light|dark] [NAME ...]     (names: see PICTURES at the end)

UI39_SCREEN is the phone in the page's px, 462 wide at Text Size 85 % and 302 at 130 %. RT_RWKV_TOUCH= (empty) with it
is a window on a computer. RT_ADDONS: another copy of the add-on.
"""

from __future__ import annotations

import atexit
import importlib
import os
import random
import shutil
import sys
import tempfile
import threading
import types
from concurrent.futures import Future

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("RT_RWKV_TOUCH", "1")
import ui39  # noqa: E402
import web94  # noqa: E402

folder = tempfile.mkdtemp(prefix="board135-")
atexit.register(shutil.rmtree, folder, True)
SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")
shutil.copytree(
    os.path.join(SRC, "rt_rwkv"),
    os.path.join(folder, "rt_rwkv"),
    ignore=shutil.ignore_patterns("__pycache__", "user_files"),
)
sys.path.insert(0, folder)
package = types.ModuleType("rt_rwkv")  # (without what starts it in Anki)
package.__path__ = [os.path.join(folder, "rt_rwkv")]
sys.modules["rt_rwkv"] = package

DAY = 86400
TOUCH = bool(os.environ["RT_RWKV_TOUCH"])
SUBJECTS = {  # a deck -> how long an answer takes in it, how often it is passed, its subdecks
    "Japanese": (
        6,
        0.93,
        {
            "Kanji": (8, 0.88, {"Grade 1": (5, 0.95, {}), "Grade 2": (7, 0.9, {}), "Grade 3": (10, 0.81, {})}),
            "Vocabulary": (5, 0.94, {"Travel": (5, 0.95, {}), "Food and Drink": (4, 0.97, {})}),
            "Grammar": (12, 0.86, {}),
        },
    ),
    "Biology": (9, 0.9, {"Cells": (8, 0.92, {}), "Genetics": (13, 0.78, {}), "Plants": (7, 0.93, {})}),
    "Geography": (4, 0.96, {"Capitals": (3, 0.97, {}), "Rivers and Lakes of the Northern Hemisphere": (6, 0.9, {})}),
    "History of Art": (11, 0.84, {}),
    "Chess Openings": (15, 0.72, {}),
    "Guitar Chords": (5, 0.99, {}),
}
ASKED = [
    "Which organelle makes most of the cell's ATP?",
    "What did the {{c1::Treaty of Tordesillas::treaty}} of 1494 divide between Spain and Portugal, "
    "and along which meridian was the line drawn that it settled on?",
    '<img src="map.png"><br>Which river is marked in red?',
    "[sound:kaze.mp3]",
    "<div>Name the capital of <b>Mongolia</b></div>",
    '<img src="opening.png">',
    "What does the <i>lac</i> operon switch off when there is no lactose?",
]


def decks_of(tree: dict, above: str = ""):
    for name, (takes, passed, inside) in tree.items():
        yield above + name, takes, passed
        yield from decks_of(inside, f"{above}{name}::")


class Page(web94.FakeWeb):
    """The dashboard's view: as tall as it is in the window."""

    def __init__(self, parent=None, title="", **_k) -> None:
        super().__init__(parent, title)
        self.wide = 0  # px, or as wide as it is in the window

    def stdHtml(self, body: str, head: str = "", **_k) -> None:  # noqa: N802
        # (not laid out yet: Kioku's windows fill the screen)
        self.view.set_viewport_size({"width": ui39.W, "height": max(self.height(), 300)})
        night = "night-mode" if self.night() else ""
        deaf = "<script>window.__out = []; window.pycmd = x => { window.__out.push(x); };</script>"
        self.view.set_content(
            f'<!doctype html><html class="{night}"><head><meta name="viewport" content="width=device-width">{deaf}'
            f'<style>{ANKI}{ROOM}</style>{head}</head><body class="{night and "nightMode"}">{body}</body></html>'
        )

    @staticmethod
    def night() -> bool:
        from aqt.theme import theme_manager

        return bool(theme_manager.night_mode)

    def fit(self) -> None:
        self.view.set_viewport_size({"width": self.wide or self.width(), "height": self.height()})

    def cleanup(self) -> None:
        self.context.close()

    def zoomFactor(self) -> float:  # noqa: N802
        return 1.0


# what of Anki's own page style reaches the dashboard's: its buttons (sass/buttons) and its colours on a computer
ANKI = """:root { --canvas:#f5f5f5; --canvas-elevated:#fff; --fg:#020202; --fg-subtle:#737373;
  --border-subtle:#e4e4e4; }
:root.night-mode { --canvas:#2c2c2c; --canvas-elevated:#363636; --fg:#fcfcfc; --fg-subtle:#858585;
  --border-subtle:#252525; }
button { margin:4px; padding:4px 8px; border:1px solid #ccc; border-radius:5px; background:#fff; color:var(--fg);
  cursor:pointer; box-shadow:0 1px 2px rgba(0,0,0,.2); }
button:hover { background:#eee; box-shadow:0 2px 4px rgba(0,0,0,.3); }
body { overscroll-behavior:none; }"""
ROOM = ":root { --kioku-safe-bottom:40px; }" if TOUCH else ""


class Tasks:
    """Work in the background: on another thread, and its end once land() is called."""

    def __init__(self) -> None:
        self.waiting: list = []

    def run_in_background(self, work, done=None, uses_collection=True, **_k) -> None:
        self.waiting.append((work, done))

    def land(self) -> int:
        n = 0
        while self.waiting:
            work, done = self.waiting.pop(0)
            result: Future = Future()

            def run(work=work, result=result) -> None:
                try:
                    result.set_result(work())
                except Exception as e:  # noqa: BLE001
                    result.set_exception(e)

            thread = threading.Thread(target=run)
            thread.start()
            thread.join()
            n += 1
            if done is not None:
                done(result)
        return n


class Board:
    def __init__(self, night: bool = False, settings: dict | None = None) -> None:
        self.bench = web94.Bench(night=night, settings=settings, web=False)
        self.env, self.mw = self.bench.env, self.bench.env.mw
        self.col = self.mw.col
        config = {"config": {}}
        self.mw.addonManager = types.SimpleNamespace(
            addonFromModule=lambda _m: "rt_rwkv", getConfig=lambda _m: {}, addonMeta=lambda _m: config
        )
        self.tasks = self.mw.taskman = Tasks()
        self.tasks.run_on_main = lambda fn: fn()
        self.rng, self._id = random.Random(11), 0
        self.dash = None

    # what there is

    def cards(self, deck: str, n: int, front: str | None = None, model: str = "Basic") -> list[int]:
        did, kind, out = self.col.decks.id(deck), self.col.models.by_name(model), []
        for _ in range(n):
            self._id += 1
            note = self.col.new_note(kind)
            note.fields[0], note.fields[1] = front or f"{deck.split('::')[-1]}, question {self._id}", "answer"
            self.col.add_note(note, did)
            out.append(note.cards()[0].id)
        return out

    def log(self, card: int, ago: float, ms: int, ease: int = 3, kind: int = 1) -> None:
        """An answer (kind 4: a row that Set Due Date or Forget writes), so many days back."""
        at = int((self.col.sched.day_cutoff - ago * DAY) * 1000) + self.rng.randrange(1, 900)
        while self.col.db.scalar("select 1 from revlog where id = ?", at):
            at += 1
        self.col.db.execute("insert into revlog values (?,?,-1,?,10,9,2500,?,?)", at, card, ease, ms, kind)

    def studied(self, tree: dict | None = None, days: int = 80, per_deck: int = 60) -> None:
        """Some months of it."""
        rng = self.rng
        for deck, takes, passes in decks_of(tree or SUBJECTS):
            cards = self.cards(deck, 12)
            for _ in range(round(per_deck * rng.uniform(0.3, 1.8))):
                self.log(
                    rng.choice(cards),
                    rng.uniform(0.6, days),
                    int(1000 * takes * rng.lognormvariate(0, 0.5)),
                    3 if rng.random() < passes else 1,
                )
        for i, front in enumerate(ASKED):  # some cards that take long
            card = self.cards(
                "Biology::Cells" if i % 2 else "Geography::Capitals", 1, front, "Cloze" if "{{c1" in front else "Basic"
            )[0]
            for _ in range(16 - i):
                self.log(
                    card, rng.uniform(0.6, 29), rng.randrange(9000, 42000), rng.choice((1, 3, 3)), rng.choice((1, 1, 2))
                )

    # the window

    def open(self, tab: str = "speed"):
        import aqt.webview

        window = importlib.import_module("rt_rwkv.dashboard.window")
        parts = importlib.import_module("rt_rwkv.session")
        aqt.webview.AnkiWebView = Page
        sitting = parts.Session()
        tracker = types.SimpleNamespace(session=sitting, pending_predictions=[], ensure=lambda: sitting, recording=True)
        est = types.SimpleNamespace(
            model=None, trainer=types.SimpleNamespace(busy=False, model=None), snapshot=lambda **_k: None
        )
        self.dash = window.Dashboard(self.mw, tracker, est, lambda _changed=None: None)
        self.dash.settings_elsewhere = lambda: TOUCH
        self.dash.show(tab)
        self.settle()
        return self.dash

    @property
    def view(self):
        return self.dash.web.view

    def settle(self, rounds: int = 3) -> None:
        for _ in range(rounds):
            self.env.settle()
            if self.dash is not None and self.dash.web is not None:
                w = self.dash.web
                if (w.wide or w.width(), w.height()) != tuple(self.view.viewport_size.values()):
                    w.fit()
                    self.view.wait_for_timeout(50)
                w.pump()
            self.tasks.land()

    def tap(self, where) -> None:  # noqa: ANN001
        (self.view.locator(where).first if isinstance(where, str) else where).tap()
        self.settle()

    def tab(self, name: str) -> None:
        self.tap(f'nav button[data-tab="{name}"]')

    def deck_rows(self) -> list[str]:
        """The names of the decks that show, from the top."""
        return self.view.evaluate("""() => [...document.querySelectorAll('#speed-decks tbody:not([hidden])')].map(
            b => (b.querySelector('.deep') || b).textContent)""")

    def deck(self, path: str):
        return self.view.locator(f'#speed-decks tbody[data-id="{path}"]')

    def figures(self, path: str) -> list[str]:
        return self.view.evaluate(
            """(path) => [...document.querySelectorAll('#speed-decks tbody')].filter(b => b.dataset.id === path)
            .flatMap(b => [...b.querySelectorAll('td')].filter(c => !c.querySelector('.deep'))
                .map(c => c.textContent))""",
            path,
        )

    def shot(self, name: str, out: str) -> None:
        """The page as the window shows it, and all of it."""
        os.makedirs(out, exist_ok=True)
        self.view.wait_for_timeout(250)
        self.view.screenshot(path=os.path.join(out, f"{name}.png"), scale="css")

    def whole(self, name: str, out: str) -> None:
        os.makedirs(out, exist_ok=True)
        self.view.wait_for_timeout(250)
        self.view.screenshot(path=os.path.join(out, f"{name}.png"), scale="css", full_page=True)


def pictures(out: str, tag: str) -> None:
    b = Board(night=tag == "dark")
    b.studied()
    b.open()
    b.whole(f"speed-{tag}", out)
    if TOUCH:
        b.view.locator("#speed-cards").evaluate("e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 60)")
        b.shot(f"cards-{tag}", out)
    b.tap(b.deck("Japanese"))
    b.tap(b.deck("Japanese::Kanji"))
    b.view.locator("#speed-decks").evaluate("e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 120)")
    b.shot(f"decks-{tag}", out)
    b.tap(b.view.get_by_role("button", name="Weakest"))
    b.shot(f"weakest-{tag}", out)


if __name__ == "__main__":
    pictures(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "light")
    web94.stop()
    sys.stdout.flush()
    os._exit(0)
