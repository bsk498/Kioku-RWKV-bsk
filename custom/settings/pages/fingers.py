"""Gestures and Taps on the Card."""

from __future__ import annotations

from typing import Any

from ...input import gestures as fingers

# the names of ACTIONS that read as sentences in the review's messages, as iOS names a menu's items
ACTIONS = {**fingers.ACTIONS, "tools": "Tools Menu", "overview": "Deck Overview", "decks": "Deck List"}


def gestures(page: Any, phone: Any) -> None:
    card = page.section("Swipes")
    phone.switch(card, "swipe_grade", "Swipe to Grade")
    page.note("On the answer: right for Good, further for Easy, left for Again, further for Hard.")
    actions = {k: v for k, v in ACTIONS.items() if k != "show"}
    card = page.section()
    phone.switch(card, "swipes", "Other Swipes")
    phone.choice(card, "swipe_left", "Swipe Left", actions)
    phone.choice(card, "swipe_right", "Swipe Right", actions)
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
    page.note(
        "For one held on its side: → on the controller is up then, ← is down. Undo takes back the last change "
        "anywhere, settings too. General › Gamepad has every button."
    )
    card = page.section("Haptics")
    phone.switch(card, "flip_tick", "When a Card Turns")
    phone.switches(card, ("grade_tick", "feedback_ticks"), "When You Answer or Undo")
    if phone.nav is not None:
        card = page.section()
        card.nav("Taps on the Card", lambda: phone.go("Taps on the Card"))
    else:
        taps(page, phone)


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
