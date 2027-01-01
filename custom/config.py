"""The kit's settings: what each is at first, what is stored, and `on(feature)`.

They live in the profile manager's global meta under KEY: this device's own, never synced. A comment names the module
that reads a setting and says what it does. A switch without a row in Settings is in NO_ROW (settings/migrate.py) and
stays at its value here.

`settings()` is asked thousands of times in a review, so what is stored and the defaults are put together once and kept
until something is saved. Saving goes through `save`, which counts `revision` up.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

logger = logging.getLogger(__name__)

KEY = "kioku_custom"

DEFAULTS: dict[str, Any] = {
    "enabled": True,  # the switch over all others: off is Kioku without the kit
    # --- the bars' look ---
    "bar_style": "capsule",  # barstyle.py: capsule / classic, for the top bar, the answer bar and the links alike
    "bar_tint": "gray",  # barstyle.py: gray / slate / midnight / black / theme
    "slate_color": "#2b313b",  # barstyle.py: the bars' color as "slate"
    "style_looks": True,  # styles.py: each bar style keeps its own look
    "looks": {},  # styles.py: bar style -> the look it was left with
    "page_behind": True,  # floating.py: cards and lists run on behind the capsules
    # --- the answer bar ---
    "bottombar": True,
    "button_shape": "round",  # barsettings.py: round / medium / square
    "show_labels": True,  # barsettings.py: Again / Hard / Good / Easy under the intervals
    "left_handed": False,  # barsettings.py: the answer buttons, Edit and ⋯ the other way round
    "answer_edges": True,  # barsettings.py: answer buttons and Show Answer reach the screen's edges
    "wide_taps": True,  # barsettings.py: taps between and under the answer buttons go to the nearest one
    "color_again": "#9c403d",
    "color_hard": "#b5803f",
    "color_good": "#5ea446",
    "color_easy": "#3f78e6",
    "review_progress": True,  # barsettings.py: the review's progress along the top of the bar
    "undo_toast": True,  # undotoast.py: Undo and Edit for a moment after each answer
    # what is in it, and where (barlayout.py for the counts and the timer: above / left / right, the counts also top,
    # which is the top bar; "" is the bar style's own place)
    "strip_counts": True,  # the due counts, on the answer side too
    "strip_counts_bold": False,
    "counts_at": "above",  # upright
    "timer_at": "",
    "counts_at_side": "",  # on its side, and on an iPad
    "timer_at_side": "",
    "always_timer": True,  # the card timer also when the deck's options have it off
    "pos_timer": "counts",  # hidden: no timer; else timer_at says where (left / right: a place from an old version)
    "pos_timebox": "center",  # the timebox's text: center / left / right / hidden
    "timebox_line": True,  # the timebox's progress line along the top
    "pos_edit": "left",  # left / right / hidden
    "pos_more": "right",  # left / right / hidden
    "buttons_centered": True,  # the answer buttons in the middle whatever is beside them
    # its sizes in px (bottombar.py): Classic's, then Capsule's own ("cap_")
    "button_height": 28,
    "button_gap": 2,
    "button_radius": 6,
    "interval_size": 16,  # the interval above each label
    "label_size": 10,
    "label_gap": 1,  # between the interval and the label
    "strip_height": 24,  # the row of counts, timer, Edit and ⋯
    "strip_counts_size": 10,
    "timer_size": 18,  # the timer's and the timebox's text
    "icon_size": 18,  # Edit and ⋯
    "icon_inset": 12,  # from the screen's edge to Edit and ⋯
    "bottom_padding": 8,  # under the buttons in landscape (Kioku leaves iOS's whole 34)
    "bottom_padding_portrait": 18,  # clear of the home indicator, which is 13 pt up from the edge
    "cap_button_height": 40,
    "cap_button_gap": 5,
    "cap_interval_size": 16,
    "cap_label_size": 12,
    "cap_label_gap": 4,
    "cap_strip_height": 30,
    "cap_strip_counts_size": 16,
    "cap_timer_size": 14,
    "cap_icon_size": 20,
    "cap_bottom_padding": 6,
    "cap_bottom_padding_portrait": 16,  # just above the home indicator
    "bar_size": "standard",  # an old version's one choice of size (migrate.py makes the sizes above of it)
    # --- the top bar ---
    "topbar": True,
    "top_height": 32,
    "top_text": 14,  # topbar.py: the links' text size, px (☰ scales with it)
    "top_profile": True,  # tabbar.py: the profile's name in the middle, on the deck list and a deck's page
    "rwkv_drop": True,  # rwkvpop.py: RWKV in the bar opens a drop-down of figures
    "pad_sign": True,  # padsign.py: a sign beside RWKV while a game controller is connected
    "status_in_bar": True,  # onebar.py: iOS's status bar hidden on an iPad too, its figures in the top bar
    # batteryicon.py: what stands in for iOS's status bar while that is hidden (an iPhone on its side, an iPad)
    "battery_icon": True,
    "battery_percent": True,
    "battery_size": 130,  # % of the status bar's size
    "status_time": True,
    "status_ampm": True,  # AM or PM with it, on a 12-hour phone
    "status_network": True,  # Wi-Fi or the cellular type
    # monitor.py: usage figures beside ☰, each one of BAR_CHOICES or "" for none
    "usage_bar": "",
    "usage_bar_2": "",
    "usage_bar_3": "",
    "usage_pill": True,  # as one figure in a capsule
    "usage_every": "5",  # seconds between its readings: 1 / 2 / 5 / 10 / 30
    # usagepop.py: what their drop-down shows, a line of figures and the graphs
    "pop_summary": True,
    "pop_cpu": True,
    "pop_drain": True,
    "pop_mem": False,
    "pop_heat": False,
    "pop_level": False,
    "empty_bars": [],  # deckbar.py: screens whose bottom bar has only hidden buttons (found, not set by hand)
    # --- the deck list and a deck's page ---
    "ios_pages": True,  # pagelook.py: both as iOS lists, and the system font on Anki's pages
    "in_place": True,  # inplace.py: both at once, then kept up to date in place
    "today_card": True,  # pagelook.py: Today at the top of the deck list: due, learning, new
    "deck_search": True,  # deckfind.py: Search Decks and Due Only beside the deck list's title
    "due_only": False,  # deckfind.py: Due Only is on, as last tapped there
    "pull_sync": True,  # pagelook.py: pull the deck list down to sync
    "next_deck": True,  # nextdeck.py: the finished deck's page offers the next one with cards due
    # heatmap.py: a square for every day's reviews
    "heat_list": True,  # under the deck list
    "heat_deck": True,  # on a deck's page: that deck's
    "heat_figures": True,  # the average, the days learned and the streaks under it
    "heat_color": "green",  # one of accent.COLOURS, or accent: the same as that
    "heat_span": "year",  # year / half (six months)
    "heat_due": True,  # the days ahead by the cards due then
    "heat_left_out": [],  # deck ids: with their subdecks, not counted under the deck list
    "heat_from_addon": False,  # heataddon.py: Review Heatmap's own settings have been taken over
    "density": "standard",  # deckskin.py: compact / standard / roomy rows
    "page_tint": "accent",  # deckskin.py: the color behind the decks (TINTS, OTHER_TINTS)
    "page_depth": "medium",  # deckskin.py: how deep it is: soft / medium / deep
    "deck_covers": True,  # decks/covers.py: a gradient tile for each top-level deck
    "cover_style": "each",  # decks/covers.py: each (a color for each deck) / match (the background's)
    "covers": {},  # deckskin.py: top-level deck id -> the cover chosen in its options
    "crisp_counts": True,  # deckskin.py: clearer blue, red and green for the due counts
    "deck_swipe": True,  # deckmenu.py: swipe a deck's row for its actions
    "deck_hold": True,  # deckmenu.py: hold a deck for its preview and menu
    "deck_drag": True,  # deckmenu.py: hold a deck and carry it onto another
    "deck_sheet": True,  # deckmenu.py: a deck's ⋯ opens a sheet from the bottom
    "side_by_side": True,  # sidebar.py: the decks beside the cards on an iPad
    "late_deck_counts": True,  # deckcounts.py: RWKV's pass over the counts starts once the list is drawn
    # --- cards ---
    "bars_away": "off",  # roomy.py: which bars are out of the card's way in a review
    "card_font": "own",  # cardstyle.py: own / system / serif / rounded / mono
    "card_tilt": False,  # cardstyle.py: the card moves a little with the device (uses the motion sensor)
    "card_fade": False,  # motion.py: a new card, and the answer, come in with card_anim
    "card_anim": "fade",  # motion.py: fade / flip / slide
    "tight_cards": True,  # cardspace.py: blank lines in a card take a third of a line
    "hide_ankihub_link": True,  # motion.py: AnkiHub's "View Note on AnkiHub" left out of the cards
    "card_hold": True,  # cardhold.py: hold a card for its flags, Mark, Edit, Bury, Suspend
    "card_audio": False,  # quietaudio.py: Kioku's sound players
    "card_edge": True,  # cardedge.py: the card view's color behind the page (no light line over the bar)
    "card_was": [],  # cardedge.py: the last card's color, light and dark; a review opens on it
    "card_ahead": True,  # ahead.py: the next card's pictures loaded while the answer is read
    "quick_limit_label": True,  # limitlabel.py: the review limit's "(/total)" without a deck tree read per answer
    # moremenu.py: the review's ⋯ menu
    "more_condense": True,  # the card, note and audio rows fold into Card ›, Note ›, Audio ›
    "zoom_menu": True,  # A−, the size and A+ at its top
    "keep_toggles": True,  # it stays open while its switches are flipped
    "keep_awake": False,  # the screen stays on while Kioku is in front
    "awake_review": True,  # ... while reviewing, until 3 minutes pass without a card
    # --- fingers ---
    # gestures.py: Anki's own actions for a tap or a swipe on the card (ACTIONS)
    "taps": True,
    "tap_question": "show",
    "tap_left": "none",
    "tap_center": "none",
    "tap_right": "none",
    "swipes": True,
    "swipe_left": "none",
    "swipe_right": "",  # "": Show Answer while Swipe to Grade is on, else back to the deck list (gestures.swipe)
    "tools_overlay": True,  # the round ⋯ on the card
    "tools_position": "right",
    "flip_tick": True,  # haptics.py: a soft haptic as the answer shows
    "grade_tick": True,  # ... a light one as a card is answered
    "feedback_ticks": True,  # ... one for Undo
    "swipe_grade": True,  # swipegrade.py: swipe the answer to grade it
    "swipe_grade_asked": False,  # the first swipe asks before any grades
    "edge_back": True,  # edgeback.py: swipe from the left edge to go back
    "edge_first": True,  # uikit.py: Kioku's taps before iOS's gestures at the screen's edges, in a review
    "landscape_taps": True,  # landscape.py, uikit.py: edge taps reach the bars at once in landscape
    "fast_touch": True,  # touch.py: a passive prelude listener, touch-action on Anki's pages, still bars
    "scroll_to_top": True,  # statustap.py: a status bar tap scrolls the page in front to its top
    "scrolling": True,  # scrolling.py: Qt's lists scroll with a finger, at iOS's speed
    "long_press_select": True,  # listtaps.py: a long press starts choosing several rows of a list
    "pad_presses_once": True,  # padinput.py: iOS's keyless copies of controller buttons left out
    "pad_turned": False,  # padturn.py: a controller held with A at the top; its directions go by the hand
    "no_auto_pad": True,  # nopad.py: the number pad only when a number field is tapped
    # --- colors, light and dark, text, motion ---
    "accent": "blue",  # accent.py
    "tone_on": True,  # tone.py: the slider from light to dark
    "tone_level": -1,  # ... 0 light to 100 dark; -1: whatever theme is set
    "tone_sun": False,  # ... the shade follows sunrise and sunset
    "tone_night": 100,  # ... how dark the night gets then
    "light_before": None,  # darkmode.py: what showed before Dark Mode was switched on in the ⋯ menu
    "text_size": "85",  # textsize.py: text and pages smaller with the interface size at 100%
    "dynamic_type": False,  # textsize.py: the device's own text size on top of it
    "card_zoom": 100,  # cardtext.py: the cards' text size, %
    "decks_text": 100,  # pagetext.py: the other screens', %
    "stats_text": 100,
    "editor_text": 100,
    "page_moves": True,  # pagemoves.py: screens and windows open with a short zoom or fade
    "press_shrink": True,  # motion.py: buttons shrink while pressed
    "scroll_shadow": True,  # motion.py: a scrolled page fades out under a capsule; Classic: a shadow under the bar
    "theme_fade": True,  # bars/covers.py: a change of light and dark fades
    "slide_pages": True,  # slides.py: iOS's push between the pages of Settings
    "quick_theme": True,  # quicktheme.py: a change of light and dark keeps Qt's style (a third of the time)
    "voiceover": True,  # a11y.py: spoken names, only while VoiceOver is on
    # --- Settings and other windows ---
    "ankimobile": True,  # prefswindow.py: Preferences as an iOS list of pages
    "one_list": True,  # onelist.py: Anki's settings and the kit's in one list, by subject
    "tidy_prefs": True,  # tidyprefs.py: Anki's settings pages without the rows that do nothing here
    "web_settings": True,  # webprefs.py: Settings drawn as one web page, which iOS scrolls and slides
    "copy_bars": False,  # handover.py: settings from another device bring its top bar and answer bar too
    "keep_prefs": True,  # prefskeep.py: Preferences kept built between openings, dropped on any change
    "settings_search": True,  # settingsearch.py: a search field at the top of the list
    "warm_pages": True,  # warm.py: its pages got ready while the window sits open
    "previews_folded": False,  # rows.py: the pictures over its pages folded up to their handle
    "navbar": True,  # navbar.py: iOS 26 title bars (a chevron for Back, no rule) in every window
    "anki_windows": True,  # ankiwindows.py: Custom Study, choosers, prompts, Note Types, Browse, Anki's forms
    "addon_look": True,  # addonsui.py: Add-ons as an iOS list, and add-ons' own settings windows in its look
    "round_menus": True,  # menupanel.py: iOS 26 menus: a rounded panel, a shadow, symbols, a fade
    "keep_menus": True,  # menus.py: a window's menu kept between openings (no new native window each time)
    "ios_toasts": True,  # toast.py: Anki's yellow tooltips as iOS capsules
    "ios_alerts": True,  # alerts.py: message boxes and the sync box as iOS 26 alerts
    "native_prompts": True,  # nativeprompt.py: a name is asked for in the device's own alert
    "window_process": True,  # webshare.py: a window's page runs in the top bar's WebKit process
    # --- Browse and the editor ---
    "browse_list": True,  # browselist.py: Browse as a list on a narrow screen
    "browse_behind": True,  # browseopen.py: Browse looks for cards in the background, and opens at once
    "web_sidebar": True,  # browsetree.py: its sidebar without the wait, scrolled by iOS
    "card_on_top": True,  # cardontop.py: upright, the card on top and the list under it
    "card_drag": True,  # carddrag.py: a card dragged onto a deck in the sidebar, on an iPad
    "editor_ahead": True,  # editorahead.py: the next editor's page loaded before it is asked for
    "quiet_saves": True,  # quietsaves.py: a note nobody has touched isn't saved field by field
    # --- RWKV and Remaining Time ---
    "rwkv_threads": 0,  # rwkvcores.py: 0 for every core (the fork's own); 2, 3 or 4 from the next start
    "rwkv_keep_state": True,  # rwkvstate.py: RWKV's saved state still used after the app is reinstalled
    # rtbox.py: the Remaining Time box
    "rt_look": "bars",  # drawn as the bars; "panel", "none": the add-on's own
    "rt_tone": "auto",  # ... always "light" or "dark"
    "rt_join": True,  # at the bottom of the screen, part of the answer bar's capsule
    "rt_button": True,  # its Settings button
    "rt_placed": False,  # moved to the bottom of the screen in landscape, once
    "rt_built_in": 0,  # builtin.py: the add-on that comes with the app, as last put in place
    # --- starting, sync, files ---
    "opening": True,  # opening.py: an opening screen over the start, until the first screen has drawn
    "opening_dark": True,  # opening.py: ... in dark, whatever the app is in
    "resume_deck": "page",  # lastdeck.py: what Kioku opens on
    "app_icon": "kioku",  # appicon.py: the Home Screen's icon, kioku / anki
    "auto_sync": True,  # autosync.py: sync when Kioku leaves the screen and comes back
    "backup_hours": 3,  # battery.py: hours between Anki's automatic backups
    "backup_skipped": None,  # backups.py: the last automatic one had no room in memory (when, and which profile's)
    "open_in": True,  # openin.py: decks and add-ons from the share sheet
    "recover_pages": True,  # recover.py: Anki draws a page again when iOS ended its process
    # --- speed, battery, readings ---
    "speed": True,  # speed.py, lookups.py, loads.py, eventfilter.py, pagescripts.py, gcquiet.py, barmeasure.py
    "battery": True,  # battery.py: quieter logs, fewer backups
    "quiet_gc": True,  # gcquiet.py: young collections after a window closes, none during a review
    "sound_end_check": True,  # soundend.py: a sound's end checked near its end, not every 100 ms
    "monitor": True,  # monitor.py: a usage reading each minute while Kioku is in front, for Live Usage
    "drain_last": None,  # monitor.py: the last session's battery use, % per hour, shown until this one's is known
    "profiling": False,  # profiling.py: what is slow, in a log of its own
}

_EMPTY: dict[str, Any] = {}
_cache: dict[str, Any] | None = None
# the stored dict that _cache was made from, kept rather than its id(), which the next dict can get
_cache_source: Any = None
revision = 0  # goes up at every save: whoever holds something made of the settings sees that it is behind


def stored_settings() -> dict[str, Any]:
    try:
        # (not `import aqt`: it costs more than all the rest here, and before Anki has loaded there is nothing to read)
        stored = sys.modules["aqt"].mw.pm.meta[KEY]
    except (AttributeError, KeyError, TypeError):  # no window, no profiles, nothing saved yet
        return _EMPTY
    return stored if isinstance(stored, dict) else _EMPTY


def settings() -> dict[str, Any]:
    """The settings as they are now: every key of DEFAULTS, with what is stored over it. Not to be changed: `save`."""
    global _cache, _cache_source
    stored, now = stored_settings(), _cache
    if now is None or _cache_source is not stored:
        now = _cache = {**DEFAULTS, **stored}
        _cache_source = stored
    return now  # (not _cache, which a save meanwhile, on another thread, empties)


def value(name: str) -> Any:
    return settings().get(name)


def on(feature: str) -> bool:
    """Whether a feature is active now: its switch, and the one over all."""
    s = settings()
    return bool(s["enabled"] and s.get(feature))


# what migrate.py reads and nothing else does: kept until it has run, as other parts save earlier in a start
OLD_KEYS = ("day_glow", "strip_edit", "strip_more", "strip_timer", "strip_timebox")


def put(values: dict[str, Any]) -> None:
    """Settings that count from now on, though nothing writes them down yet: for one that changes many times a second.
    save({}) does that once it rests."""
    global _cache, revision
    import aqt

    merged = {**stored_settings(), **values}
    old = OLD_KEYS if "bar_style" not in merged else ()
    aqt.mw.pm.meta[KEY] = {k: v for k, v in merged.items() if k in DEFAULTS or k in old}
    _cache = None
    revision += 1


def save(values: dict[str, Any]) -> None:
    """Store settings, at once: in the global profile's row, as Kioku's own View › Show Menu Row is, so they survive the
    app being ended."""
    import aqt

    put(values)
    pm = aqt.mw.pm
    try:
        pm.db.execute("update profiles set data = ? where name = ?", pm._pickle(pm.meta), "_global")
        pm.db.commit()
    except Exception:
        logger.exception("saving the kit's settings")


def reset() -> None:
    """Everything as at first."""
    import aqt

    # (records of what was done once, not settings: a deleted Remaining Time stays away, its place is left alone)
    kept = {k: value(k) for k in ("rt_built_in", "rt_placed", "heat_from_addon")}
    aqt.mw.pm.meta[KEY] = {}
    # (with these two, or migrate.py would take what is stored for an old version's settings)
    save({**{k: DEFAULTS[k] for k in ("bar_style", "pad_turned")}, **kept})
