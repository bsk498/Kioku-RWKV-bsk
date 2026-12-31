"""The README's and the install page's pictures: the app's real pages on a phone, with made-up decks and cards.

    python3 pictures.py [OUT]     → OUT/<name>.jpg and the two strips (docs/images unless said)

Each of NAMES is one phone, drawn at two pixels a point. `strip.png` has four of them beside each other and
`strip-more.png` four others. Needs KIOKU_APP and KIOKU_REAL, a
Japanese font (fonts-noto-cjk) and Pillow.

The deck list, a card and a deck's page are Anki's own pages with the kit's hooks (screens84.py), Settings is its web
page in the window it has on the phone (web94.py), Remaining Time its dashboard's, and Browse Anki's own window
(browse84.py). What iOS draws, the clock and the island, is put on top.
"""

from __future__ import annotations

import datetime
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
STRIPS = {"strip": ("decks", "card", "settings", "calibration"), "strip-more": ("decks-dark", "deck", "bars", "session")}
NAMES = [n for strip in STRIPS.values() for n in strip] + ["browse"]
WIDTH, GAP = 390, 28  # of a phone in a strip, and between two


def screens(name: str, out: str) -> None:
    """The deck list and a card: screens84's phone, with other decks and another card."""
    import asyncio

    import pages45
    import screens84

    pages45.DECKS[:] = [
        "Geography", "Geography::Capitals", "Geography::Flags", "Japanese", "Japanese::Grammar", "Japanese::Kanji",
        "Japanese::Vocabulary", "Music Theory", "Programming",
    ]  # fmt: skip
    pages45.COUNTS.clear()
    pages45.COUNTS.update({"Capitals": (5, 0, 42), "Flags": (0, 0, 18), "Grammar": (0, 1, 26), "Kanji": (10, 2, 64),
                           "Vocabulary": (15, 3, 118), "Music Theory": (0, 0, 9), "Programming": (3, 0, 31)})  # fmt: skip
    current = "Japanese::Vocabulary"
    pages45.deck_list_page.__defaults__ = (current,)
    pages45.overview_page.__defaults__ = (current, (15, 3, 118), True)
    from aqt import gui_hooks

    from kioku.custom.decks import heatmap

    heatmap.of_all, heatmap.of_deck = lambda _col: history(148), lambda _col, _node: history(52)
    style = """<style>.card { font-family: -apple-system, Inter, "Noto Sans CJK JP", sans-serif; text-align: center; padding: 18px; }
.w { font-size: 72px; line-height: 1.3; margin-top: 90px; } .r { font-size: 28px; margin-top: 18px; } .m { font-size: 24px; font-weight: 600; margin: 6px 0 26px; }
.s { font-size: 21px; line-height: 1.6; } .e { font-size: 18px; opacity: .65; }</style>"""
    screens84.QUESTION = f'{style}<div class="w">記憶</div>'
    screens84.ANSWER = (
        f'{style}<div class="w">記憶</div><hr id="answer"><div class="r">きおく</div><div class="m">memory</div>'
        '<div class="s">その歌は古い<b>記憶</b>を呼び起こす。</div><div class="e">That song brings back old memories.</div>'
    )
    screens84.RT.update(bar_region="bottom", bar_region_landscape="bottom")
    dark = name.endswith("-dark")
    shot = {"decks": "decks", "card": "answer", "deck": "overview"}[name.removesuffix("-dark")]
    s = screens84.Screens(dark, as_new())
    gui_hooks.overview_will_render_content.append(time_to_finish)  # (after the kit's, as add-ons are)
    s.decks()  # (makes the decks and chooses the current one, for the deck's page too)
    ahead = int(os.environ["KC_PICTURE"]) * 1000  # (Chromium knows no time zone that TZ makes up)
    js = (
        'for (const [here, utc] of [["getHours", "getUTCHours"], ["getMinutes", "getUTCMinutes"]]) { '
        "const plain = Date.prototype[utc]; "
        f"Date.prototype[here] = function () {{ return plain.call(new Date(this.getTime() + {ahead})); }}; }} "
    )
    frame = s.frame
    s.frame = lambda *a: frame(*a).replace("window.__kiokuZoom = .85; ", "window.__kiokuZoom = .85; " + js)
    asyncio.run(screens84.shoot(s, out, "public", {shot}))
    os.replace(os.path.join(out, f"{shot}-public.png"), os.path.join(out, f"{name}.png"))


