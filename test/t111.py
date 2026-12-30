"""-111: Browse's sidebar without the wait (browsetree.py), its rows a page that iOS scrolls (sidepage.py), and the cards studied
today back under the deck list (pagelook.py).

Anki's own Browse on its engine, with the page in Chromium (web94.FakeWeb).
"""
import asyncio
import os
import sys

os.environ.setdefault("UI39_SCREEN", "393x852")
os.environ.setdefault("UI39_SAFE", "59,34")
os.environ.setdefault("UI39_DPR", "3")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

env = ui39.Env(night=False)
import browse84  # noqa: E402
import pages45  # noqa: E402
import paths  # noqa: E402
import web94  # noqa: E402
import aqt  # noqa: E402
import aqt.operations  # noqa: E402
import aqt.utils  # noqa: E402
import aqt.webview  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QCoreApplication, QDir, QEvent, QGuiApplication, QLabel, QMenu, QObject, QRect, Qt  # noqa: E402


failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


def done():
    print(f"{len(failed)} failed: {failed}" if failed else "all passed")
    sys.stdout.flush()
    os._exit(1 if failed else 0)


try:
    from kioku.custom.browse import browsetree, sidefind, sidelook, sidepage, siderows, sidetree
except ImportError:
    browsetree = sidepage = None
else:
    sidetree.AHEAD_MS = 60000  # (the test says when)

# --- the deck list's line about today ---------------------------------------------------------------------------------


async def deck_list(html):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        page = await browser.new_page(viewport={"width": 393, "height": 900})
        await page.set_content(html)
        await page.wait_for_timeout(200)
        got = await page.evaluate("""() => {
            const box = q => { const e = document.querySelector(q); const r = e.getBoundingClientRect(); return [r.top, r.bottom, r.height]; };
            const s = getComputedStyle(document.querySelector('#studiedToday')), b = getComputedStyle(document.body);
            return { list: box('table.kc-decks'), line: box('#studiedToday span'), heat: box('.rh-container'), color: s.color, page: b.color,
                     shown: s.display, tiles: [...document.querySelectorAll('#kc-today .kc-tile span')].map(e => e.textContent) }; }""")
        await browser.close()
    return got


gui_hooks.deck_browser_will_render_content.append(lambda _b, c: setattr(
    c, "stats", c.stats + '<div class="rh-container rh-view-deckbrowser"><div class="heatmap" style="height:90px"></div></div>'))
got = asyncio.run(deck_list(pages45.deck_list_page(env)))
check("the cards studied today are on the deck list", got["shown"] != "none" and got["line"][2] > 10, got)
check("... right under the decks, and clear of the heatmap's box",
      6 <= got["line"][0] - got["list"][1] <= 24 and 8 <= got["heat"][0] - got["line"][1] <= 24, got)
check("... in the page's text color", got["color"] == got["page"], got)
check("... with the counts over the list as they were", got["tiles"] == ["Due", "Learning", "New"], got["tiles"])

# --- Browse -----------------------------------------------------------------------------------------------------------
QDir.addSearchPath("icons", os.path.join(os.environ["KIOKU_APP"], "app_packages", "_aqt", "data", "qt", "icons"))
import aqt.browser.sidebar.tree as tree  # noqa: E402

col = env.mw.col
built = []  # each time the rows are asked for: whether they were made


class Op:
    """QueryOp, at once."""

    def __init__(self, parent, op, success):
        self.op, self.success = op, success

    def run_in_background(self):
        result = self.op(col)
        built.append(result is not None)
        self.success(result)


def at_once(self, *, initiator=None):
    result = self._op(col)
    if self._success:
        self._success(result)
    b.on_operation_did_execute(getattr(result, "changes", result), initiator)


tree.QueryOp = Op
aqt.operations.CollectionOp.run_in_background = at_once


class Web(web94.FakeWeb):
    dead = False
    log: list = []

    def eval(self, js):  # noqa: A003
        if not Web.dead:
            Web.log.append(js)
            super().eval(js)

    def cleanup(self):
        Web.log.append("cleanup")

    def resizeEvent(self, _evt):  # noqa: N802
        if self.width() > 5 and self.height() > 5:
            self.view.set_viewport_size({"width": self.width(), "height": self.height()})


