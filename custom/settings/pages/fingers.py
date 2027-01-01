"""Gestures and Taps on the Card."""

from __future__ import annotations

from typing import Any

from ...input import gestures as fingers
from ...input import padbindings

# the names of ACTIONS that read as sentences in the review's messages, as iOS names a menu's items
ACTIONS = {**fingers.ACTIONS, "tools": "Tools Menu", "overview": "Deck Overview", "decks": "Deck List"}


def gestures(page: Any, phone: Any) -> None:
    card = page.section("Swipes")
    phone.switch(card, "swipe_grade", "Swipe to Grade")
    page.note("On the answer: right for Good, further for Easy, left for Again, further for Hard.")
    card = page.section()
    phone.switch(card, "swipes", "Other Swipes")
    phone.choice(card, "swipe_left", "Swipe Left", ACTIONS)
    # (what it does, also while nothing has been chosen)
    right = {k: {"swipe_right": k} for k in ACTIONS}
    phone.mapped(card, "swipe_right", "Swipe Right", ACTIONS, lambda _settings: fingers.swipe("right"), right)
    page.note("With Swipe to Grade on, these apply to the question side.")
    card = page.section("Navigation")
    phone.switch(card, "edge_back", "Swipe From the Edge to Go Back")
    phone.switch(card, "edge_first", "Kioku First at the Screen Edges")
    page.note(
        "On the deck list, that swipe opens ☰. With Kioku first, buttons near an edge answer at once in reviews, and "
        "iOS gestures there need a second swipe."
    )
    card = page.section("Gamepad")
    phone.switch(card, "pad_turned", "Controller With A at the Top")
    page.note("With it on, → on the controller is up and ← is down, for one held on its side.")
    card = page.section()
    _dpad(card, phone)
    page.note(
        "While you study, the D-pad's other two directions make the card's text larger and smaller. General › Gamepad "
        "has every button."
    )
    card = page.section("Haptics")
    phone.switch(card, "flip_tick", "When a Card Turns")
    phone.switches(card, ("grade_tick", "feedback_ticks"), "When You Answer or Undo")
    if phone.nav is not None:
        card = page.section()
        card.nav("Taps on the Card", lambda: phone.go("Taps on the Card"))
    else:
        taps(page, phone)


WAYS = {"upright": "Up and Down", "sideways": "Left and Right", "own": "Custom"}
DPAD = "D-pad Scrolls With"


def _dpad(card: Any, phone: Any) -> None:
    """Which two directions scroll a card; the other two zoom. Not one of the kit's settings: they are the buttons that
    Controls… shows."""
    from .. import undo

    def shows() -> None:
        for one in {phone, *(nav.phone for nav in undo.shown() if nav.phone is not None)}:
            one.refresh({"dpad"})

    def chosen(name: str) -> None:
        before = padbindings.arrange(name) if name != padbindings.way() else None
        if before is not None:
            now = padbindings.way()
            undo.add(DPAD, lambda: (padbindings.put_back(before), shows()), lambda: padbindings.way() == now, DPAD)
        shows()  # (Custom is only what Controls… makes: it shows what is so)

    phone.joined["dpad"] = (lambda _settings: padbindings.way(), {"dpad"})
    phone.widgets["dpad"] = phone.picker(card, DPAD, WAYS, padbindings.way(), chosen)


def taps(page: Any, phone: Any) -> None:
    answers = {k: v for k, v in ACTIONS.items() if k not in ("show", "overview", "decks")}
    card = page.section()
    phone.switch(card, "taps", "Taps on the Card")
    card = page.section("Question")
    phone.choice(card, "tap_question", "Tap", {k: ACTIONS[k] for k in ("show", "none", "undo", "tools")})
    card = page.section("Answer")
    phone.choice(card, "tap_left", "Left", answers)
    phone.choice(card, "tap_center", "Center", answers)
    phone.choice(card, "tap_right", "Right", answers)
