"""How RWKV is now, for its drop-down and its page: ready or not and how far it is, its model, when its state was last
saved, what it expects of the card on the screen.

Only asked for what the fork knows by then: its status dot's state, its settings, the files it wrote. Whatever a build
no longer has is left out of the page."""

from __future__ import annotations

import time
from typing import Any

from ..core import guard

STATES = {"ready": "Ready", "loading": "Getting Ready…", "disabled": "Off in Every Preset"}

_percent_done: int | None = None  # of getting ready


def state() -> tuple[str, str]:
    """(ready, loading, error, disabled or "", what to say): the state the fork's status dot has."""
    import aqt

    current = getattr(getattr(getattr(aqt.mw, "rwkv_dashboard", None), "monitor", None), "current", None)
    if not current:
        return "", "Not Running"
    kind, said = str(current[0]), str(current[1])
    if kind == "loading" and _percent_done is not None:
        return kind, f"Getting Ready, {_percent_done}%"
    return kind, STATES.get(kind, said) or said


def recall(reviewer: Any, card: Any) -> float | None:
    """What RWKV expects of this card, 0 to 1; None before it has worked it out."""
    try:
        from aqt import rwkv_scheduler

        p = rwkv_scheduler.current_reviewer_retrievability(reviewer, card)
        return float(p) if isinstance(p, (int, float)) and 0 <= p <= 1 else None
    except Exception:
        return None


def this_card() -> float | None:
    """The card on the screen in a review."""
    import aqt

    reviewer = getattr(aqt.mw, "reviewer", None)
    card = getattr(reviewer, "card", None)
    return None if card is None or aqt.mw.state != "review" else recall(reviewer, card)


def changing() -> tuple[Any, ...]:
    """What can change by itself while it is looked at."""
    return (*state(), this_card())


def model() -> str:
    """The model's size as Deck Options calls it, else its own name."""
    try:
        from aqt import rwkv_scheduler

        models = rwkv_scheduler._rwkv_runtime_models()
        whole = " + ".join(str(m) for m in models if m)
    except Exception:
        return ""
    try:
        import aqt.rwkv_dashboard as theirs
        from aqt.utils import tr

        names = {
            theirs.RWKV_MODEL_BIG: tr.deck_config_rwkv_model_big,
            theirs.RWKV_MODEL_SMALL: tr.deck_config_rwkv_model_small,
            theirs.RWKV_MODEL_TINY: tr.deck_config_rwkv_model_tiny,
        }
        return next((str(names[key]()) for key, pair in theirs.RWKV_SIZE_MODELS.items() if models.model in pair), whole)
    except Exception:
        return whole


def saved() -> str:
    """When its state was last written, and how much it takes."""
    try:
        import aqt
        from aqt.rwkv_status import state_files

        files = state_files(aqt.mw.rwkv_dashboard.monitor.folder)
        files = [f for f in files if f.get("size") and not f["name"].startswith("forecast-")]  # (a forecast's own file)
        ago = _ago(max(0, time.time() - max(f["modified"] for f in files) / 1000))
        return f"{ago}, {sum(f['size'] for f in files) / 1e6:.0f} MB"
    except Exception:
        return ""


def _ago(seconds: float) -> str:
    if seconds < 60:
        return "Just now"
    if seconds < 3600:
        return f"{seconds / 60:.0f} min ago"
    return f"{seconds / 3600:.0f} h ago" if seconds < 2 * 86400 else f"{seconds / 86400:.0f} days ago"


def percent(v: float | None) -> str:
    return "–" if v is None else f"{v * 100:.0f}%"


@guard.safe(None)
def _progressed(_label: str, done: int, whole: int) -> None:
    global _percent_done
    _percent_done = round(100 * done / whole) if 0 <= done < whole else None


def _started() -> None:
    import aqt

    signal = getattr(aqt.mw, "rwkv_state_progress", None)
    if signal is not None:
        signal.connect(_progressed)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_started)
