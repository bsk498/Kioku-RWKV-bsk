"""-117: the cursor stays where it is when Browse's editor saves (saveowner.py).

Anki's new editor (its real page, media server and engine; the page in Chromium) with a note in Browse. On the phone Qt has no active
window while a page has the keyboard: that is the stand-in here. Typing in the middle of a field, the save 0.6 s later, and where the
cursor is then; a change from elsewhere still comes into the field. Needs KIOKU_APP, KIOKU_REAL and Playwright.

    python3 t117.py [without]     (without: the kit's part left out, as up to -116; the first checks then fail)
"""
import json
import os
import queue
import sys
import threading
import time
import types

WITHOUT = "without" in sys.argv
sys.argv = [sys.argv[0]]
os.environ["ANKI_API_HOST"] = "0.0.0.0"  # (Anki's own way to let a page without its key in)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
import aqt.webview  # noqa: E402
from aqt import gui_hooks, mediasrv  # noqa: E402
from aqt.qt import QWidget  # noqa: E402
from kioku import webengine  # noqa: E402
from waitress import create_server  # noqa: E402

if WITHOUT:
    mediasrv.active_window_or_main = lambda: aqt.mw.app.activeWindow() or aqt.mw

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


mw, col = env.mw, env.mw.col
TEXT = "The {{c1::mitral valve}} is between {{c2::atrium}} and ventricle."
note = col.new_note(col.models.by_name("Cloze"))
note.fields[0] = TEXT
col.add_note(note, col.decks.id("Default"))

on_main: "queue.Queue" = queue.Queue()
to_page: "queue.Queue" = queue.Queue()
mw.taskman.run_on_main = on_main.put
mw.update_undo_actions = lambda: None
mw.reviewer = types.SimpleNamespace(card=None)
mw.app = types.SimpleNamespace(activeWindow=lambda: None)  # iOS: the page has the keyboard
browser = QWidget()
webengine._window_order.window = browser  # Kioku's own list of windows has it in front
web = types.SimpleNamespace(parentWidget=lambda: None, window=lambda: browser, eval=to_page.put)
real = aqt.webview.AnkiWebView if hasattr(aqt.webview.AnkiWebView, "on_operation_did_execute") else None
check("Anki's web view is the real one", real is not None)
owners = []


def executed(changes, handler):
    owners.append(handler)
    real.on_operation_did_execute(web, changes, handler)


gui_hooks.operation_did_execute.append(executed)

server = create_server(mediasrv.app, host="127.0.0.1", port=0)
threading.Thread(target=server.run, daemon=True).start()
mw.mediaServer = types.SimpleNamespace(getPort=lambda: int(server.effective_port), get_page=lambda n: None)
HOME = f"http://127.0.0.1:{server.effective_port}/"

DEEP = "let a = document.activeElement; while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;"
PUT = """(at) => { const f = document.querySelector('.rich-text-editable').shadowRoot.querySelector('anki-editable'); f.focus();
  const t = f.firstChild; f.getRootNode().getSelection().collapse(t, at); }"""
WHERE = "() => { " + DEEP + """ if (!a || a.localName !== 'anki-editable') return null; const s = a.getRootNode().getSelection();
  const r = document.createRange(); r.selectNodeContents(a); r.setEnd(s.focusNode, s.focusOffset); return [r.toString().length, a.textContent]; }"""