aqt.webview.AnkiWebView = Web
if sidepage is not None:
    sidepage.AnkiWebView, sidepage.possible, sidepage.failed = Web, lambda: True, ""
browse84._fill(col)
note = col.get_note(col.find_notes("")[0])
LONG = "Cardiology::Heart_Failure::Acute_Decompensated_Heart_Failure_With_Reduced_Ejection_Fraction"
note.tags = [f"#AK_Step{a}::#Source{c}::Topic_{d:02d}{end}" for a in (1, 2) for c in range(4) for d in range(30)
             for end in ("", "::Extended", "::Extended::More")] + [LONG, "Leech"]
col.update_note(note)
for i in range(120):
    col.decks.id(f"Top{i % 6}::Block {i % 17:02d}::Lecture {i:03d}")


def settle(n=3):
    for _ in range(n):
        env.settle()
        for w in Web.made:
            w.pump()
    env.settle()


b = browse84.opened(env)
side = b.sidebar
b.centralWidget().setMinimumWidth(1)  # (Kioku's own, on a phone)
b.showSidebar(False)
b.resize(ui39.W, ui39.H)
editor = next(w for w in b.findChildren(QLabel) if w.text() == "(editor)")
alone = Qt.ApplicationAttribute.AA_DontCreateNativeWidgetSiblings  # (as the editor's page is in its box: nothing else becomes native)
QCoreApplication.setAttribute(alone, True)
editor.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)
ui39.native(editor)
QCoreApplication.setAttribute(alone, False)
env.mw.toolbarWeb = None  # (strip.py asks for all that is around it)
b.resize(ui39.W, ui39.H - 40)
settle()
b.resize(ui39.W, ui39.H)  # (laid out once as it is now)
settle()
table, middle = b.form.tableView, b.form.centralwidget


def turn(wide, high):
    """The phone turned: Kioku fits its windows to the screen."""
    ui39.windows._screen_available = lambda: QRect(0, 0, wide, high)
    b.setGeometry(0, 0, wide, high)
    settle()


def ios_view():
    """Where iOS has the editor's view in the window."""
    at, window = [0, 0], editor.windowHandle()
    while window.parent() is not None:
        at = [at[0] + window.geometry().x(), at[1] + window.geometry().y()]
        window = window.parent()
    return (*at, *ui39.native_frame(editor)[2:])


def there():
    """Where the editor is in the window."""
    at = editor.mapTo(b, editor.rect().topLeft())
    return (at.x(), at.y(), editor.width(), editor.height())


def open_sidebar():
    b.showSidebar(True)
    b.resizeDocks([b.sidebarDockWidget], [int(ui39.W * 0.8)], Qt.Orientation.Horizontal)
    settle()


def close_sidebar():
    b.showSidebar(False)
    settle()


state = browsetree.side_of(side) if browsetree is not None else None
if state is not None:
    check("opening Browse makes no rows on a phone held upright", built == [], built)
    state.before()  # (its timer's, 700 ms after the window came)
    settle()
    check("... they are made a moment later, once", built == [True], built)
built.clear()
before = table.width(), editor.width(), ios_view()
check("(iOS's view of the editor is where the editor is)", before[2] == there() and before[2][0] > 0, before, there())
drawn = []


class Sizes(QObject):
    def eventFilter(self, obj, evt):  # noqa: N802
        if evt.type() == QEvent.Type.Resize:
            drawn.append((obj.objectName() or obj.text(), evt.size().width()))
        return False


sizes = Sizes()
table.installEventFilter(sizes)
editor.installEventFilter(sizes)
open_sidebar()
opened_at = middle.x()
check("the sidebar takes most of an upright phone's width", 300 <= opened_at <= 345, opened_at)
check("opened with nothing changed: no rows made again", not any(built), built)
check("the cards and the editor keep their size beside it", (table.width(), editor.width()) == before[:2] and not drawn, before, table.width(), drawn)
check("... and iOS's view of the editor moves with them", ios_view() == (before[2][0] + opened_at, *before[2][1:]), before[2], ios_view())
close_sidebar()
check("closed: all of it where it was", (table.width(), editor.width(), ios_view()) == before and not drawn, before, ios_view(), drawn)
if state is None:
    check("Browse's sidebar is a page", False)
    done()

