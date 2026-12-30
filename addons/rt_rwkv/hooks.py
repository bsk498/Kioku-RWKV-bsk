"""The add-on's parts put together, and what Anki tells them: the profile, the screen shown, each card and answer,
changes made elsewhere, the messages of its pages, the Tools menu.

A card must not wait for the add-on. The bar is drawn a moment after the card, files are written after that, and
what is learnt from the review log waits until the app has started and no review is on.
"""

from __future__ import annotations

import os
import sys
import time
from functools import cached_property

from . import barplace, config, homebuttons
from .bar import DISPLAY_KEYS, Bar
from .estimate import Estimator
from .files import WEB
from .kit import kit
from .nudges import Nudges
from .oldaddon import offer_disable_old
from .rwkv import on_queue_refresh
from .tasks import log
from .tracker import FLUSH_EVERY, Tracker
from .training import RETRAIN_HOURS

LEARN_MS = 8000  # after the start: the review log is read, see Addon._learn
LEARN_LATER_MS = 2000  # ... or after the review that was on then
DECK_NAME_MS = 400  # after the overview shows
MESSAGE = "rt_rwkv:"  # what the messages of the add-on's bar and buttons begin with


def settings_opener():
    """Another settings screen's (set on the package, see __init__.py)."""
    return getattr(sys.modules[__package__], "settings_opener", None)


