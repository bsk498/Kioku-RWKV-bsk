"""Do the places the kit patches still exist?

After a Kioku or Anki update one of them may have moved. The feature that needs it is then left out (Anki's own way
there) instead of breaking the app, and the problem goes to kioku.log and to the top of the kit's settings. Two things
put problems on the list: a feature that couldn't install (`failed`), and `check`, which goes through the tables below
once Anki's backend is up, as some of what the kit needs is only missed much later, when it runs. patch_ipa.py (beside
this folder in the kit) looks for the same names in the files before it builds an IPA.
"""

from __future__ import annotations

import importlib
import logging
import os
from importlib.util import find_spec
from typing import Any

logger = logging.getLogger(__name__)

problems: list[str] = []

# (where, the names that must be there, what is left out without them). Where: a module, or something in it after a
# colon.
ANKI = (
    ("aqt.reviewer:Reviewer", "_bottomHTML _showAnswerButton _showEaseButtons _linkHandler", "answer bar"),
    ("aqt.reviewer", "ReviewerBottomBar", "answer bar"),
    (
        "aqt.reviewer:Reviewer",
        "_showQuestion _render_answer _on_question_rendered _on_answer_rendered _scheduling_states_are_populated",
        "a card and its buttons drawn at once",
    ),
    ("aqt.reviewer:Reviewer", "_initWeb", "review pages drawn again"),
    ("aqt.reviewer:Reviewer", "_getTypedAnswer", "Show Answer without asking the page"),
    ("aqt.reviewer:Reviewer", "_answerCard", "the wait between cards"),
    ("aqt.reviewer:Reviewer", "_contextMenu _addMenuItems", "review menu, gestures"),
    ("aqt.reviewer:Reviewer", "bury_current_card suspend_current_card on_card_info", "a card held down"),
    (
        "aqt.reviewer:Reviewer",
        "set_flag_on_current_card toggle_mark_on_current_note replayAudio",
        "a card held down, taps and swipes",
    ),
    ("aqt.reviewer:Reviewer", "lastCard op_executed", "Edit Previous Card"),
    ("aqt.reviewer:Reviewer", "refresh_if_needed", "sync when back, over a review just opened"),
    ("aqt.reviewer:Reviewer", "_review_limit_label", "review limit count in the background"),
    ("aqt.reviewer", "rwkv_review_potential_label", "review limit count in the background"),
    ("aqt.reviewer:Reviewer", "run_deck_count_refresh", "deck list counts after drawing"),
    (
        "aqt.deckbrowser:DeckBrowser",
        "_drawButtons _DeckBrowser__renderPage _renderPage _collapse _render_rwkv_deck_counts refresh show",
        "deck list changed in place",
    ),
    ("aqt.overview:Overview", "_renderPage _renderBottom _make_bottom_links refresh show", "a deck's page"),
    (
        "aqt.toolbar:Toolbar",
        "draw redraw set_sync_status set_sync_active update_sync_status",
        "top bar",
    ),
    ("aqt.toolbar", "ToolbarWebView TopWebView BottomWebView", "top bar"),
    ("aqt.toolbar:TopWebView", "update_background_image", "Slate"),
    ("aqt.main:AnkiQt", "setupMainWindow set_theme", "Slate, light and dark"),
    ("aqt.main:AnkiQt", "on_periodic_backup_timer onRefreshTimer", "less work in the background"),
    ("aqt.main:AnkiQt", "onOpenBackup on_create_backup_now", "backups in Settings"),
    (
        "aqt.main:AnkiQt",
        "garbage_collect_now deferred_delete_and_garbage_collect",
        "memory cleaned up between reviews",
    ),
    ("aqt.main:AnkiQt", "can_auto_sync _sync_collection_and_media _refresh_after_sync", "sync when back"),
    ("aqt.utils", "current_window", "sync when back, over a review just opened"),
    ("aqt.main:AnkiQt", "maybe_auto_sync_on_open_close", "the sync at the start asks first"),
    ("aqt.main:AnkiQt", "on_sync_button_clicked", "pull to sync"),
    ("aqt.main:AnkiQt", "undo undo_actions_info", "Undo for a moment"),
    ("aqt.main:AnkiQt", "moveToState _selectedDeck", "going from screen to screen"),
    ("aqt.main:AnkiQt", "onAppMsg", "files opened from other apps"),
    ("aqt.main:AnkiQt", "onEditCurrent", "a card held down, Edit Previous Card"),
    ("aqt.editor:EditorMode", "EDIT_CURRENT", "Edit Previous Card"),
    ("aqt.editor:Editor", "set_note", "Edit Previous Card"),
    ("aqt.editor:NewEditor", "set_note", "Edit Previous Card"),
    ("aqt.flags:FlagManager", "all", "a card held down"),
    ("aqt.addons:AddonManager", "loadAddons", "Remaining Time and the heat map built in, add-ons' bytecode"),
    ("anki.dbproxy:DBProxy", "_query executemany", "the heat map, slow reads named"),
    ("aqt.taskman:TaskManager", "run_in_background", "review limit count in the background"),
    (
        "aqt.theme:ThemeManager",
        "apply_style _apply_style _current_widget_style _default_style",
        "light and dark switched at once",
    ),
    ("anki.collection:Collection", "sync_collection", "sync when Kioku is left"),
    ("anki.collection:Collection", "sync_status", "a sync nobody tapped asks first"),
    ("aqt.mediasync:MediaSyncer", "start is_syncing", "a sync nobody tapped asks first"),
    ("anki.scheduler.v3:Scheduler", "describe_next_states", "Undo for a moment"),
    (
        "aqt.gui_hooks",
        "main_window_did_init profile_did_open state_will_change state_did_change state_did_undo theme_did_change "
        "style_did_init operation_did_execute collection_did_load sync_will_start sync_did_finish "
        "webview_will_set_content webview_did_receive_js_message "
        "top_toolbar_will_set_left_tray_content top_toolbar_will_set_right_tray_content "
        "reviewer_did_show_question reviewer_did_show_answer reviewer_did_answer_card reviewer_will_end "
        "reviewer_will_show_context_menu av_player_will_play av_player_did_end_playing "
        "deck_browser_will_render_content deck_browser_did_render deck_browser_did_update_counts "
        "deck_browser_will_show_options_menu overview_will_render_content overview_did_refresh",
        "",
    ),
    (
        "aqt.addons:AddonsDialog",
        "redrawAddons onToggleEnabled onConfig onViewPage onViewFiles onDelete should_grey compatible_string",
        "iOS Add-ons",
    ),
    ("aqt.addons:ConfigEditor", "updateText accept", "add-on config form"),
    ("aqt.gui_hooks", "addons_dialog_will_show", "iOS Add-ons"),
    (
        "aqt.browser.table.table:Table",
        "is_notes_mode _save_header _restore_header _reverse _set_sort_indicator _on_column_toggled _save_selection "
        "_restore_selection _intersected_selection len_selection get_selected_card_ids",
        "Browse as a list",
    ),
    (
        "aqt.browser.table.table:Table",
        "search toggle_state select_single_card select_all invert_selection clear_selection",
        "Browse opens before its cards are found",
    ),
    ("aqt.browser.table.table:Table", "_qualify_selected_rows", "choosing cards in Browse"),
    (
        "aqt.browser.browser:Browser",
        "setupSearch search reopen delete_selected_notes updateTitle on_all_or_selected_rows_changed "
        "on_current_row_changed onNote",
        "Browse opens before its cards are found",
    ),
    (
        "aqt.browser.browser",
        "suspend_cards unsuspend_cards bury_cards unbury_cards remove_notes",
        "Undo in Browse's messages",
    ),
    ("aqt.browser.table.model:DataModel", "search toggle_state", "Browse opens before its cards are found"),
    (
        "aqt.browser.table.model:DataModel",
        "_fetch_row_from_backend get_row active_column_index mark_cache_stale",
        "columns in Browse",
    ),
    ("aqt.utils", "GetTextDialog", "iOS text prompts"),
)