page = state.page
view = page.web.view

# the rows are Anki's own


def flat(item, deep=0):
    icon = item.icon if isinstance(item.icon, str) else item.icon.path
    search = col.build_search_string(item.search_node) if item.search_node is not None else None
    out = [(deep, item.item_type.name, item.name, item.full_name, item.name_prefix, item.id, icon, item.expanded, search)]
    for n, child in enumerate(item.children):
        assert child._parent_item is item and child._row_in_parent == n
        out += flat(child, deep + 1)
    return out


side._kc_sidebar = None
root = side._root_tree()
tree.SidebarModel(side, root)  # (numbers them)
own = flat(root)
side._kc_sidebar = state
root = side._root_tree()
tree.SidebarModel(side, root)
waiting = sum(siderows.waiting(i) for s in root.children for i in s.children)
ours = flat(root)
check("every row as Anki makes it: name, place, icon, search", ours == own and len(own) > 700, len(own), len(ours),
      [x for x in zip(own, ours) if x[0] != x[1]][:2])
check("... but only when it is asked for", waiting >= 8, waiting)

# the page


def rows():
    return view.evaluate("""() => [...document.querySelectorAll('.sc:not(.off) .r')].filter(r => r.offsetParent)
        .map(r => [r.lastChild.textContent, +r.getAttribute('aria-level') - 1, r.getAttribute('aria-expanded')])""")


def shown(item, deep=0):
    """What Anki's list has: the rows in open ones."""
    out = []
    for n in range(side.model().rowCount(item)):
        index = side.model().index(n, 0, item)
        at = side.model().item_for_index(index)
        has = side.model().hasChildren(index)
        out.append([at.name, deep, ("true" if side.isExpanded(index) else "false") if has else None])
        if has and side.isExpanded(index):
            out += shown(index, deep + 1)
    return out


def anki():
    from aqt.qt import QModelIndex

    return shown(QModelIndex())


def rect(name, nth=0):
    return view.evaluate("""([t, n]) => { const r = [...document.querySelectorAll('.sc:not(.off) .r')].filter(r => r.lastChild.textContent === t)[n];
        r.scrollIntoView({block: 'nearest'}); const a = r.getBoundingClientRect(), i = r.children[1].getBoundingClientRect();
        return [i.left, a.top + a.height / 2, i.right]; }""", [name, nth])


def arrow(name, nth=0):
    x, y, _r = rect(name, nth)
    view.touchscreen.tap(x - 12, y)
    settle()


def tap(name, nth=0):
    _x, y, x = rect(name, nth)
    view.touchscreen.tap(x + 25, y)
    settle()


def hold(name):
    _x, y, x = rect(name)
    touch = page.web.context.new_cdp_session(view)
    touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x + 25, "y": y}]})
    view.wait_for_timeout(620)
    touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    view.wait_for_timeout(60)
    settle()


def index_of(full_name):
    item = next(i for i in walk(side.model().root) if i.full_name == full_name and i.item_type.name in ("TAG", "DECK"))
    return side.model().index_for_item(item)


def walk(item):
    for child in item.children:
        yield child
        yield from walk(child)


open_sidebar()
check("the page is what is seen, not Anki's list", page.seen() and not side.isVisible() and page.on())
check("it has Anki's rows", rows() == anki() and len(rows()) > 30, rows()[:4], anki()[:4])
names = [r[0] for r in rows()]
sections = [i.name for i in side.model().root.children]
check("a section opens and closes with a tap on its arrow", "Tags" in sections and "Decks" in sections)
arrow("Tags")
first = rows()
check("... and Anki's list with it", first != [] and first == anki(), len(first), len(anki()))
if "#AK_Step1" not in [r[0] for r in first]:
    arrow("Tags")
Web.log.clear()
arrow("#AK_Step1")
check("a tag opened: only its own rows are sent", len(Web.log) == 1 and Web.log[0].startswith("kcs.kids(") and "Topic" not in Web.log[0], Web.log)
arrow("#Source0")
check("... in both lists alike", rows() == anki() and "Topic_00" in [r[0] for r in rows()], len(rows()), len(anki()))
kept = {n.name: n.collapsed for n in col.tags.tree().children}
check("... and Anki keeps it open", kept["#AK_Step1"] is False and kept["#AK_Step2"] is True, kept)
tap("Topic_03")
check("a tap searches", b.current_search() == r"tag:#AK\_Step1::#Source0::Topic\_03", b.current_search())
check("... and marks the row, there and in Anki's list", view.evaluate("() => [...document.querySelectorAll('.cur')].map(r => r.lastChild.textContent)")
      == ["Topic_03"] and side.model().item_for_index(side.currentIndex()).name == "Topic_03")