def fixed_checks(b):
    """-122 (editorfixed.py): the page keeps the screen's width, as Edit opens with the cursor in its first field."""
    from kioku import webscripts
    from kioku.custom.browse import editorfixed
    from kioku.custom.core import assets

    for scale in (0.85, 1):
        ctx = b.new_context(viewport={"width": 393, "height": 700}, is_mobile=True, has_touch=True)
        got = []
        for locked in (False, True):
            pg = ctx.new_page()
            pg.add_init_script("window.bridgeCommand = window.pycmd = () => {};")
            pg.goto(HOME + "editor/?mode=current")
            pg.wait_for_function("() => globalThis.loadNote", timeout=15000)
            if scale != 1:
                pg.evaluate(webscripts.zoom_js(scale))
            if locked:
                sent = []
                editorfixed._page([], types.SimpleNamespace(web=types.SimpleNamespace(eval=sent.append)))
                pg.evaluate(sent[0])
            pg.evaluate("(a) => loadNote(a)", {"nid": note.id, "notetypeId": note.mid, "focusTo": 0, "originalNoteId": None,
                                             "reviewerCardId": None, "deckId": None, "initial": True})
            pg.wait_for_function("() => { " + DEEP + " return a && a.localName === 'anki-editable'; }")
            before = pg.evaluate("[visualViewport.scale, innerWidth, document.scrollingElement.scrollWidth]")
            ctx.new_cdp_session(pg).send("Input.synthesizePinchGesture", {"x": 200, "y": 300, "scaleFactor": 1.6, "relativeSpeed": 2000})
            pg.wait_for_timeout(200)
            after, look = pg.evaluate("visualViewport.scale"), pg.evaluate(assets.load("browse/editorlook.js"))
            got.append((before, after, look))
            if locked:  # (the interface size changed while it is open)
                pg.evaluate(webscripts.zoom_js(0.7))
                pg.wait_for_timeout(200)
                again = pg.evaluate("document.querySelector('meta[name=viewport]').content")
                check(f"editor at {scale}: another interface size keeps it so",
                      again == "initial-scale=0.7, minimum-scale=0.7, maximum-scale=0.7, user-scalable=no", again)
            pg.close()
        (was, zoomed, _), (now, still, look) = got
        wide = round(393 / scale)
        check(f"editor at {scale}: Anki's page can be zoomed (what iOS does as a field takes the cursor)", zoomed > scale * 1.2, got[0])
        check(f"editor at {scale}: the kit's can't, and is as wide as the screen",
              abs(now[0] - scale) < .01 and abs(still - scale) < .01 and abs(now[1] - wide) <= 1 and now[1:] == was[1:], got[1])
        said = []
        editorfixed.logger, own = types.SimpleNamespace(info=lambda *a: said.append(a[0] % a[1:]), warning=lambda *a: said.append(a[0] % a[1:])), editorfixed.logger
        editorfixed._logged.update(fine=0, zoomed=0)
        editorfixed._told(look)
        put, editorfixed._put_back = editorfixed._put_back, lambda e: said.append(e)
        for _ in range(5):
            editorfixed._told([1.3, 300.0, 462, 12.0, "textarea 13px"], "back")
        editorfixed._told(look, "back")
        editorfixed._told(None, "back")
        editorfixed._put_back = put
        editorfixed.logger = own
        check(f"editor at {scale}: the log says how wide it is", "as wide as the screen" in said[0] and "20px" in said[0]
              and len([x for x in said if "is zoomed" in x]) == 3 and len([x for x in said if "as wide" in x]) == 1, said)
        check(f"editor at {scale}: one that is zoomed after all is set back each time", said.count("back") == 5, said)
        ctx.close()