KIOKU = (
    ("kioku.patches", "HIDE_MENU_ROW", "top bar"),
    ("kioku.patches", "_patch_timers", "Anki's 1 s wake-up runs again"),
    ("kioku.backups", "fits", "a backup that was skipped"),
    ("aqt.utils", "_kioku_fit_tooltip _kioku_tooltip closeTooltip", "Kioku's tooltip fitting"),
    ("kioku.windows", "_fit_tabs TabStrip TAB_STRIP", "Preferences as one list"),
    ("kioku.windows", "TitleBar BAR_PROPERTY BAR_HEIGHT", "iOS 26 title bars"),
    ("kioku.windows:TitleBar", "paintEvent update_title add_action place", "iOS 26 title bars"),
    ("kioku.windows", "WindowManager", "add-on windows"),
    ("kioku.windows:WindowManager", "_adopt _relayout_windows", "add-on windows"),
    ("kioku.windows:WindowManager", "_layout _refill _recenter_cards", "add-on windows with names of their own"),
    ("kioku.windows", "_relayout_page _back", "add-on windows with names of their own"),
    ("kioku.windows", "keyboard_overlap _is_web_view", "fields over the keyboard"),
    ("kioku.windows", "_manager", "one event filter"),
    ("kioku.webengine", "_popup_watcher _window_order", "one event filter"),
    ("kioku_platform.webview:WebView", "evaluate set_user_scripts load_url", "scripts and pages"),
    ("kioku_platform.webview:WebView", "close", "windows open fast"),
    (
        "kioku_platform.webview",
        "WKWebViewConfiguration prop send_message objc_id SEL",
        "windows open fast",
    ),
    (
        "kioku.webengine:QWebEnginePage",
        "_on_load_finished _on_channel_call",
        "two pages soon after each other",
    ),
    ("kioku_platform.webview", "KiokuNavigationDelegate _views", "pages drawn again, status bar tap"),
    ("kioku_platform.gamepad", "_Pad _address", "controller"),
    ("kioku_platform.gamepad:_Pad", "_changed", "controller"),
    (
        "kioku.gamepad",
        "DEFAULTS OTHER REVIEW instance load_settings save_settings settings_changed ControlsDialog Gamepads Settings "
        "Actions _target_window",
        "controller",
    ),
    ("kioku.gamepad:Gamepads", "action_for axes button reload", "controller"),
    (
        "kioku.gamepad",
        "Action ACTIONS ACTION_BY_ID REPEATING STICK_THRESHOLD META_KEY overlaps action_label",
        "the D-pad's zoom",
    ),
    ("kioku.gamepad:Gamepads", "_down connected", "the D-pad's zoom"),
    ("kioku.gamepad:ControlsDialog", "actions_in", "controller"),
    ("kioku.gamepad:Actions", "run", "the controller's Undo"),
    ("kioku.fullscreen", "SWIPE", "no full screen"),
    ("waitress.server:BaseWSGIServer", "accept", "local web server"),
    ("waitress.wasyncore:dispatcher", "close", "local web server"),
    ("waitress.adjustments:Adjustments", "asyncore_loop_timeout", "local web server"),
    ("kioku.mediaserver", "ensure_running", "local web server"),
)