class Addon:
    def __init__(self, mw):
        self.mw = mw
        self.package = mw.addonManager.addonFromModule(__name__)
        self.tracker = Tracker(
            idle_minutes_fn=lambda: config.get()["idle_new_session_minutes"],
            current_p_fn=lambda card: self.est.rwkv.r_before_flip(card),
            p_again_fn=lambda card: self.est.rwkv.p_again(card),
            pred_fn=lambda card, kind, r: self.est.predict_pass(card, kind, r),
            keep_fn=lambda: config.get()["save_data"],
        )
        self.est = Estimator(mw, self.tracker)
        self.bar = Bar(mw, self.est, self.package)
        self.tab_y: int | None = None  # where the swiped-off bar's tab is, in %, when not where it was left
        self.dashboard_action = None
        self.nudges = Nudges(self.tracker, self.est)
        self._deck_name: str | None = None
        self._to_learn = False
        self._learnt_until = 0.0  # the end of the day the review log was read on
        self._messages = {
            "painted": self.tracker.loads.painted,
            "size": barplace.keep_size,
            "place": barplace.keep_place,
            "away": self._away,
            "tab": self._tab,
            "newsession": lambda _: self._new_session(),
            "settings": lambda _: self.open_settings(),
            "dashboard": lambda _: self.dashboard.show("session"),
            "days": lambda _: self.dashboard.show("days"),
            "accuracy": lambda _: self.dashboard.show("accuracy"),
        }

    @cached_property
    def dashboard(self):
        """Made when it is first asked for: its tabs, charts and queries are no work of the app's start."""
        from .dashboard import Dashboard

        dashboard = Dashboard(self.mw, self.tracker, self.est, self.on_settings_saved)
        dashboard.open_settings = self.open_settings
        dashboard.settings_elsewhere = lambda: settings_opener() is not None
        self.tracker.on_change.append(dashboard.session_changed)
        return dashboard

    def _on_theme_change(self) -> None:
        if "dashboard" in self.__dict__:
            self.dashboard.on_theme_change()

    # ---- setup -----------------------------------------------------------------------
    def install(self) -> None:
        from aqt import gui_hooks

        manager = self.mw.addonManager
        manager.setWebExports(__name__, r"web/.*\.(js|css|svg)")
        manager.setConfigAction(__name__, self.open_settings)
        for hook, handler in (
            (gui_hooks.main_window_did_init, self.add_menu),
            (gui_hooks.main_window_did_init, self._watch_app),
            (gui_hooks.profile_did_open, self.on_profile_open),
            (gui_hooks.profile_will_close, self.on_profile_close),
            (gui_hooks.webview_will_set_content, self.bar.on_webview_content),
            (gui_hooks.webview_did_receive_js_message, self.on_js_message),
            (gui_hooks.reviewer_did_show_question, self.on_show_question),
            (gui_hooks.reviewer_did_show_answer, self.on_show_answer),
            (gui_hooks.reviewer_did_answer_card, self.on_answer),
            (gui_hooks.reviewer_will_answer_card, self.on_will_answer),
            (gui_hooks.state_did_undo, self.on_undo),
            (gui_hooks.operation_did_execute, self.on_operation),
            (gui_hooks.state_did_change, self.on_state_change),
            (gui_hooks.state_shortcuts_will_change, self.on_shortcuts),
            (gui_hooks.overview_will_render_content, self.bar.on_overview),
            (gui_hooks.deck_browser_will_render_content, homebuttons.add),
            (gui_hooks.theme_did_change, self._on_theme_change),
        ):
            hook.append(handler)
        self.tracker.on_change.append(self.bar.refresh)
        self.tracker.on_flush.append(lambda: self.est.predictor.retrain(self.mw, self.tracker.flushed))
        self.est.on_landed.append(self.bar.landed)
        on_queue_refresh(self.tracker.loads.refresh_started, self._counts_landed)

    def add_menu(self) -> None:
        from aqt.qt import QAction, QIcon, QMenu

        mw = self.mw
        menu = QMenu("Remaining Time", mw)
        menu.setIcon(QIcon(os.path.join(WEB, "icon.svg")))

        def add(label: str, action) -> QAction:
            item = QAction(label, mw)
            item.triggered.connect(lambda _=False: action())
            menu.addAction(item)
            return item

        self.dashboard_action = add("Dashboard…", lambda: self.dashboard.show("session"))
        self._set_dashboard_shortcut()
        add("Settings…", self.open_settings)
        menu.addSeparator()
        add("Reset session", self.tracker.reset)
        add("Hide / show timer", self.toggle_bar)
        mw.form.menuTools.addMenu(menu)

    def _set_dashboard_shortcut(self) -> None:
        from aqt.qt import QKeySequence

        self.dashboard_action.setShortcut(QKeySequence(config.get()["dashboard_shortcut"] or ""))

    def _watch_app(self) -> None:
        from aqt.qt import QGuiApplication

        app = QGuiApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(self.on_app_state)

    # ---- the profile and the app -----------------------------------------------------
    def on_profile_open(self) -> None:
        if self.tracker.restore():
            log("continuing the saved session")
        # yesterday's until the first screen is done and the review log can be read (_learn)
        self.est.trainer.load()
        self.est.predictor.load()
        self.est.averages.settled = False
        self._to_learn = True
        self.mw.progress.single_shot(LEARN_MS, self._learn, False)
        offer_disable_old(self.mw)

    def _learn(self) -> None:
        """Today's reading of the review log (up to 60,000 answers, read and fitted in the background): not
        beside a review, unless there is nothing to go by yet."""
        if not self._to_learn or self.mw.col is None:
            return
        if self.mw.state == "review" and self.est.model is not None:
            return  # (on_state_change asks again)
        self._to_learn = False
        self._learnt_until = self.est.day()[1]
        self.est.averages.settled = True
        for start in (self.est.trainer.retrain, self._learn_predictor, self.est.averages.get):
            try:
                start()
            except Exception as e:
                log("learning from the review log failed:", e)
        learned = self.est.model.meta.get("trained_at") if self.est.model is not None else None
        if learned and not self.est.trainer.busy:  # (too short ago to do it again: later today)
            self._learnt_until = min(self._learnt_until, learned + RETRAIN_HOURS * 3600)

    def _learn_predictor(self) -> None:
        if self.est.predictor.fit is None:
            self.est.predictor.retrain(self.mw)

    def on_app_state(self, state) -> None:
        """The app is left: iOS may end it without a word, so the last answers are written now."""
        from aqt.qt import Qt

        if state != Qt.ApplicationState.ApplicationActive and self.tracker.unsaved:
            self.tracker.save()
        if state == Qt.ApplicationState.ApplicationSuspended:
            self.tracker.flush_predictions()
        if state == Qt.ApplicationState.ApplicationActive and self.mw.col is not None:
            if self.tracker.session is not self.tracker.ensure():  # (idle too long meanwhile, a card on the screen)
                self.bar.refresh()
            self._new_day(LEARN_MS)

    def _new_day(self, ms: int) -> None:
        """An app that stays open, or was suspended over night, doesn't start again: on the next day it learns all the
        same, as it is come back to or a review is left."""
        if self._to_learn or not self._learnt_until or time.time() < self._learnt_until:
            return
        self._to_learn, self.est.averages.settled = True, False
        self.mw.progress.single_shot(ms, self._learn, False)

    def on_undo(self, undone) -> None:
        """An answer changes its deck too (the counts of today). A card that comes back because its burying was
        undone, or that is drawn again after a note's edit was, keeps the answer it may just have had."""
        if getattr(getattr(undone, "changes", None), "deck", True):
            self.tracker.on_undo()

    def on_profile_close(self) -> None:
        self._to_learn, self._learnt_until = False, 0.0
        self._deck_name = None
        self.tracker.flush_predictions()
        self.tracker.save()
        self.tracker.forget_limits()
        self.est.forget_collection()

    def on_operation(self, changes, handler) -> None:
        """A change made outside the reviewer (cards moved or reset, reviews deleted, the
        hour a new day starts) may alter today's answers: they are read again in full.

        Every answer is an operation of the reviewer's with `deck` set (the deck's counts for today), but the
        reviewer's own operations rename no deck: from it only a change of presets counts, or the deck's name
        and the answers' time caps, kept to save calls to the collection, would be forgotten at every answer."""
        own = handler is self.mw.reviewer
        deck, card, settings = (not own and getattr(changes, k, False) for k in ("deck", "card", "config"))
        if deck:
            self._deck_name = None  # renamed
        if deck or settings or getattr(changes, "deck_config", False):
            self.tracker.forget_limits()  # an answer's time cap may have changed
        if deck or settings or card:
            self.est.changed_elsewhere(day=bool(settings))  # (the day's start hour is a setting)

    # ---- the screen shown ------------------------------------------------------------
    def on_state_change(self, new_state: str, old_state: str) -> None:
        if new_state != "review" or old_state != "review":
            # the overview's deck is the one studied next: its name, looked up there, is kept
            if not (new_state == "review" and old_state == "overview"):
                self._deck_name = None
            self.est.rwkv.forget_deck()
        if new_state == "overview":
            self.mw.progress.single_shot(DECK_NAME_MS, self._prefetch_deck_name, False)
        if new_state != "review":
            self.tracker.left_review()
            if old_state == "review" and "dashboard" in self.__dict__:  # (no card comes after a deck's last answer)
                self.dashboard.answered()
            if old_state == "review" and self._to_learn:
                self.mw.progress.single_shot(LEARN_LATER_MS, self._learn, False)
            elif old_state == "review":
                self._new_day(LEARN_LATER_MS)

    def _current_deck_name(self) -> str:
        """The deck being studied, asked once per visit to the review screen: two calls to the collection."""
        if self._deck_name is None:
            try:
                decks = self.mw.col.decks
                self._deck_name = kit("deck_name") or decks.name(decks.get_current_id())
            except Exception:
                return ""
        return self._deck_name

    def _prefetch_deck_name(self) -> None:
        """A moment after the overview shows: at the visit's first card RWKV's queue work holds the collection,
        and the name took 70-170 ms."""
        if getattr(self.mw, "state", None) == "overview":
            self._current_deck_name()

    def on_shortcuts(self, state: str, shortcuts: list) -> None:
        if state != "review":
            return
        conf = config.get()
        for key, action in (("reset_shortcut", self.tracker.reset), ("toggle_shortcut", self.toggle_bar)):
            if conf[key]:
                shortcuts.append((conf[key], action))

    # ---- the card --------------------------------------------------------------------
    def on_show_question(self, card) -> None:
        deck = self._current_deck_name()
        began = time.perf_counter()
        self.tracker.on_show_question(card, deck)
        self._took(began)
        # the card is drawn first; the bar follows a moment later
        self.mw.progress.single_shot(0, self._deferred_refresh, False)

    def _deferred_refresh(self) -> None:
        began = time.perf_counter()
        self.bar.refresh()
        self._took(began)
        self.tracker.save_waiting()
        if len(self.tracker.pending_predictions) >= FLUSH_EVERY:
            self.tracker.flush_predictions(background=True)
        if "dashboard" in self.__dict__:
            self.dashboard.answered()

    def _took(self, began: float) -> None:
        self.tracker.loads.add_own(1000 * (time.perf_counter() - began))

    def on_show_answer(self, card) -> None:
        self.tracker.on_show_answer(card)
        self.bar.refresh()

    def on_will_answer(self, ease_tuple, reviewer, card):
        if ease_tuple and ease_tuple[0]:
            self.tracker.loads.pressed()
        return ease_tuple

    def on_answer(self, reviewer, card, ease: int) -> None:
        self.tracker.loads.saved()
        self.tracker.on_answer(card, ease)
        self.tracker.save_soon()
        self.est.answered(card.id)
        self.nudges.after_answer(config.get())

    def _counts_landed(self, reviewer) -> None:
        self.tracker.loads.refresh_finished()
        if reviewer.state in ("question", "answer"):  # (flipped before RWKV had counted)
            self.bar.refresh()

    def toggle_bar(self) -> None:
        self.bar.hidden = not self.bar.hidden
        self.bar.refresh()

    # ---- messages of the bar and the deck list's buttons -------------------------------
    def on_js_message(self, handled, message: str, context):
        """Every message of every page of Anki comes by here."""
        if not message.startswith(MESSAGE):
            return handled
        name, _, value = message[len(MESSAGE) :].partition(":")
        act = self._messages.get(name)
        if act is None:
            return handled
        act(value)
        return (True, None)

    def _new_session(self) -> None:
        from aqt.utils import tooltip

        self.tracker.reset()
        tooltip("Remaining Time: the session was reset.")

    def _away(self, value: str) -> None:
        """The bar was swiped off the screen, or called back."""
        self.tab_y = None
        if not barplace.keep_away(value):
            self.bar.refresh()

    def _tab(self, value: str) -> None:
        self.tab_y = int(value) if value.isdigit() else None

    # ---- settings --------------------------------------------------------------------
    def open_settings(self) -> None:
        opener = settings_opener()
        if opener is not None:
            try:
                if opener():
                    return
            except Exception as e:
                log("settings opener failed:", e)
        self.dashboard.show("settings")

    def on_settings_saved(self, changed=None) -> None:
        """Redraw what the changed settings affect (everything when not told which changed)."""

        def hit(*keys: str) -> bool:
            return changed is None or any(k in changed for k in keys)

        mw = self.mw
        if hit("dashboard_shortcut") and self.dashboard_action is not None:
            try:
                self._set_dashboard_shortcut()
            except Exception as e:
                log("dashboard shortcut not applied:", e)
        if mw.state == "review" and hit("bar_enabled", *DISPLAY_KEYS):
            self.bar.refresh()
        elif mw.state == "overview" and hit("overview_estimate", "clock_24h"):
            mw.overview.refresh()
        elif mw.state == "deckBrowser" and hit(*homebuttons.KEYS):
            homebuttons.redraw(mw)
        if "dashboard" in self.__dict__:
            self.dashboard.settings_changed(changed)