check("a tap on a section with a search of its own searches as well", (tap("Tags"), b.current_search())[1] == "tag:_*", b.current_search())

# opened again
close_sidebar()
open_sidebar()  # (a section was opened: Anki keeps that, and it is a change like any other)
built.clear()
arrow("#Source1")
arrow("Topic_00", 1)
check("rows opened by hand are kept by Anki, and the sidebar's own are none the older for it",
      [n.collapsed for n in col.tags.tree().children[0].children[:3]] == [False, False, True] and state.made == col.mod, state.made, col.mod)
Web.log.clear()
close_sidebar()
open_sidebar()
check("opened again: nothing is made, nothing sent but a question whether the page is there",
      not any(built) and len(Web.log) == 1 and Web.log[0].startswith("kcs.here("), built, [x[:60] for x in Web.log])
check("... which it answers", not page.late.isActive())
close_sidebar()
col.tags.rename("Leech", "Leeches")
open_sidebar()
check("something changed meanwhile: made anew, and on the page", built[-1] is True and "Leeches" in [r[0] for r in rows()], built, len(rows()))
check("... with the same rows open and the same one chosen", "Topic_03" in [r[0] for r in rows()] and rows() == anki()
      and side.model().item_for_index(side.currentIndex()).name == "Tags", len(rows()), len(anki()))

# what is typed in the field
field = side.searchBar


def typed(text):
    field.setText(text)
    field.onSearch()
    settle()


typed("heart f")
found = [r[0] for r in rows()]
check("typed: the rows with it, under the ones they are in", found == ["Tags", "Cardiology", "Heart_Failure", LONG.rpartition("::")[2]], found)
typed("extended")
check("many rows: 300, and how many more there are", len([r for r in rows() if r[0] == "Extended"]) == 240
      and view.evaluate("() => document.querySelector('.note').textContent") == "", len(rows()))
sidefind.MOST = 100
typed("extende")
check("... more than a finger scrolls through: the first ones, and the number of the others",
      "140 more" in view.evaluate("() => document.querySelector('.note').textContent"), view.evaluate("() => document.querySelector('.note').textContent"))
sidefind.MOST = 300
typed("zzz")
check("nothing found says so", rows() == [] and view.evaluate("() => document.querySelector('.note').textContent") == "No Results")
typed("lecture 077")
tap("Lecture 077")
check("a found row searches as in the whole list", b.current_search() == '"deck:Top5::Block 09::Lecture 077"', b.current_search())
typed("")
check("cleared: the whole list, with that row open to be seen", rows() == anki() and "Lecture 077" in [r[0] for r in rows()], len(rows()), len(anki()))
check("... and in sight", view.evaluate("""() => { const r = document.querySelector('.sc:not(.off) .cur').getBoundingClientRect();
      return r.top > 0 && r.bottom < innerHeight; }"""))

# a finger that stays: Anki's menu
menus, choose = [], [""]


def fake_exec(menu, *_a):
    menus.append([a.text() for a in menu.actions() if a.text()])
    for action in menu.actions():
        if action.text() == choose[0]:
            action.trigger()


tree.QMenu.exec = QMenu.exec = fake_exec
sidepage.getText = lambda *_a, default="", **_k: (default + "_new", True)
at = b.current_search()
choose[0] = "Rename"
hold("Leeches")
check("held: Anki's menu for that row, and no search", len(menus) == 1 and {"Delete", "Rename"} <= set(menus[0]) and b.current_search() == at, menus)
side.refresh_if_needed()
settle()
check("Rename: asked for in a prompt, and renamed", "Leeches_new" in col.tags.all() and "Leeches_new" in [r[0] for r in rows()], len(rows()))
choose[0] = "Collapse"
menus.clear()
hold("Topic_03")
side.setExpanded(index_of("#AK_Step1"), False)
settle()
check("closed from Anki's side: closed on the page", rows() == anki() and "#Source0" not in [r[0] for r in rows()], len(rows()), len(anki()))