# in Anki's script of the answer bar's page (web/js/reviewer-bottom.js)
SCRIPT = (
    "function showQuestion",
    "function showAnswer",
    "function setRemainingCounts",
    "function updateTimeboxProgress",
    "function updateTime",
    "intervalId",
    "reviewerTransitionActive",
)

# Anki's windows that windows/ restyles: their module, class and form, and the names in the form's file (each window
# also looks when it opens; one that is missing: Anki's look). The card preview has no form.
WINDOWS = (
    (
        "aqt.customstudy",
        "CustomStudy",
        "customstudy",
        "radioNew radioRev radioForgot radioAhead radioPreview radioCram groupBox spin preSpin postSpin title cardType "
        "buttonBox",
    ),
    ("aqt.studydeck", "StudyDeck", "studydeck", "label filter list buttonBox"),
    ("aqt.models", "Models", "models", "modelsList buttonBox"),
    (
        "aqt.fields",
        "FieldDialog",
        "fields",
        "fieldList fieldAdd fieldDelete fieldRename fieldPosition buttonBox",
    ),
    ("aqt.browser.browser", "Browser", "browser", "searchEdit tableView"),
    (
        "aqt.stats",
        "NewDeckStats",
        "stats",
        "web deckArea buttonBox verticalLayout horizontalLayout_3 horizontalLayout_4",
    ),
    (
        "aqt.clayout",
        "CardLayout",
        "template",
        "front_button back_button changes_affect_label horizontalLayout",
    ),
    (
        "aqt.clayout",
        "CardLayout",
        "preview",
        "preview_front preview_back cloze_number_combo horizontalLayout",
    ),
    ("aqt.clayout", "CardLayout", "clayout_top", "card_type_label templatesBox horizontalLayout"),
)