def time_to_finish(_overview, content) -> None:  # noqa: ANN001
    """What Remaining Time puts on a deck's page (its bar.py), for as long as the box on the card says."""
    bar = remaining_time("bar")
    content.table += f'<div id="{bar.FINISH}">{bar.overview_html(2520, 0.88, False)}</div>'


def remaining_time(module: str):
    """A module of the add-on, from a copy of it and without what starts it in Anki."""
    import importlib
    import shutil
    import tempfile
    import types

    if "rt_rwkv" not in sys.modules:
        folder = os.path.join(tempfile.mkdtemp(prefix="pictures-"), "rt_rwkv")
        theirs = os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv")
        shutil.copytree(theirs, folder, ignore=shutil.ignore_patterns("__pycache__", "user_files"))
        package = sys.modules["rt_rwkv"] = types.ModuleType("rt_rwkv")
        package.__path__ = [folder]
    return importlib.import_module(f"rt_rwkv.{module}")


def history(today: int):
    """Made-up reviews of two years up to a day in autumn, and the cards due from then on: whenever the pictures are
    made, the year on them has both."""
    import math
    import random

    from kioku.custom.decks import heatdata

    chance = random.Random(4)
    done = {
        -day: max(1, round(chance.gauss(today * (1 + 0.45 * math.sin(day / 37)), today * 0.4)))
        for day in range(1, 700)
        if day < 47 or chance.random() < 0.86
    }
    done.pop(-47, None)
    due = {day: max(1, round(chance.gauss(today * math.exp(-day / 70), today * 0.12))) for day in range(1, 240)}
    now = datetime.date.today()
    day = datetime.date(now.year - (now < datetime.date(now.year, 10, 14)), 10, 14)
    return heatdata.Heat((day - datetime.date(1970, 1, 1)).days, {0: today, **done}, due)


def as_new() -> dict:
    """The kit's own defaults for what ui39 sets otherwise."""
    import ui39

    from kioku.custom import config

    return {k: config.DEFAULTS[k] for k in ui39.USUAL if k in config.DEFAULTS}


def on_phone(window, web, page: bytes, path: str) -> None:  # noqa: ANN001
    """A window of Qt's, with a web page in it (drawn by Chromium) if it has one, under iOS's clock and island."""
    import base64
    import io

    import screens84
    import web94
    from aqt.qt import QBuffer, QPoint
    from PIL import Image

    held = QBuffer()
    held.open(QBuffer.OpenModeFlag.ReadWrite)
    window.grab().toImage().save(held, "PNG")
    phone = Image.open(io.BytesIO(bytes(held.data()))).convert("RGB").resize((2 * screens84.W, 2 * screens84.H))
    if web is not None:
        at = web.mapTo(window, QPoint(0, 0))
        phone.paste(Image.open(io.BytesIO(page)).convert("RGB"), (2 * at.x(), 2 * at.y()))
    made = io.BytesIO()
    phone.save(made, "PNG")
    s = screens84.Screens.__new__(screens84.Screens)
    s.night, s.env = False, None
    s._dark_bar = lambda: False
    html = s.frame("", "", None).replace(
        "<body ", "<style>iframe { display: none; } body { background: url(data:image/png;base64,"
        f"{base64.b64encode(made.getvalue()).decode()}) 0 0 / 100% !important; }}</style><body ", 1)  # fmt: skip
    view = web94.browser().new_page(viewport={"width": screens84.W, "height": screens84.H}, device_scale_factor=2)
    view.set_content(html)
    view.screenshot(path=path)


def settings(name: str, out: str) -> None:
    import web94

    from kioku.custom.core import compat

    web94.FakeWeb.motion = "reduce"
    bench = web94.Bench(settings=as_new())
    compat.problems.clear()  # (this stand-in lacks parts of Kioku, which a phone has)
    if name == "calibration":
        a_year_of_reviews(bench)
    window = bench.open()
    for row in {"settings": (), "bars": ("Answer Bar",), "calibration": ("RWKV", "Calibration")}[name]:
        bench.tap(row)
    bench.settle()
    on_phone(window, bench.host.web, bench.view.screenshot(), os.path.join(out, f"{name}.png"))


