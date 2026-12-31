"""Appearance, Text Size, Decks, Cards: how things look, and the decks' and the cards' own actions."""

from __future__ import annotations

from typing import Any

from ...bars import barstyle, motion, sun, tone
from ...config import settings
from ...decks import deckskin, pagetext, sidebar
from ...review import cardstyle, roomy
from ...system import appicon
from ...ui import textsize
from .. import lookpreview, painting, palettes


def appearance(page: Any, phone: Any) -> None:
    """Everything about the look on one page, under a picture of it."""
    phone.pin(page, lookpreview.LookPreview())
    card = page.section("Bars")
    phone.choice(card, "bar_style", "Style", barstyle.STYLES)
    phone.swatches(card, "bar_tint", "Color", palettes.bar_options)
    phone.switch(card, "page_behind", "Pages Behind the Capsules")
    phone.switch(card, "style_looks", "Separate Look for Each Style")
    page.note("Capsule and Classic each keep their own colors, layout and sizes. Switching brings them back.")
    card = page.section("Decks")
    phone.swatches(card, "page_tint", "Background", palettes.background_options)
    phone.choice(card, "page_depth", "Background Strength", deckskin.DEPTHS)
    phone.mapped(
        card,
        "covers_shown",
        "Covers",
        {"each": "A Color for Each Deck", "match": "Match Background", "off": "Off"},
        lambda s: str(s.get("cover_style") or "each") if s.get("deck_covers") else "off",
        {
            "each": {"deck_covers": True, "cover_style": "each"},
            "match": {"deck_covers": True, "cover_style": "match"},
            "off": {"deck_covers": False},
        },
    )
    card = page.section("Accent")
    phone.swatches(card, "accent", "Buttons and Links", palettes.accent_options)
    card = page.section("Light and Dark")
    _light_to_dark(card, phone)
    phone.switch(card, "opening_dark", "Dark Opening Screen")
    phone.switch(card, "tone_sun", "Follow Sunrise and Sunset")
    page.note(sun.today_text())
    card = page.section("Text and Motion")
    _text_size_row(card, phone)
    phone.switches(card, ("page_moves", "slide_pages", "press_shrink", "scroll_shadow", "theme_fade"), "Animations")
    if phone.nav is None:
        text_sizes(page, phone)
    card = page.section()
    phone.choice(card, "app_icon", "App Icon", appicon.CHOICES)


def _light_to_dark(card: Any, phone: Any) -> None:
    """The slider. While the finger moves only the picture over the page follows; let go, everything does."""

    def show(shade: list[int]) -> None:
        painting.shade[:] = shade
        for preview, _frame in phone.previews:
            preview.update()

    def chosen(value: int) -> None:
        painting.shade.clear()
        # (a shade picked by hand stays: the sun's switch goes off with it)
        sun_off = {"tone_sun": False} if settings().get("tone_sun") else {}
        phone.changed_all({**sun_off, "tone_level": int(value)})

    phone.joined["tone_level"] = (lambda _s: tone.shown_level(), {"tone_level"})
    phone.widgets["tone_level"] = card.slider(
        "Light to Dark",
        tone.shown_level(),
        ("sun", "moon"),
        lambda value: show([int(value)]),
        chosen,
        lambda: show([]),  # (the page scrolled instead: as before the finger came down)
    )


def _text_size_row(card: Any, phone: Any) -> None:
    if phone.nav is not None:
        card.nav("Text Size", lambda: phone.go("Text Size"))


def text_sizes(page: Any, phone: Any) -> None:
    card = page.section("Whole App")
    phone.choice(card, "text_size", "Text Size", textsize.CHOICES)
    phone.switch(card, "dynamic_type", "Match iPhone's Text Size")
    page.note("Applies the next time Kioku starts.")
    card = page.section("By Screen")
    phone.stepper(card, "card_zoom", "Cards", 50, 250, "%", step=10)
    for key, name in pagetext.SCREENS.items():
        phone.stepper(card, key, name, pagetext.LOW, pagetext.HIGH, "%", step=10)
    page.note("On top of the whole app's size. ⋯ in a review changes the cards' too.")


def decks(page: Any, phone: Any) -> None:
    card = page.section("List")
    phone.choice(card, "density", "Row Spacing", deckskin.DENSITY)
    phone.switch(card, "today_card", "Today at the Top")
    phone.switch(card, "deck_search", "Search and Due Only")
    card = page.section("Actions")
    phone.switch(card, "deck_swipe", "Swipe a Deck")
    phone.switch(card, "deck_hold", "Hold a Deck")
    phone.switch(card, "deck_drag", "Drag a Deck onto Another")
    phone.switch(card, "deck_sheet", "Options in a Sheet")
    phone.switch(card, "next_deck", "Next Deck When Finished")
    if sidebar.tablet():
        card = page.section("iPad")
        phone.switch(card, "side_by_side", "Decks Beside Cards")
        phone.switch(card, "card_drag", "Drag Cards to a Deck")
        page.note("In Browse, hold a card and drag it onto a deck in the sidebar.")
    page.note("Colors are in Appearance.")


def cards(page: Any, phone: Any) -> None:
    card = page.section()
    phone.choice(card, "bars_away", "Hide in Reviews", roomy.MODES)
    page.note("Tap the small handle at the edge of the card to bring a hidden bar back.")
    card = page.section("Text")
    _text_size_row(card, phone)
    phone.choice(card, "card_font", "Font", cardstyle.FONTS)
    phone.switch(card, "tight_cards", "Smaller Gaps in Cards")
    phone.switch(card, "hide_ankihub_link", "Hide “View Note on AnkiHub”")
    card = page.section("Motion")
    phone.mapped(
        card,
        "card_motion",
        "Animation",
        {"none": "None", **motion.ANIMATIONS},
        lambda s: str(s.get("card_anim") or "fade") if s.get("card_fade") else "none",
        {"none": {"card_fade": False}, **{k: {"card_fade": True, "card_anim": k} for k in motion.ANIMATIONS}},
    )
    phone.switch(card, "card_tilt", "Tilt With the Device")
    card = page.section("Actions")
    phone.switch(card, "card_hold", "Hold a Card for Its Menu")
    phone.switch(card, "browse_list", "Browse as a List")
    phone.switch(card, "card_on_top", "Card on Top in Browse")
    phone.switch(card, "card_audio", "Card Audio")
