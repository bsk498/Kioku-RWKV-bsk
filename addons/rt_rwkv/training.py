"""Works out what takes the whole review log, in the background: the time model, once a day, and how its predictions
did in past sessions (the dashboard's Accuracy tab).

The log is read among the collection's own tasks; the fit and the replay, a second or more each, run beside them,
so that the sync, the deck list's counts and the first answers don't wait. Whoever asks while the work is under
way is told together with the one who began it, also when it fails.

What does the work (timefit, timeeval) is imported by the thread that does it: none of it is needed as the app starts.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from .files import user_file, write_text
from .histories import Histories, card_logs
from .revlog import count_answers, newest_answers
from .tasks import call_all, in_background, log
from .timemodel import EVAL_VERSION, TimeModel

MODEL_FILE = user_file("time_model.json")
RETRAIN_HOURS = 20
MOST_ROWS = 60000  # of the review log


class Trainer:
    """The time model. It is kept in user_files/time_model.json."""

    def __init__(self, mw, histories: Histories, trained: Callable[[], None]):
        self.mw = mw
        self.model: TimeModel | None = None
        self.busy = False
        self._histories = histories
        self._trained = trained  # called when there is a new model
        self._waiting: list[Callable] = []

    def load(self) -> TimeModel | None:
        try:
            with open(MODEL_FILE, encoding="utf-8") as f:
                model = TimeModel.from_json(f.read())
            if model.trained:
                self.model = model
        except FileNotFoundError:
            pass
        except Exception as e:
            log("model load failed:", e)
        return self.model

    def _fresh(self) -> bool:
        model = self.model or self.load()
        if model is None or not model.trained:
            return False
        age = time.time() - model.meta.get("trained_at", 0)
        evaluated = model.meta.get("holdout", {}).get("eval_version")
        return age < RETRAIN_HOURS * 3600 and evaluated == EVAL_VERSION

    def retrain(self, force: bool = False, on_done: Callable | None = None) -> None:
        """on_done gets the new model, or None when there is none (it failed, or too few answers). The terms of the
        cards already scored are worked out too, so the first estimate after it doesn't redo them on the main
        thread."""
        if self.busy:
            if on_done:
                self._waiting.append(on_done)
            return
        if not force and self._fresh():
            return
        self.busy = True
        self._waiting = [on_done] if on_done else []
        col, histories = self.mw.col, self._histories
        cids, mark = histories.scored_cards(), histories.mark()

        def read():
            from .timefit import FEWEST

            rows, firsts = newest_answers(col, MOST_ROWS)
            return (rows, firsts, count_answers(col), histories.read(col, cids)) if len(rows) >= FEWEST else None

        def fit(rows, firsts, in_log, kept):
            from . import timefit

            model = timefit.train_from_revlog(rows, firsts)
            if model is None:
                return None
            model.meta["in_log"] = in_log
            return (model, *kept, card_logs(model, kept[0]))

        def read_done(future) -> None:
            if future.exception() is not None or future.result() is None:
                done(future)  # (logged there; too few answers: no model yet)
                return
            got = future.result()
            in_background(self.mw, lambda: fit(*got), done, uses_collection=False)

        def done(future) -> None:
            self.busy = False
            model = None
            try:
                got = future.result()
                if got is not None:
                    model, *kept = got
                    self._install(model)
                    if self.mw.col is col:  # (not another profile's cards, after a switch meanwhile)
                        histories.without_answered(mark, *kept)
                        histories.replace(*kept)
                    self._trained()
            except Exception as e:
                log("training failed:", e)
            waiting, self._waiting = self._waiting, []
            call_all(waiting, model)

        in_background(self.mw, read, read_done)

    def _install(self, model: TimeModel) -> None:
        self.model = model
        try:
            write_text(MODEL_FILE, model.to_json())
        except Exception as e:
            log("model save failed:", e)
        did = model.meta.get("holdout", {})
        log(
            f"time model trained on {model.meta.get('n_train')} answers; holdout "
            f"50-card error {100 * did.get('chunk_err', 0):.1f}% "
            f"(per-kind average: {100 * did.get('baseline_chunk_err', 0):.1f}%)"
        )


class SessionReplay:
    """Predicted vs actual answer time per session (timeeval.session_errors)."""

    def __init__(self, mw):
        self.mw = mw
        self._kept: tuple | None = None  # (key, the result)
        self._busy = False
        self._waiting: list[Callable] = []

    def get(self, model: TimeModel | None, sessions: list, on_done: Callable) -> dict | None:
        """sessions: [(start, end)]. The kept result when it is of these; otherwise None, and on_done(result) later."""
        if model is None or not model.trained:
            return None
        key = (model.meta.get("trained_at"), tuple(sessions))
        if self._kept is not None and self._kept[0] == key:
            return self._kept[1]
        self._waiting.append(on_done)
        if not self._busy:
            self._busy = True
            self._replay(key, model, sessions)
        return None

    def _replay(self, key: tuple, model: TimeModel, sessions: list) -> None:
        col = self.mw.col

        def replay(rows, firsts):
            from . import timeeval

            return timeeval.session_errors(model, rows, firsts, sessions)

        def read_done(future) -> None:
            if future.exception() is not None:
                done(future)
                return
            read = future.result()
            in_background(self.mw, lambda: replay(*read), done, uses_collection=False)

        def done(future) -> None:
            self._busy = False
            try:
                result = future.result()
            except Exception as e:
                log("session evaluation failed:", e)
                result = {}
            self._kept = (key, result)
            waiting, self._waiting = self._waiting, []
            call_all(waiting, result)

        in_background(self.mw, lambda: newest_answers(col, MOST_ROWS), read_done)
