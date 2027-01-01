"""Answer Bar with its Sizes, Layout and Button Colors, and Top Bar.

Capsule and Classic each keep sizes of their own (barsettings.SIZE_ROWS, size_key): a row shows and sets those of the
style in use, and its name in `phone.widgets` begins with "size_".
"""

from __future__ import annotations

from typing import Any

import aqt

from ...config import settings
from ...decks import sidebar
from ...review import arranger, barlayout, barsettings
from .. import prefskeep, undo
from ..lookpreview import BarPreview

TOP_SIZES = {"small": ("Small", 28, 13), "standard": ("Standard", 32, 14), "large": ("Large", 40, 16)}  # height, text


# --- the answer bar -------------------------------------------------------------------------------------------


def answer_bar(page: Any, phone: Any) -> None:
    phone.pin(page, BarPreview())
    card = page.section("Buttons")
    if phone.nav is not None:
        card.nav("Sizes", lambda: phone.go("Sizes"))
    phone.choice(card, "button_shape", "Shape", barsettings.SHAPE_NAMES)
    phone.switch(card, "show_labels", "Labels")
    phone.switch(card, "left_handed", "Left-Handed")
    if phone.nav is not None:
        card.nav("Button Colors", lambda: phone.go("Button Colors"))
    page.note("Left-Handed puts Easy first. Style and color are in Appearance.")
    _shown(page, phone)
    _timebox(page, phone)
    _menu_button(page, phone)
    if phone.nav is None:
        sizes(page, phone)
        layout(page, phone)
        button_colors(page, phone)
    card = page.section()
    card.action("Reset Answer Bar…", phone.reset_answer_bar)  # ("…": it asks first)


def _shown(page: Any, phone: Any) -> None:
    card = page.section("Show")
    if phone.nav is not None:
        card.nav("Layout", lambda: phone.go("Layout"))
    phone.switch(card, "strip_counts", "Due Counts")
    _size(card, phone, "strip_counts_size", *barsettings.SIZE_ROWS["Show"]["strip_counts_size"])
    phone.mapped(
        card,
        "timer_shown",
        "Card Timer",
        {"always": "Always", "deck": "When the Deck Asks", "off": "Off"},
        lambda s: "off" if s.get("pos_timer") == "hidden" else "always" if s.get("always_timer") else "deck",
        {
            "always": {"pos_timer": "counts", "always_timer": True},
            "deck": {"pos_timer": "counts", "always_timer": False},
            "off": {"pos_timer": "hidden"},
        },
    )
    _size(card, phone, "timer_size", *barsettings.SIZE_ROWS["Show"]["timer_size"])
    phone.switch(card, "review_progress", "Session Progress")
    phone.switch(card, "undo_toast", "Undo and Edit After Answering")


def _timebox(page: Any, phone: Any) -> None:
    card = page.section("Timebox")
    _timebox_length(card, phone)
    phone.mapped(
        card,
        "timebox_shown",
        "Show",
        {"both": "Time and Line", "line": "Line", "off": "Off"},
        lambda s: "both" if s.get("pos_timebox") != "hidden" else "line" if s.get("timebox_line") else "off",
        {
            "both": {"pos_timebox": "center", "timebox_line": True},
            "line": {"pos_timebox": "hidden", "timebox_line": True},
            "off": {"pos_timebox": "hidden", "timebox_line": False},
        },
    )
    page.note("Studies in sessions of this length. The bar shows the time left, cards done and seconds a card.")


def _timebox_length(card: Any, phone: Any) -> None:
    """Anki's own setting. Its field on Anki's Review page is kept the same, as Anki saves that when Settings closes."""
    theirs = getattr(getattr(phone.prefs, "form", None), "timeLimit", None)
    col = getattr(aqt.mw, "col", None)
    if col is None:
        return
    try:
        minutes = int(theirs.value()) if theirs is not None else int(col.conf["timeLim"]) // 60
    except Exception:
        minutes = 0

    def stored() -> int:
        return int(col.get_config("timeLim", 0)) // 60

    def save(value: int) -> None:
        col.set_config("timeLim", value * 60)  # (as col.conf[…], it would empty Anki's list for Undo)
        if aqt.mw.state == "review":
            col.startTimebox()
        phone.bar_dirty = True

    def back(value: int) -> None:
        save(value)
        prefskeep.drop()  # (one kept, but closed, has the other in its field)
        for nav in undo.shown():  # (maybe made anew since; its row goes with its field)
            field = getattr(getattr(nav.prefs, "form", None), "timeLimit", None)
            if field is not None:
                field.setValue(value)

    def changed(value: int) -> None:
        was = stored()
        undo.add("Timebox Length", lambda: back(was), lambda: stored() != was, "timeLim")
        save(value)
        if theirs is not None:
            theirs.setValue(value)

    row = phone.widgets["timebox_minutes"] = card.stepper("Length", minutes, 0, 120, changed, 5, " min")
    row.zero = "Off"
    row.set_value(minutes)
    if theirs is not None:
        theirs.valueChanged.connect(lambda v: v == row.value() or row.set_value(v))


def _menu_button(page: Any, phone: Any) -> None:
    card = page.section("Menu Button")
    phone.mapped(
        card,
        "tools_button",
        "⋯ on the Card",
        {"off": "Off", "left": "Left", "right": "Right"},
        lambda s: str(s.get("tools_position") or "right") if s.get("tools_overlay") else "off",
        {
            "off": {"tools_overlay": False},
            "left": {"tools_overlay": True, "tools_position": "left"},
            "right": {"tools_overlay": True, "tools_position": "right"},
        },
    )
    phone.mapped(
        card,
        "more_shown",
        "⋯ in the Bar",
        {"on": "On", "off": "Off"},
        lambda s: "off" if s.get("pos_more") == "hidden" else "on",
        {"on": {"pos_more": "right"}, "off": {"pos_more": "hidden"}},
    )