def wide_checks(b):
    """-122 (editorfixed.py): nothing in a note makes the page wider than the screen."""
    from kioku.custom.browse import editorfixed

    m = col.models.by_name("Basic")
    n = col.new_note(m)
    n.fields[0], n.tags = "<table width=800><tr><td>one</td><td>two</td></tr></table>", ["Deck::" + "Cardiovascular_" * 6, "short"]
    col.add_note(n, col.decks.id("Default"))
    ctx = b.new_context(viewport={"width": 393, "height": 700}, is_mobile=True, has_touch=True)
    got = []
    for fixed in (False, True):
        pg = ctx.new_page()
        pg.add_init_script("window.bridgeCommand = window.pycmd = () => {};")
        pg.goto(HOME + "editor/?mode=current")
        pg.wait_for_function("() => globalThis.loadNote", timeout=15000)
        if fixed:
            pg.evaluate(editorfixed.fixed_js())
            pg.evaluate(editorfixed.fixed_js())  # (twice does no more)
        pg.evaluate("(a) => loadNote(a)", {"nid": n.id, "notetypeId": n.mid, "focusTo": 0, "originalNoteId": None, "reviewerCardId": None,
                                         "deckId": None, "initial": True})
        pg.wait_for_function("() => document.querySelectorAll('.tag-editor .tag').length === 2")
        got.append(pg.evaluate("""() => { const f = document.querySelector('.editor-field'), t = [...document.querySelectorAll('.tag-editor .tag')];
          const bin = t.map(e => e.querySelector('button').getBoundingClientRect().right); f.scrollLeft = 200;
          return {page: document.body.scrollWidth, bins: Math.max(...bin), way: getComputedStyle(f).overflowX, wide: f.scrollWidth > 700,
                  styles: document.querySelectorAll('#kc-fixed').length, tags: t.map(e => Math.round(e.getBoundingClientRect().width))}; }"""))
        pg.close()
    ctx.close()
    was, now = got
    check("editor: a long tag made the page wider than the screen", was["page"] > 420 and was["bins"] > 393, was)
    check("editor: it ends in … now, its bin on the screen", now["page"] == 393 and now["bins"] <= 390 and now["styles"] == 1
          and min(now["tags"]) == min(was["tags"]), got)
    check("editor: a table wider than its field moves inside it", now["way"] == "auto" and now["wide"], now)


