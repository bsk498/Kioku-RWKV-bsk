"""recover.py: what is drawn again when a page's process ends, in each
screen and for each set of pages; waiting while Kioku is in the background;
falling back to Kioku's reload."""
import sys, types

import paths

paths.fakes()
import aqt
from aqt.qt import QApplication, QTimer, Qt
from aqt.sound import av_player
from kioku import custom, mediaserver
from kioku.custom.core import pages
from kioku.custom.system import recover

log: list = []


class Native:
    def __init__(self, addr):
        self.ptr = types.SimpleNamespace(value=addr)

    def reload(self):
        log.append(("reload", self.ptr.value))


class Web:
    def __init__(self, name, addr):
        self.name, self.native = name, Native(addr)

    def page(self):
        return types.SimpleNamespace(_web=types.SimpleNamespace(webview=self.native))

    def eval(self, js):
        log.append((self.name + ".eval", js))

    def stdHtml(self, *a, **k):
        log.append((self.name + ".stdHtml",))

    def adjustHeightToFit(self):
        pass


class Reviewer:
    def __init__(self, mw):
        self.mw, self.web, self.bottom = mw, mw.web, types.SimpleNamespace(web=mw.bottomWeb)
        self.card = types.SimpleNamespace(id=1, ord=2, user_flag=lambda: 3,
                                          note=lambda: types.SimpleNamespace(has_tag=lambda tag: tag == "marked"))
        self.state = "question"
        self._reps = 5
        self.fail = False

    def _initWeb(self):
        if self.fail:
            raise RuntimeError("no page")
        self._reps = 0
        log.append("_initWeb")

    def _showQuestion(self):
        av_player.play_tags(["q.mp3"])  # as the fork does
        log.append("_showQuestion")

    def _render_answer(self):
        av_player.play_tags(["a.mp3"])
        log.append("_render_answer")

    def _showAnswerButton(self):
        log.append("_showAnswerButton")

    def _showEaseButtons(self):
        log.append("_showEaseButtons")

    def _bottomHTML(self):
        return "<bar>"


class DeckBrowser:
    def __init__(self):
        self._render_data = object()

    def _DeckBrowser__renderPage(self, offset):
        log.append(("deck page", offset))

    def refresh(self):
        log.append("deck refresh")

    def _drawButtons(self):
        log.append("deck buttons")


class Overview:
    def refresh(self):
        log.append("overview refresh")

    def _renderBottom(self):
        log.append("overview bottom")


class Toolbar:
    def draw(self):
        log.append("toolbar.draw")

    def redraw(self):
        log.append("toolbar.redraw")


def make(state="review"):
    mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta={custom.config.KEY: {}}), state=state, col=object())
    mw.toolbarWeb, mw.web, mw.bottomWeb = Web("top", 101), Web("main", 102), Web("bottom", 103)
    mw.toolbar, mw.deckBrowser, mw.overview = Toolbar(), DeckBrowser(), Overview()
    mw.reviewer = Reviewer(mw)
    aqt.mw = mw
    log.clear()
    mediaserver.calls.clear()
    av_player.played.clear()
    recover._dead.clear()
    recover._recent.clear()
    recover._scheduled = recover._waiting = False
    QTimer.pending.clear()
    QApplication.app.state = Qt.ApplicationState.ApplicationActive
    return mw


def end(*addrs):
    return [recover.ended(a) for a in addrs]


def names():
    return [x if isinstance(x, str) else x[0] for x in log]


# 1. review, question side, the card's page
mw = make()
assert end(102) == [True]
assert log == [] and len(QTimer.pending) == 1 and QTimer.pending[0][0] == recover.COALESCE_MS
QTimer.run()
assert mediaserver.calls == ["ensure_running"]
assert log == ["_initWeb", "_showQuestion"], log
assert av_player.played == [], "sound must not play again"
assert "play_tags" not in av_player.__dict__
av_player.play_tags(["later.mp3"])
assert av_player.played == [["later.mp3"]]  # sound works again afterwards
print("review, question, main:", log)

# 2. review, answer side, all three end together: one pass, the right order
mw = make()
mw.reviewer.state = "answer"
assert end(103, 102, 101) == [True, True, True]
assert len(QTimer.pending) == 1
QTimer.run()
assert names() == ["toolbar.draw", "toolbar.redraw", "_initWeb", "main.eval", "main.eval", "main.eval",
                   "_showAnswerButton", "_render_answer"], names()
assert log[3][1] == 'document.body.className = "card card3 mobile";', log[3]
assert [x[1] for x in log[4:6]] == ["_drawFlag(3);", "_drawMark(true);"], log[4:6]
assert av_player.played == []
print("review, answer, all three:", names())