# the Select tool, and what was typed under it
actions = side.toolbar._action_group.actions()
actions[1].trigger()
settle()
check("Select: Anki's list, where several rows can be chosen", side.isVisible() and not page.seen())
painted = []


class Paints(QObject):
    def eventFilter(self, _obj, evt):  # noqa: N802
        if evt.type() == QEvent.Type.Paint:
            painted.append(evt.rect().height())
        return False


paints = Paints()
side.viewport().installEventFilter(paints)
bar = side.verticalScrollBar()
bar.setValue(0)
settle()
painted.clear()
bar.setValue(bar.value() + 90)
settle()
check("Anki's list scrolled by 90 points draws those, not all it shows", painted and max(painted) <= 100, painted, side.viewport().height())
field.setText("heart")
field.onSearch()
settle()
actions[0].trigger()
settle()
check("back: the page, with what was typed", page.seen() and not side.isVisible() and "Heart_Failure" in [r[0] for r in rows()] and len(rows()) < 9, rows()[:9])
actions[1].trigger()
typed("")
actions[0].trigger()
settle()
check("cleared under Select: the page's whole list, as Anki's", rows() == anki() and len(rows()) > 30, len(rows()), len(anki()))

# colors, a page that begins again, one that is silent
from aqt.theme import theme_manager  # noqa: E402

light = view.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--fg')")
theme_manager.night_mode = True
gui_hooks.theme_did_change()
settle()
check("dark: the page follows", view.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--fg')") != light and rows() == anki())
theme_manager.night_mode = False
gui_hooks.theme_did_change()
settle()
page.web.setHtml(sidelook.html(sidelook.look(), ""))  # (iOS ended the page's process, and Kioku loads it again)
view.wait_for_timeout(60)
settle()
check("the page begun again has everything", rows() == anki() and view.evaluate("() => document.getElementById('icons').textContent.length") > 1000, len(rows()))
check("no errors on the page", page.web.errors == [], page.web.errors)
b.search_for("")
settle()
table.selectRow(0)  # (a card chosen, so its editor is there)
settle()
turn(852, 393)
check("turned sideways: the cards beside the sidebar have the room that is left", middle.layout().isEnabled()
      and abs(middle.x() + middle.width() - 852) < 2 and table.width() + editor.width() > 460 and ios_view() == there(),
      middle.geometry(), table.width(), ios_view(), there())
turn(ui39.W, ui39.H)
check("... and back: aside again, at their own size", table.width() == before[0] and middle.x() > 300 and ios_view() == there(), table.width(),
      middle.geometry(), ios_view(), there())
close_sidebar()
check("... closed: where they were", (table.width(), editor.width()) == before[:2] and there()[0] == before[2][0] and ios_view() == there(), before, ios_view())
open_sidebar()
QGuiApplication.applicationState = staticmethod(lambda: Qt.ApplicationState.ApplicationActive)
Web.dead = True
for _ in range(3):
    page.silent()
settle()
check("a page that doesn't answer: Anki's list", side.isVisible() and not page.seen() and side.model().rowCount() == len(sections) and sidepage.failed != "")
Web.log.clear()
b.sidebar.cleanup()
check("Browse closed: the page goes with it", "cleanup" in Web.log and page.web is None
      and not any(getattr(h, "__self__", None) is page for h in gui_hooks.theme_did_change._hooks))
b.hide()

# another window, whose page can't be made


class Broken(Web):
    def setHtml(self, _html):  # noqa: N802
        Web.made.remove(self)
        raise RuntimeError("no page")


Web.dead = False
sidepage.failed = ""
sidepage.AnkiWebView = Broken
b = browse84.opened(env)
side = b.sidebar
open_sidebar()
check("a page that can't be made: Anki's list, with its rows", side.isVisible() and not browsetree.side_of(side).page.seen()
      and side.model() is not None and side.model().rowCount() == len(sections) and "no page" in sidepage.failed, sidepage.failed)
field = side.searchBar
typed("heart")
check("... which finds what is typed", ["Heart_Failure", 2, "true"] in anki(), anki())
b.sidebar.cleanup()
done()