def browse_checks(b):
    """-122: Browse's editor scrolls by itself (browseeditor.py), so what is too wide in it could be swiped sideways."""
    from kioku.custom.browse import browseeditor, editorfixed

    m = col.models.by_name("Basic")
    notes = []
    for word in ("one", "two"):
        n = col.new_note(m)
        n.fields[0], n.tags = f"<table width=800><tr><td>{word}</td><td>right</td></tr></table>", ["Deck::" + "Cardiovascular_" * 6]
        col.add_note(n, col.decks.id("Default"))
        notes.append(n)
    ctx = b.new_context(viewport={"width": 393, "height": 700}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.add_init_script("window.bridgeCommand = window.pycmd = () => {};")
    pg.goto(HOME + "editor/?mode=browser")
    pg.wait_for_function("() => globalThis.loadNote", timeout=15000)
    pg.evaluate(editorfixed.fixed_js())
    pg.evaluate(browseeditor.scroll_js())
    editor = types.SimpleNamespace(editorMode=types.SimpleNamespace(name="BROWSER"), nid=None, web=types.SimpleNamespace(eval=pg.evaluate))

    def load(n):
        pg.evaluate("(a) => loadNote(a)", {"nid": n.id, "notetypeId": n.mid, "focusTo": None, "originalNoteId": None,
                                         "reviewerCardId": None, "deckId": None, "initial": True})
        pg.wait_for_timeout(500)
        editor.nid = n.id
        browseeditor._loaded(editor)

    side = "document.querySelector('.editor-field').scrollLeft"
    load(notes[0])
    pg.evaluate(side + " = 200")
    moved = pg.evaluate(side)
    load(notes[0])
    same = pg.evaluate(side)
    load(notes[1])
    check("Browse: a wide field moved sideways stays so for its note, and the next note starts at its left", moved == same == 200 and pg.evaluate(side) == 0,
          [moved, same, pg.evaluate(side)])
    pg.locator(".tag-editor .tag").first.click()
    pg.wait_for_timeout(300)
    got = pg.evaluate("""() => { const b = document.querySelector('.note-editor'); b.scrollLeft = 150;
      return [getComputedStyle(b).overflowY, b.scrollWidth, b.clientWidth, b.scrollLeft, document.activeElement.localName]; }""")
    check("Browse: a long tag that is being edited doesn't let the editor move sideways", got[0] == "auto" and got[1] == got[2] and got[3] == 0 and got[4] != "body", got)
    ctx.close()


def page_side():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("KC_CHROMIUM"))
        fixed_checks(b)
        wide_checks(b)
        browse_checks(b)
        pg = b.new_page(viewport={"width": 462, "height": 500})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.add_init_script("window.bridgeCommand = window.pycmd = () => {};")

        def wait(seconds):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                try:
                    pg.evaluate(to_page.get_nowait())
                except queue.Empty:
                    pass
                pg.wait_for_timeout(20)

        pg.goto(HOME + "editor/?mode=browser")
        pg.wait_for_function("() => globalThis.loadNote", timeout=15000)
        pg.evaluate("(a) => loadNote(a)", {"nid": note.id, "notetypeId": note.mid, "focusTo": None, "originalNoteId": None,
                                         "reviewerCardId": None, "deckId": None, "initial": True})
        pg.wait_for_function("() => { const h = document.querySelector('.rich-text-editable'); const f = h && h.shadowRoot && "
                             "h.shadowRoot.querySelector('anki-editable'); return f && f.textContent.includes('mitral'); }")
        wait(.3)
        at = TEXT.index("}}")
        pg.evaluate(PUT, at)
        wait(.2)
        check("the cursor is before the closing brackets", pg.evaluate(WHERE) == [at, TEXT], pg.evaluate(WHERE))
        pg.keyboard.type("s")
        now = TEXT[:at] + "s" + TEXT[at:]
        check("a letter typed there", pg.evaluate(WHERE) == [at + 1, now], pg.evaluate(WHERE))
        wait(1.6)
        check("it is saved", col.get_note(note.id).fields[0] == now, col.get_note(note.id).fields[0])
        check("Browse is told that the save is its own", owners and owners[-1] is browser, owners)
        check("and the cursor is where it was", pg.evaluate(WHERE) == [at + 1, now], pg.evaluate(WHERE))
        pg.keyboard.type("!")
        wait(1.2)
        want = now[:at + 1] + "!" + now[at + 1:]
        check("the next letter goes there too", col.get_note(note.id).fields[0] == want, col.get_note(note.id).fields[0])

        # -118 (cursorkeys.py): ‹ and › in the toolbar, put there as Anki does
        buttons = []
        from kioku.custom.browse import cursorkeys

        cursorkeys._buttons(buttons, types.SimpleNamespace(web=types.SimpleNamespace(eval=to_page.put)))
        to_page.put("require('anki/ui').loaded.then(() => require('anki/NoteEditor').instances[0].toolbar.toolbar.append({"
                    "component: editorToolbar.AddonButtons, id: 'addons', props: {buttons: %s}})); 0" % json.dumps(buttons))
        wait(.5)
        left, right = pg.locator(".kc-cursor[data-by='-1']"), pg.locator(".kc-cursor[data-by='1']")
        box = left.bounding_box()
        check("‹ and › in the toolbar, wide enough for a finger", box and box["width"] >= 44, box)
        shot = os.environ.get("KC_SHOT")
        if shot:
            pg.screenshot(path=shot)
        here = at + 2
        pg.evaluate(PUT.replace("f.firstChild", "[...f.childNodes].find(n => n.length > at)"), here)
        left.click()
        check("‹: one character back, the field keeps the keyboard", pg.evaluate(WHERE) == [here - 1, want], pg.evaluate(WHERE))
        right.click(), right.click()
        check("›: one character on", pg.evaluate(WHERE) == [here + 1, want], pg.evaluate(WHERE))
        left.click(delay=900)
        held = pg.evaluate(WHERE)[0]
        check("held: it goes on", here - 12 < held < here - 2, held)
        wait(.4)
        check("and stops with the finger", pg.evaluate(WHERE)[0] == held)
        pg.locator(".label-container, .field-container").first.hover()
        pg.evaluate("() => [...document.querySelectorAll('span')].find(e => /plain|HTML/i.test(e.title || e.className || '') && e.onclick !== undefined && e.closest('.label-container, .field-state, .editor-field'))?.click()")
        wait(.8)
        mirror = "document.querySelector('.CodeMirror') && document.querySelector('.CodeMirror').CodeMirror"
        if pg.evaluate("() => !!(%s)" % mirror):
            pg.evaluate("() => { const c = %s; c.focus(); c.setCursor({line: 0, ch: 10}); }" % mirror)
            left.click()
            check("in the HTML view too", pg.evaluate("() => %s.getCursor().ch" % mirror) == 9, pg.evaluate("() => %s.getCursor().ch" % mirror))
        else:
            check("the HTML view opens", False)

        # -120 (browseeditor.py): the tags after the fields, the toolbar in its place, the line typed in kept in sight
        from kioku.custom.browse import browseeditor

        tags = "() => { const t = document.querySelector('.tag-editor').getBoundingClientRect(), f = [...document.querySelectorAll('.field-container')].pop().getBoundingClientRect(); return [t.top, t.bottom, f.bottom, innerHeight]; }"
        pg.set_viewport_size({"width": 462, "height": 700})
        wait(.3)
        low = pg.evaluate(tags)
        browseeditor._page([], types.SimpleNamespace(web=types.SimpleNamespace(eval=to_page.put), editorMode=types.SimpleNamespace(name="ADD_CARDS")))
        wait(.1)
        check("tags: at the page's edge as Anki has them, and so in Add", low[3] - low[1] < 20 and pg.evaluate(tags) == low, low)
        browseeditor._page([], types.SimpleNamespace(web=types.SimpleNamespace(eval=to_page.put), editorMode=types.SimpleNamespace(name="BROWSER")))
        wait(.3)
        at700 = pg.evaluate(tags)
        pg.set_viewport_size({"width": 462, "height": 520})
        wait(.3)
        at520 = pg.evaluate(tags)
        check("tags: in Browse after the last field, and still when the page's height changes", at700[:3] == at520[:3] and 0 < at700[0] - at700[2] < 60, (at700, at520))
        if shot:
            pg.screenshot(path=shot.replace(".png", "-tags.png"))
        pg.evaluate("(t) => { const f = [...document.querySelectorAll('.rich-text-editable')].pop().shadowRoot.querySelector('anki-editable'); f.focus(); f.innerHTML = t; const s = f.getRootNode().getSelection(); s.collapse(f.lastChild, 3); }", "line<br>" * 30 + "last")
        wait(.2)
        see = """() => { %s const r = a.getRootNode().getSelection().getRangeAt(0).getClientRects()[0], b = document.querySelector('.editor-toolbar').getBoundingClientRect();
          return [r.top, r.bottom, b.top, b.bottom, innerHeight]; }""" % DEEP
        for high in (700, 330, 260, 480):
            pg.set_viewport_size({"width": 462, "height": high})
            wait(.25)
            r = pg.evaluate(see)
            check(f"{high} high: the line typed in is in sight, under the toolbar", r[2] == 0 and r[3] <= r[0] and r[1] <= r[4], r)
        pg.mouse.move(200, 200)
        pg.mouse.wheel(0, -5000)
        wait(.2)
        check("and the fields scroll up again", pg.evaluate("document.querySelector('.note-editor').scrollTop") == 0)
        pg.mouse.wheel(0, 9000)
        wait(.2)
        end_ = pg.evaluate(tags)
        check("down to the tags", end_[1] <= end_[3], end_)
        # -121: a short note scrolls as well, and its last line reaches the middle; another note begins at its top
        pg.evaluate("() => { const f = [...document.querySelectorAll('.rich-text-editable')].pop().shadowRoot.querySelector('anki-editable'); f.innerHTML = 'short'; }")
        for high in (700, 480, 300):
            pg.set_viewport_size({"width": 462, "height": high})
            wait(.2)
            play = pg.evaluate("() => { const b = document.querySelector('.note-editor'); b.scrollTop = 1e6; return [b.scrollTop, b.scrollHeight - b.clientHeight]; }")
            last = pg.evaluate(tags)
            check(f"{high} high: a short note scrolls too, by what a finger needs", play[0] >= 80 and last[2] <= last[3] * .62, (play, last))
        layers = pg.evaluate("""() => { const z = (e) => +getComputedStyle(e).zIndex || 0;
          return [z(document.querySelector('.editor-toolbar')), Math.max(0, ...[...document.querySelectorAll('.field-container *')].map(z))]; }""")
        check("the toolbar is above whatever is in the fields", layers[0] > layers[1], layers)
        # a cursor on an empty line has no box of its own: the page stays (it went to the field's top at each ‹ ›)
        for name, gap in (("<br><br>", "<br><br>"), ("<div><br></div>", "<div><br></div>")):
            pg.set_viewport_size({"width": 393, "height": 330})
            pg.evaluate("(t) => { const f = document.querySelector('.rich-text-editable').shadowRoot.querySelector('anki-editable'); f.innerHTML = t; f.focus(); }",
                        gap.join("Paragraph %d has a few words. " % i * 6 for i in range(8)))
            wait(.2)
            went = pg.evaluate("""() => { %s const s = a.getRootNode().getSelection(), box = document.querySelector('.note-editor'), out = [];
              const texts = [...a.childNodes].filter((n) => n.nodeType === 3); s.collapse(texts[5], texts[5].length - 1); kcReveal();
              for (let i = 0; i < 5; i++) { kcCursor(1); out.push(Math.round(box.scrollTop)); } return out; }""" % DEEP)
            check(f"over an empty line ({name}) the page stays with the cursor", min(went) > 100 and max(went) - min(went) < 120, went)
        bar = pg.evaluate("""() => [document.querySelector('.editor-toolbar').offsetHeight, parseFloat(getComputedStyle(document.querySelector('.note-editor')).scrollPaddingTop)]""")
        check("a line that is typed in comes below the toolbar, however many rows it has", bar[0] > 0 and bar[1] == bar[0] + 6, bar)
        pg.set_viewport_size({"width": 462, "height": 300})
        pg.evaluate("document.activeElement && document.activeElement.blur()")
        wait(.2)
        web = types.SimpleNamespace(eval=to_page.put)
        ed = types.SimpleNamespace(web=web, nid=5, editorMode=types.SimpleNamespace(name="BROWSER"))
        browseeditor._loaded(ed)
        wait(.1)
        check("another note begins at its top", pg.evaluate("document.querySelector('.note-editor').scrollTop") == 0)
        pg.evaluate("document.querySelector('.note-editor').scrollTop = 60")
        browseeditor._loaded(ed)
        wait(.1)
        check("... the same one, loaded anew, stays where it is", pg.evaluate("document.querySelector('.note-editor').scrollTop") == 60)
        other = types.SimpleNamespace(id=9)
        script = "setFields([]); focusField(1);"
        check("... and Next Card while a field is edited goes to that field, not to the top",
              browseeditor._asked(script, other, ed) == script and ed._kc_at == 9)
        ed.nid = 9
        browseeditor._loaded(ed)
        wait(.1)
        check("... so the page stays there", pg.evaluate("document.querySelector('.note-editor').scrollTop") == 60)
        browseeditor._asked("focusField(null);", types.SimpleNamespace(id=10), ed)
        check("... only then", ed._kc_at == 9)

        def elsewhere():
            other = col.get_note(note.id)
            other.fields[0] = "Changed elsewhere"
            gui_hooks.operation_did_execute(col.update_note(other), mw)

        on_main.put(elsewhere)
        wait(1.2)
        text = pg.evaluate("() => document.querySelector('.rich-text-editable').shadowRoot.querySelector('anki-editable').textContent")
        check("a change from elsewhere still comes into the field", text == "Changed elsewhere", text)
        if errors:
            print("page errors:", errors[:3])
        b.close()


def side():
    try:
        page_side()
    except Exception as e:  # noqa: BLE001
        check("the page", False, repr(e)[:600])
    over.set()


over = threading.Event()
threading.Thread(target=side, daemon=True).start()
end = time.monotonic() + 60
while not over.is_set() and time.monotonic() < end:
    try:
        on_main.get(timeout=.01)()
    except queue.Empty:
        pass
    env.settle(1)
check("in time", over.is_set())
print("FAILED: " + ", ".join(failed) if failed else "all passed")
sys.stdout.flush()
os._exit(bool(failed))
