"""Feeds the current session from the reviewer: a card shown, flipped, answered, an answer taken back.

It also decides when a session ends (idle for longer than the setting idle_new_session_minutes, or New
Session) and when things reach the disk: the session every tenth answer and whenever the review or the app is
left, the predictions every fiftieth.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable

from . import predictions
from .files import read_json, user_file, write_text
from .loadtimes import LoadTimes
from .predictions import Prediction
from .session import (
    ANSWER_CAP_SECONDS,
    Answer,
    Point,
    Session,
    Shown,
    append_history,
    kind_of,
    session_from_dict,
    session_to_dict,
)
from .tasks import call_all, log

CURRENT_FILE = user_file("current_session.json")
BREAK_SECONDS = 300  # a gap longer than this between answers is a break
AWAY_SECONDS = 30  # a card shown this long after the last answer: the time between wasn't study
SAVE_EVERY = 10  # answers
FLUSH_EVERY = 50  # predictions


def _rounded(x: float | None) -> float | None:
    return None if x is None else round(x, 4)


def _logged(col, s: Session, n: int = 1) -> bool:
    """The session's n-th answer from the end is still in the review log, where it came after the one before it.
    (Asked only after an undo.)"""
    a = s.answers[-n]
    before = s.answers[-n - 1].at if s.done > n else s.start or 0
    since, until = round(1000 * max(a.at - 60, before)), round(1000 * a.at) + 1
    return col.db.scalar("select 1 from revlog where cid = ? and id between ? and ?", a.cid, since, until) is not None


class Tracker:
    def __init__(
        self,
        idle_minutes_fn: Callable[[], int],
        current_p_fn: Callable,
        p_again_fn: Callable | None = None,
        pred_fn: Callable | None = None,
        keep_fn: Callable[[], bool] | None = None,
    ):
        self._idle_minutes = idle_minutes_fn
        self._current_p = current_p_fn
        self._p_again = p_again_fn or (lambda card: None)
        self._pred = pred_fn or (lambda card, kind, r: (None, ""))
        self._keep = keep_fn or (lambda: True)  # the setting save_data
        self.on_flush: list[Callable] = []  # called once predictions are written
        self.flushed = 0  # how many they were
        self.on_change: list[Callable] = []  # called after New Session
        self.session = Session()
        self.loads = LoadTimes(lambda: self.session)
        self.pending_predictions: list[Prediction] = []
        self.unsaved = 0  # answers not in the session's file yet
        self._save_lock = threading.Lock()
        self._save_asked = 0  # saves asked for (on the main thread), see save
        self._save_done = 0  # the newest that reached the file (under _save_lock)
        self._limits: dict[int, int] = {}  # deck id -> its preset's cap on an answer's time (ms), see _taken

    # ---- a session's beginning and end -----------------------------------------------
    def close(self) -> None:
        if self._keep():
            append_history(self.session)
        self.flush_predictions()
        # the card on screen goes along: it is answered in the new session
        old = self.session
        self.session = Session(shown=old.shown, flipped=old.flipped, preds=old.preds)
        self.save()

    def reset(self, start_now: bool = True) -> None:
        self.close()
        if start_now:
            self.session.start = time.time()
            self.save()
        call_all(self.on_change)

    def _idle_out(self, last: float | None) -> bool:
        idle = self._idle_minutes()
        return bool(idle and last and time.time() - last > idle * 60)

    def ensure(self) -> Session:
        """The session an answer now belongs to."""
        if self._idle_out(self.session.last_answer_at if self.session.answers else self.session.start):
            self.close()
        return self.session

    def restore(self) -> bool:
        """Continue the saved session unless it has been idle too long."""
        try:
            saved = session_from_dict(read_json(CURRENT_FILE))
        except Exception as e:
            log("could not read the saved session:", e)
            return False
        if saved is None:
            return False
        self.session = saved
        if self._idle_out(saved.last_answer_at or saved.start):
            self.close()  # too long ago: file it under history and start fresh
            return False
        return True

    def left_review(self) -> None:
        """The review screen was left (the deck's last card answered, or Back). An answer with no card after it
        is the deck's last one: the session is finished, until another card is shown."""
        if self.loads.pressed_at is not None and self.session.answers:
            self.session.finished = True
            self.save(background=True)
        self.save_waiting(1)
        self.loads.left_review()
        self.flush_predictions(background=True)  # (iOS may end the app without its closing hooks)

    # ---- the files -------------------------------------------------------------------
    def save(self, background: bool = False) -> None:
        """Saves reach the file in the order they were asked for. An answer's runs on a thread of its own and
        may still be turning the session into text when New Session removes the file; each save has a
        number, and one older than what the file already holds is dropped, or the old session would come back."""
        self.unsaved = 0
        s = self.session
        data = session_to_dict(s) if s.start is not None else None
        self._save_asked += 1
        number = self._save_asked

        def write() -> None:
            try:
                text = None if data is None else json.dumps(data)
                with self._save_lock:
                    if number >= self._save_done:
                        self._save_done = number
                        self._replace_file(text)
            except Exception as e:
                log("could not save the session:", e)

        if background:
            try:
                threading.Thread(target=write, daemon=True).start()
                return
            except Exception:  # no thread to be had: written here, nothing raised into the reviewer's hook
                pass
        write()

    @staticmethod
    def _replace_file(text: str | None) -> None:
        if text is not None:
            write_text(CURRENT_FILE, text)
        elif os.path.exists(CURRENT_FILE):
            os.remove(CURRENT_FILE)

    def save_soon(self) -> None:
        """An answer waits for its save: the whole session is written each time (7 ms of Python after 800 cards,
        which also holds up the main thread), so every tenth answer, and as the review or the app is left. A
        crash loses the times of up to nine answers here, none of the reviews."""
        self.unsaved += 1

    def save_waiting(self, least: int = SAVE_EVERY) -> None:
        if self.unsaved >= least:
            self.save(background=True)

    def flush_predictions(self, background: bool = False) -> None:
        """Write the logged predictions out, then on_flush (the pass predictor learns from them: its read comes
        after the write)."""
        if not self.pending_predictions:
            return
        rows, self.pending_predictions = self.pending_predictions, []
        self.flushed = len(rows)
        if background:
            predictions.save_in_background(rows)
        else:
            predictions.save_predictions(rows)
        call_all(self.on_flush)

    # ---- the reviewer's hooks --------------------------------------------------------
    def on_show_question(self, card, deck_name: str = "") -> None:
        s = self.ensure()
        s.finished = False
        self._take_back(card)
        now = time.time()
        if s.start is None:
            s.start = now
        s.deck = deck_name or s.deck
        load_ms = self.loads.card_shown(card.id)
        kind, p, p_again = kind_of(card), self._current_p(card), self._p_again(card)
        try:
            p_pred, source = self._pred(card, kind, p)
        except Exception:
            p_pred, source = None, ""
        s.shown[card.id] = Shown(kind, p, now, load_ms, p_again, p_pred, source, s.deck)

    def on_show_answer(self, card) -> None:
        """The fork computes R and P(Again) when it builds the answer buttons."""
        try:
            r, p_again = self._current_p(card), self._p_again(card)
        except Exception:
            return
        if r is not None or p_again is not None:
            self.session.flipped[card.id] = (r, p_again)

    def on_answer(self, card, ease: int) -> Answer:
        s = self.ensure()
        now = time.time()
        shown = s.shown.pop(card.id, None) or Shown("rev", None, None)
        r_flip, p_again = s.flipped.pop(card.id, (None, None))
        taken = self._taken(card)
        active = self._active(s, shown.at, now, taken)
        if s.start is None:  # (the last session ended while this card was up)
            s.start = now - active
        s.deck = s.deck or shown.deck
        answer = Answer(
            cid=card.id,
            kind=shown.kind,
            ease=int(ease),
            at=now,
            active=active,
            p=shown.p if shown.p is not None else r_flip,
            taken=taken,
            load_ms=shown.load_ms,
            p_again=shown.p_again if p_again is None else p_again,
            p_pred=shown.p_pred,
            p_ans=r_flip,
            pred_s=s.preds.pop(card.id, None),
            deck=shown.deck or s.deck,
        )
        s.answers.append(answer)
        s.last_answer_at = now
        self._log_prediction(answer, shown.p)
        return answer

    @staticmethod
    def _active(s: Session, shown_at: float | None, now: float, taken: float) -> float:
        """The study time an answer stands for: the time since the last one, unless there was a break."""
        if shown_at and (s.last_answer_at is None or shown_at - s.last_answer_at > AWAY_SECONDS):
            since = max(shown_at, s.start or 0)  # time off the review screen, or before New Session, doesn't count
        else:
            since = s.last_answer_at or s.start or now
        gap = now - since
        return max(0.0, gap if gap <= BREAK_SECONDS else min(taken, ANSWER_CAP_SECONDS))

    def _log_prediction(self, a: Answer, r_before: float | None) -> None:
        r = a.p_ans if a.p_ans is not None else r_before
        if (r is None and a.p_pred is None) or not self._keep():
            return
        self.pending_predictions.append(
            Prediction(
                at=round(a.at),
                r=_rounded(r),
                passed=a.passed,
                kind=a.kind,
                load_ms=a.load_ms,
                p_again=_rounded(a.p_again),
                predicted=_rounded(a.p_pred),
                r_before=_rounded(r_before),
            )
        )

    def _taken(self, card) -> float:
        """Anki's own seconds for the answer, capped by the deck preset as the review log has it
        (Card.time_taken). The cap is kept per deck until presets change (forget_limits): looking it up takes
        two calls to the collection, just as RWKV's queue refresh starts and may have it."""
        try:
            did = card.current_deck_id()
            cap = self._limits.get(did)
            if cap is None:
                cap = self._limits[did] = card.time_limit()
            return min(int((time.time() - card.timer_started) * 1000), cap) / 1000.0
        except Exception:
            try:
                return card.time_taken() / 1000.0
            except Exception:
                return 0.0

    def forget_limits(self) -> None:
        self._limits.clear()

    # ---- Undo ------------------------------------------------------------------------
    def on_undo(self) -> None:
        """An answer was undone: it is taken off once its card shows again (_take_back)."""
        s = self.session
        s.undone = min(s.undone + 1, s.done)

    def _take_back(self, card) -> None:
        """The undone answers, as this card is on screen: from the oldest of them that was its answer on. An undo can
        have been of something else (a deck's name), or of an answer in another deck: the review log says which are
        gone."""
        s = self.session
        undone, s.undone = s.undone, 0
        for n in range(undone, 0, -1):
            if s.answers[-n].cid == card.id and not _logged(card.col, s, n):
                for _ in range(n):
                    self._forget_last()
                undone -= n
                break
        while undone and s.answers and not _logged(card.col, s):
            self._forget_last()
            undone -= 1

    def _forget_last(self) -> None:
        s = self.session
        answer = s.answers.pop()
        s.last_answer_at = s.answers[-1].at if s.answers else None
        if self.pending_predictions and self.pending_predictions[-1].at == round(answer.at):
            self.pending_predictions.pop()
        elif not self.pending_predictions and (answer.p is not None or answer.p_pred is not None):
            predictions.take_back(round(answer.at))  # (written as the review was left, or with ten others)
        if s.trajectory:
            s.trajectory.pop()

    def record_estimate(self, remaining: float) -> None:
        s = self.session
        if s.start is None or remaining is None:
            return
        point = Point(round(s.elapsed(), 1), round(remaining, 1), s.done)
        if s.trajectory and s.trajectory[-1].done == s.done:
            s.trajectory[-1] = point
        else:
            s.trajectory.append(point)