def failed(feature: str, error: BaseException) -> None:
    """A feature that couldn't install."""
    problems.append(f"{feature}: {type(error).__name__}: {error}")


def missing(obj: object, *names: str) -> list[str]:
    return [n for n in names if not hasattr(obj, n)]


def check() -> list[str]:
    """Once Anki's backend is up: its screen modules need the translations as they are imported."""
    found: list[str] = []
    for look in (_tables, _script, _anki_windows, _sound_player, _saved_state, _prelude):
        try:
            found += look()
        except Exception as e:
            found.append(f"{look.__name__.strip('_')}: {type(e).__name__}: {e}")
    problems.extend(p for p in found if p not in problems)
    if problems:
        logger.warning("kioku.custom compatibility: %s", "; ".join(problems))
    else:
        logger.info("kioku.custom compatibility: all patch points found")
    return problems


def _tables() -> list[str]:
    out: list[str] = []
    for where, names, what in ANKI + KIOKU:
        module, _, inside = where.partition(":")
        try:
            place: Any = importlib.import_module(module)
            if inside:
                place = getattr(place, inside)
        except (ImportError, AttributeError) as e:
            if (moved := f"{module}: {e}") not in out:
                out.append(moved)
            continue
        out += [_line(where, name, what) for name in missing(place, *names.split())]
    return out


def _line(where: str, name: str, what: str) -> str:
    return f"{where.replace(':', '.')}.{name} missing" + (f" ({what})" if what else "")


def _script() -> list[str]:
    from aqt.utils import aqt_data_folder

    path = os.path.join(aqt_data_folder(), "web", "js", "reviewer-bottom.js")
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ["reviewer-bottom.js missing (answer bar)"]
    return [f"reviewer-bottom.js: {n} missing (answer bar)" for n in SCRIPT if n not in text]


def _source(module: str) -> str:
    """A module's text, read from its file: nothing is imported to be looked at."""
    spec = find_spec(module)
    with open(spec.origin if spec and spec.origin else module, encoding="utf-8") as f:
        return f.read()


def _anki_windows() -> list[str]:
    out: list[str] = []
    for module, cls, form, names in WINDOWS:
        try:
            if f"\nclass {cls}(" not in _source(module):
                out.append(f"{module}.{cls} missing (iOS look for Anki's windows)")
                continue
            source = _source(f"aqt.forms.{form}")
            if "import *" in source or len(source) < 400:  # the version shim: read the Qt 6 form itself
                source = _source(f"_aqt.forms.{form}_qt6")
            gone = [n for n in names.split() if f"self.{n} =" not in source]
            out += [_line(f"forms.{form}", n, f"iOS look for {cls}") for n in gone]
        except Exception as e:
            out.append(f"{module}: {e} (iOS look for Anki's windows)")
    return out


def _sound_player() -> list[str]:
    """Kioku's: only where it is (iOS) and in use, as looking at it loads AVFoundation."""
    from ..system import quietaudio

    if quietaudio.off():
        return []
    try:
        import kioku_platform.audio as audio
    except ImportError:
        return []
    names = missing(audio.AVFoundationPlayer, "play", "_poll", "toggle_pause", "seek_relative")
    return [_line("kioku_platform.audio.AVFoundationPlayer", n, "sound end check") for n in names]


def _saved_state() -> list[str]:
    """What tells whose RWKV's saved state is: in whichever module of the fork has it."""
    from ..rwkv import rwkvstate

    home = rwkvstate._home()
    names = missing(home, "_rwkv_collection_cache_key", "_rwkv_state_cache_metadata_compatible")
    return [_line(home.__name__, n, "RWKV saved state across installs") for n in names]


def _prelude() -> list[str]:
    """The tap listener in the script Kioku puts into every page."""
    import kioku.webscripts

    from ..input import touch

    if any(known in kioku.webscripts.PRELUDE for known in (touch._PRELUDE_OLD, touch._PRELUDE_NEW)):
        return []
    return ["kioku.webscripts.PRELUDE: tap listener changed (touch)"]