# 3. review, only the bottom bar: the kit's own rebuild (question, then answer)
mw = make()
assert end(103) == [True]
QTimer.run()
assert names() == ["bottom.stdHtml", "_showAnswerButton"], names()
mw = make()
mw.reviewer.state = "answer"
end(103)
QTimer.run()
assert names() == ["bottom.stdHtml", "_showAnswerButton", "_showEaseButtons"], names()
print("review, bottom only:", names())

# 4. between cards: the next card makes the pages
mw = make()
mw.reviewer.card = None
end(102)
QTimer.run()
assert log == [] and mw.reviewer._reps is None
print("review, no card: pages left to the next card (_reps None)")

# 5. deck list
mw = make("deckBrowser")
end(102)
QTimer.run()
assert log == [("deck page", None)], log
mw = make("deckBrowser")
mw.deckBrowser._render_data = None
end(102, 103)
QTimer.run()
assert log == ["deck refresh"], log
mw = make("deckBrowser")
end(103)
QTimer.run()
assert log == ["deck buttons"], log
print("deck list: page from held data / refresh without it / buttons only")

# 6. overview
mw = make("overview")
end(102)
QTimer.run()
assert log == ["overview refresh"], log
mw = make("overview")
end(103)
QTimer.run()
assert log == ["overview bottom"], log
print("overview: page and buttons / buttons only")

# 7. top bar alone
mw = make()
end(101)
QTimer.run()
assert log == ["toolbar.draw", "toolbar.redraw"], log
print("top bar:", log)

# 8. other web views, or switched off: Kioku's own reload
mw = make()
assert end(999, None) == [False, False] and not QTimer.pending
mw.pm.meta[custom.config.KEY] = {"recover_pages": False}
assert end(102) == [False]
mw.pm.meta[custom.config.KEY] = {"enabled": False}
assert end(102) == [False]
print("another page, or switched off: left to Kioku")

# 9. screens Anki doesn't draw this way, or no collection: reloaded
mw = make("profileManager")
end(102, 103)
QTimer.run()
assert log == [("reload", 103), ("reload", 102)] or log == [("reload", 102), ("reload", 103)], log
mw = make()
mw.col = None
end(102)
QTimer.run()
assert log == [("reload", 102)], log
print("other screens / no collection: reloaded as before")

# 10. drawing fails: reloaded as before
mw = make()
mw.reviewer.fail = True
end(102, 103)
import logging
logging.disable(logging.CRITICAL)
QTimer.run()
logging.disable(logging.NOTSET)
assert sorted(log) == [("reload", 102), ("reload", 103)], log
print("drawing raises: both pages reloaded")

# 11. in the background nothing is drawn until Kioku is active
mw = make()
QApplication.app.state = Qt.ApplicationState.ApplicationSuspended
end(102, 103, 101)
QTimer.run()
assert log == [] and recover._waiting and recover._dead == {"top", "main", "bottom"}
recover._app_state(Qt.ApplicationState.ApplicationInactive)
assert not QTimer.pending
QApplication.app.state = Qt.ApplicationState.ApplicationActive
recover._app_state(Qt.ApplicationState.ApplicationActive)
assert len(QTimer.pending) == 1
QTimer.run()
assert names() == ["toolbar.draw", "toolbar.redraw", "_initWeb", "_showQuestion"], names()
assert not recover._waiting and not recover._dead
recover._app_state(Qt.ApplicationState.ApplicationActive)  # nothing more to do
assert not QTimer.pending
print("background: waits, then one pass when active")

# 12. a second end while the first pass is pending joins it; a later one gets its own
mw = make()
end(102)
end(102)
assert len(QTimer.pending) == 1
QTimer.run()
end(103)
assert len(QTimer.pending) == 1
QTimer.run()
assert names() == ["_initWeb", "_showQuestion", "bottom.stdHtml", "_showAnswerButton"], names()
print("repeat and late ends:", names())

# 13. the card count in the log line
pages.dress(recover._new_page, "Reviewer")
pages._dress(None, type("Reviewer", (), {})())
for _ in range(3):
    recover._card_shown()
assert recover._cards_on_page == 3
pages._dress(None, type("DeckBrowser", (), {})())
assert recover._cards_on_page == 3
pages._dress(None, type("Reviewer", (), {})())
assert recover._cards_on_page == 0
print("cards on the review page counted per page")
# 14. a page that keeps ending isn't drawn again without end
mw = make()
recover._recent.clear()
clock = [5000.0]
recover.time = types.SimpleNamespace(monotonic=lambda: clock[0])
results = []
for i in range(6):
    results.append(recover.ended(102))
    QTimer.run()
    clock[0] += 2
assert results == [True, True, True, False, False, False], results
assert names().count("_initWeb") == 3
assert recover.ended(103) is True          # another page is still looked after
QTimer.run()
clock[0] += 40                             # quiet for a while: looked after again
assert recover.ended(102) is True
QTimer.run()
print("a page ending 6 times in 12 s: drawn again 3 times, then left to Kioku's reload; later, again")
print("OK")
