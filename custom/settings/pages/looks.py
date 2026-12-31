"""Appearance, Text Size, Decks, Cards: how things look, and the decks' and the cards' own actions."""

from __future__ import annotations

from typing import Any

from ...bars import barstyle, motion, sun, tone
from ...config import settings
from ...decks import deckskin, heataddon, heatmap, pagetext, sidebar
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
    if phone.nav is not None:
        card.nav("Heat Map", lambda: phone.go("Heat Map"))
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
    if phone.nav is None:
        heat_map(page, phone)


def heat_map(page: Any, phone: Any) -> None:
    card = page.section("Heat Map" if phone.nav is None else "")
    phone.switch(card, "heat_list", "Under the Deck List")
    phone.switch(card, "heat_deck", "On a Deck's Page")
    page.note("Every day has a square. Tap one for its reviews and to see its cards.")
    if heataddon.still_here():
        page.note("With either of these on, the add-on Review Heatmap is left out from the next time Kioku starts.")
    card = page.section("Look")
    phone.swatches(card, "heat_color", "Color", palettes.heat_options)
    phone.choice(card, "heat_span", "Days Shown", heatmap.SPANS)
    phone.switch(card, "heat_due", "Cards Due on Days Ahead")
    phone.switch(card, "heat_figures", "Streak and Averages")
    if phone.nav is None:
        return
    card = page.section()
    phone.joined["heat_left_out"] = (_how_many, {"heat_left_out"})
    phone.widgets["heat_left_out"] = card.nav("Decks Left Out", lambda: _left_out(phone), detail=_how_many(settings()))
    page.note("Not counted under the deck list. Each deck's own page still has its heat map.")


def _there(s: dict[str, Any]) -> list[tuple[str, int]]:
    """The decks left out that there still are, by name."""
    import aqt

    ids = (int(did) for did in s["heat_left_out"])
    return sorted((name, did) for did in ids if (name := aqt.mw.col.decks.name_if_exists(did)))


def _how_many(s: dict[str, Any]) -> str:
    return str(len(_there(s)) or "None")


def _left_out(phone: Any) -> None:
    """The decks, each with a tick that a tap takes away or gives back, and a row for one more."""
    import aqt

    decks_ = aqt.mw.col.decks

    def left_out() -> list[int]:
        return [int(did) for did in settings()["heat_left_out"]]

    def tapped(did: int, rows: dict[int, Any]) -> None:
        out = left_out()
        rows[did].kc_tick(did not in out)
        phone.changed("heat_left_out", [d for d in out if d != did] if did in out else [*out, did])

    def picked(dialog: Any) -> None:
        did = decks_.id_for_name(dialog.name) if dialog.name else None
        if did is None:
            return
        if int(did) not in left_out():
            phone.changed("heat_left_out", [*left_out(), int(did)])
        phone.nav.back()

    def add() -> None:
        from aqt.studydeck import StudyDeck

        StudyDeck(
            aqt.mw,
            accept="Leave Out",
            title="Leave Out a Deck",
            parent=phone.scroll.window(),
            geomKey="selectDeck",
            callback=picked,
        )

    def build(page: Any) -> None:
        names = _there(settings())
        rows: dict[int, Any] = {}
        if names:
            card = page.section()
            for name, did in names:
                rows[did] = card.check(name.replace("::", " › "), True, lambda d=did: tapped(d, rows))
            page.note("Tap a deck to count it again. Subdecks go with it.")
        card = page.section()
        card.action("Leave Out a Deck…", add)

    phone.open_fresh("left out", "Decks Left Out", build)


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