def _size(card: Any, phone: Any, key: str, text: str, low: int, high: int) -> None:
    def shown(s: dict[str, Any]) -> int:
        return int(s[barsettings.size_key(key)])

    name = "size_" + key
    phone.joined[name] = (shown, {key, "cap_" + key, "bar_style"})
    phone.widgets[name] = card.stepper(
        text, shown(settings()), low, high, lambda v: phone.changed(barsettings.size_key(key), v), 1, " px"
    )


def sizes(page: Any, phone: Any) -> None:
    """Size sets the buttons' three at once, and says Custom when they are none of its sets."""
    if phone.nav is not None:
        phone.pin(page, BarPreview())
    keys = set(barsettings.PRESET_KEYS)

    def chosen(value: str) -> None:
        if value in barsettings.PRESETS:
            phone.changed_all(barsettings.preset_values(value))
        else:  # (Custom is what the rows under it make)
            phone.refresh({"bar_style"})

    phone.joined["bar_preset"] = (barsettings.preset, {"bar_style", *keys, *("cap_" + k for k in keys)})
    phone.widgets["bar_preset"] = phone.picker(
        page.section(), "Size", barsettings.PRESET_NAMES, barsettings.preset(settings()), chosen
    )
    for title, rows in barsettings.SIZE_ROWS.items():
        if title == "Show":  # (on Answer Bar, by what they size)
            continue
        card = page.section(title)
        for key, (text, low, high) in rows.items():
            _size(card, phone, key, text, low, high)
    card = page.section("Space Under the Bar")
    _size(card, phone, "bottom_padding_portrait", "Portrait", 0, 34)
    _size(card, phone, "bottom_padding", "Landscape", 0, 34)
    page.note("Capsule and Classic each keep their own sizes.")


def _put(phone: Any, name: str, values: dict[str, Any]) -> None:
    with undo.called(name):
        phone.changed_all(values)


def layout(page: Any, phone: Any) -> None:
    """Where the counts and the timer go, upright and on its side: dragged in a picture, or chosen in a row."""
    for wide, title in ((True, "iPad"),) if sidebar.tablet() else ((False, "Portrait"), (True, "Landscape")):
        card = page.section(title)
        picture = arranger.Arranger(
            wide, lambda item, place, w=wide, t=title: _put(phone, f"{t} Layout", {barlayout.key(item, w): place})
        )
        card.picture(picture)
        phone.previews.append((picture, card.frame))
        for item, name in barlayout.ITEMS.items():
            key = barlayout.key(item, wide)
            phone.mapped(
                card,
                key + "_row",
                name,
                barlayout.places(item),
                lambda s, i=item, w=wide: barlayout.where(i, w, s),
                {place: {key: place} for place in barlayout.places(item)},
            )
        if wide:
            phone.switch(card, "buttons_centered", "Center the Buttons")
    page.note("Drag the counts or the timer to a new place. A top bar with the counts in it stays visible in reviews.")


def button_colors(page: Any, phone: Any) -> None:
    card = page.section()
    for key, text in (
        ("color_again", "Again"),
        ("color_hard", "Hard"),
        ("color_good", "Good"),
        ("color_easy", "Easy"),
    ):
        phone.color(card, key, text)
    page.note("Tap a color to change it.")


# --- the top bar ----------------------------------------------------------------------------------------------


def _top_size(s: dict[str, Any]) -> str:
    """The size nearest to the bar's height (settings from an old version can have any)."""
    height = int(s.get("top_height") or 32)
    return min(TOP_SIZES, key=lambda k: abs(TOP_SIZES[k][1] - height))


def top_bar(page: Any, phone: Any) -> None:
    card = page.section()
    phone.mapped(
        card,
        "top_size",
        "Size",
        {k: name for k, (name, _height, _text) in TOP_SIZES.items()},
        _top_size,
        {k: {"top_height": height, "top_text": text} for k, (_name, height, text) in TOP_SIZES.items()},
    )
    phone.switch(card, "top_profile", "Profile Name")
    phone.switch(card, "rwkv_drop", "RWKV Drop-Down")
    phone.switch(card, "pad_sign", "Controller Sign")
    page.note(
        "The profile's name shows on the deck screens, with Bar Style set to Capsule. Tap RWKV for recall and "
        "today's results. The usage figure is set in Live Usage."
    )
    page.note("The sign stands beside RWKV while a game controller is connected.")
    ipad = sidebar.tablet()
    card = page.section("Status" if ipad else "Status in Landscape")
    if ipad:
        phone.switch(card, "status_in_bar", "In the Top Bar")
    phone.switch(card, "status_time", "Time")
    phone.switch(card, "status_ampm", "AM/PM")
    phone.switch(card, "status_network", "Wi-Fi and Cellular")
    phone.mapped(
        card,
        "battery_shown",
        "Battery",
        {"off": "Off", "icon": "Icon", "percent": "Icon and Percentage"},
        lambda s: "off" if not s.get("battery_icon") else "percent" if s.get("battery_percent") else "icon",
        {
            "off": {"battery_icon": False},
            "icon": {"battery_icon": True, "battery_percent": False},
            "percent": {"battery_icon": True, "battery_percent": True},
        },
    )
    page.note(
        "With In the Top Bar on, the iPad's own status bar is hidden while Kioku fills the screen."
        if ipad
        else "iOS hides its own status bar in landscape."
    )