def a_year_of_reviews(bench) -> None:  # noqa: ANN001
    """Reviews with what RWKV expected of each, made up: it is a little low where it expects least."""
    import random
    import time
    import types
    from concurrent.futures import Future

    import kioku

    from kioku.custom.rwkv import rwkvcalib, rwkvlog

    def at_once(task, on_done=None, args=None, **_k) -> Future:  # noqa: ANN001
        done: Future = Future()
        done.set_result(task(**(args or {})))
        if on_done:
            on_done(done)
        return done

    mw = bench.env.mw
    kioku.background = types.SimpleNamespace(refresh=lambda *_a: None)
    mw.taskman.run_in_background = mw.taskman.with_progress = at_once
    ready = types.SimpleNamespace(current=("ready", "Context loaded"), folder=None)
    mw.rwkv_dashboard = types.SimpleNamespace(open=lambda: None, monitor=ready)
    rwkvlog.EXPECTED = rwkvlog.EXPECTED.replace(rwkvlog.TABLE, "temp.kc_p")
    db, rng, now = mw.col.db, random.Random(4), int(time.time() * 1000)
    db.execute(
        "create temp table kc_p (revlog_id integer not null, prediction real, source text, updated_at integer, "
        "sample_role text, fold_index integer, primary key (revlog_id, sample_role, fold_index, source))"
    )
    type(mw.col.sched).day_cutoff = property(lambda _s: now // 1000 + 6 * 3600)
    reviews, expected = [], []
    for i in range(24000):
        at, p = now - (24000 - i) * 432000, min(0.995, max(0.05, rng.betavariate(6, 1.3)))
        passed = rng.random() < min(0.995, p * 0.9 + 0.09)
        reviews.append((at, i % 9000, -1, 3 if passed else 1, 10, 9, 2500, 4000, 1))
        expected.append((at, p, "rwkv_review", 1, "final_fit", -1))
    db.executemany("insert into revlog values (?,?,?,?,?,?,?,?,?)", reviews)
    db.executemany("insert into temp.kc_p values (?,?,?,?,?,?)", expected)
    rwkvlog.forget()
    rwkvcalib.now.kept.clear()


def session(name: str, out: str) -> None:
    """Remaining Time's dashboard, in the middle of a sitting."""
    import random
    import time
    import types

    os.environ["RT_RWKV_TOUCH"] = "1"
    import web94

    parts, window = remaining_time("session"), remaining_time("dashboard.window")

    class Page(web94.FakeWeb):
        def stdHtml(self, body: str, head: str = "", **_k) -> None:  # noqa: N802
            room = "<style>:root { --kioku-safe-bottom: 40px; } body { font-family: Inter, sans-serif; }</style>"
            self.view.set_viewport_size({"width": self.width(), "height": self.height()})
            deaf = '<meta name="viewport" content="width=device-width"><script>window.pycmd = () => {};</script>'
            self.view.set_content(f"<!doctype html><html><head>{deaf}{head}{room}</head><body>{body}</body></html>")

    bench = web94.Bench(settings=as_new(), web=False)
    mw, rng, now = bench.env.mw, random.Random(7), time.time()
    config = {"config": {}}
    mw.addonManager = types.SimpleNamespace(
        addonFromModule=lambda _m: "rt_rwkv", getConfig=lambda _m: {}, addonMeta=lambda _m: config
    )
    sitting = parts.Session(start=now - 1500, deck="Japanese::Vocabulary")
    at = now - 1490
    for i in range(96):
        at, p = at + rng.uniform(5, 26), min(0.99, rng.betavariate(8, 1.1))
        kind = rng.choice(("rev",) * 7 + ("lrn", "lrn", "new"))
        ease, took = 3 if rng.random() < p else 1, rng.lognormvariate(2.1, 0.45)
        sitting.answers.append(parts.Answer(cid=i, kind=kind, ease=ease, at=at, active=took, p=p, taken=took))
        sitting.trajectory.append(parts.Point(at - sitting.start, 2500 - 15 * i + rng.uniform(-60, 60), i + 1))
    sitting.last_answer_at = at
    tracker = types.SimpleNamespace(session=sitting, pending_predictions=[], ensure=lambda: sitting, recording=True)
    left = {"remaining": 1080, "method": "model", "avgp": 0.9}
    trainer = types.SimpleNamespace(busy=False, model=None)
    est = types.SimpleNamespace(model=None, trainer=trainer, snapshot=lambda **_k: left)
    dashboard = window.Dashboard(mw, tracker, est, lambda _changed=None: None)
    dashboard.settings_elsewhere = lambda: True
    import aqt.webview

    aqt.webview.AnkiWebView = Page
    dashboard.show("session")
    bench.env.settle()
    dashboard.today = (26, 184)
    dashboard.render()
    dashboard.web.view.wait_for_timeout(200)
    on_phone(dashboard.dialog, dashboard.web, dashboard.web.view.screenshot(), os.path.join(out, f"{name}.png"))


def browse(name: str, out: str) -> None:
    """Browse with some cards chosen, and the buttons for them (browse/choosing.py)."""
    os.environ.update(UI39_SCREEN="393x852", UI39_SAFE="59,34", UI39_DPR="3")  # (points: the window has no page)
    import browse84
    import ui39
    from aqt.flags import FlagManager

    from kioku.custom.input import scrolling
    from kioku.custom.ui import textsize

    env = ui39.Env(night=False, settings={**as_new(), "browse_behind": False})  # (nothing here runs in the background)
    textsize.FACTOR[0] = 0.85  # (as the pages of the others)
    env.mw.flags = FlagManager(env.mw)
    col = env.mw.col
    kind = col.models.by_name("Basic")
    for deck, front in (
        ("Geography::Capitals", "Argentina"), ("Geography::Capitals", "Australia"), ("Geography::Capitals", "Canada"),
        ("Music Theory", "Circle of fifths"), ("Geography::Flags", "Denmark"), ("Geography::Capitals", "Finland"),
        ("Geography::Flags", "Iceland"), ("Geography::Capitals", "Kenya"), ("Music Theory", "Major scale"),
        ("Geography::Capitals", "Mongolia"), ("Geography::Flags", "Norway"), ("Geography::Capitals", "Peru"),
    ):  # fmt: skip
        note = col.new_note(kind)
        note.fields[0] = front
        col.add_note(note, col.decks.id(deck))
    window = browse84.opened(env)
    scrolling.scan(window)  # (as when it comes to the front on a phone: the list's thin bar)
    view = window.form.tableView
    for row in (1, 2, 4):
        view._kc_choosing.hold(view.model().index(row, 0))
    env.settle()
    on_phone(window, None, b"", os.path.join(out, f"{name}.png"))


def strip(name: str, made: str, out: str) -> None:
    from PIL import Image, ImageDraw

    height = round(WIDTH * 1002 / 462)
    row = Image.new("RGBA", (4 * WIDTH + 3 * GAP, height), (0, 0, 0, 0))
    for i, one in enumerate(STRIPS[name]):
        phone = Image.open(os.path.join(made, f"{one}.png")).convert("RGB").resize((WIDTH, height), Image.LANCZOS)
        corners = Image.new("L", (4 * WIDTH, 4 * height), 0)
        ImageDraw.Draw(corners).rounded_rectangle((0, 0, 4 * WIDTH - 1, 4 * height - 1), 4 * 46, fill=255)
        row.paste(phone, (i * (WIDTH + GAP), 0), corners.resize((WIDTH, height), Image.LANCZOS))
    row.save(os.path.join(out, f"{name}.png"), optimize=True)


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "docs", "images")
    if "KC_PICTURE" in os.environ:
        name = sys.argv[2]
        kinds = {"settings": settings, "bars": settings, "calibration": settings, "session": session, "browse": browse}
        kinds.get(name, screens)(name, out)
        sys.stdout.flush()
        os._exit(0)  # (Qt offscreen may crash as Python ends)
    import tempfile
    from concurrent.futures import ThreadPoolExecutor

    from PIL import Image

    now = datetime.datetime.now(datetime.timezone.utc)
    since = 3600 * now.hour + 60 * now.minute + now.second
    ahead = (9 * 3600 + 41 * 60 + 2 - since + 43200) % 86400 - 43200  # seconds: a time zone where it is 9:41
    zone = f"<KKU>{'-' if ahead > 0 else ''}{abs(ahead) // 3600}:{abs(ahead) // 60 % 60:02}:{abs(ahead) % 60:02}"
    env = {**os.environ, "TZ": zone, "UI39_DPR": "2", "KC_PICTURE": str(ahead)}
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as made, ThreadPoolExecutor(4) as pool:  # each its own Anki
        list(pool.map(lambda n: subprocess.run([sys.executable, __file__, made, n], env=env, check=True), NAMES))
        for name in STRIPS:
            strip(name, made, out)
        for name in NAMES:
            picture = Image.open(os.path.join(made, f"{name}.png")).convert("RGB")
            picture.save(os.path.join(out, f"{name}.jpg"), quality=88, subsampling=0, optimize=True)


if __name__ == "__main__":
    main()
