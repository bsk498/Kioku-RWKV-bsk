"""Every place in Kioku, Anki and the RWKV fork that the kit leans on, by file and by what stops working without it.

`check()` looks for each in an unpacked app before the kit goes in. What it doesn't find has moved in an update: the kit
leaves that feature out on the phone, and the build that would publish it is held back (kioku_update.py). A text that
several classes of a file share is looked for inside one of them.

Every name core/compat.py checks on the phone, and every hook of Anki's the kit uses, has to be here
(test/t70_tooling.py). Left out on purpose: what usage/profiling.py times (it skips a name it can't find) and Qt's own
classes.
"""

from __future__ import annotations

import os
import re
from typing import NamedTuple


class Inside(NamedTuple):
    """A text inside the class or function that starts with `where`."""

    where: str
    text: str


POINTS = {
    "app/kioku/__main__.py": {
        "the hook": ("patches.apply()",),
        "kioku.log written in batches": ("class _Tee(",),
        "compiled protobuf": (
            "_setup_environment()\n",
            "DOCUMENTS = ",
        ),
    },
    "app/kioku/advanced.py": {
        "Kioku's Advanced page made when opened": (
            "self.kioku_advanced = AdvancedTab(self)",
            "self.form.tabWidget.addTab(self.kioku_advanced.scroll, ",
        ),
    },
    "app/kioku/ankiwebsync.py": {
        "the media count beside Sync's symbol": ("b.textContent = text;",),
    },
    "app/kioku/backups.py": {
        "backups in Settings: one that was skipped": ("def fits(", "if size and not fits(size):"),
    },
    "app/kioku/fullscreen.py": {
        "no full screen: its swipe on no page": ("SWIPE = True\n", "    if SWIPE:"),
    },
    "app/kioku/gamepad.py": {
        "controller: Undo on any screen": (
            Inside("class Actions", "def run("),
            Inside("class Settings", "def from_dict("),
            Inside("class Settings", "def owner("),
            "def _target_window(",
            '"undo": ["L1"],',
            '"previous": ["L1"],',
        ),
        "controller: a D-pad sent as the right stick": (
            Inside("class Gamepads", "def axes(self, stick: str, x: float, y: float)"),
            Inside("class Gamepads", "self._scroll_speed = 0.0"),
            Inside("class Gamepads", "self._scroller = QTimer()"),
        ),
        "controller: its sign in the top bar": (
            Inside("class Gamepads", "self.controllers"),
            "def settings_changed(",
        ),
        "controller: its mark on the deck just left": (
            Inside("class Actions", "self.deck_id: str | None = None"),
            Inside("class Gamepads", "self.actions = Actions()"),
        ),
        "controller: its mark round a long deck name": ("tr.kioku-pad a.deck { outline: 3px solid ",),
        "controller: A and B outside a review": ('"select": ["A"],\n        "back": ["B", "View"],',),
        "controller: ↑ and ↓ scroll a card": ('"scroll-up": ["Up"],\n        "scroll-down": ["Down"],',),
        "controller: first presses in the log": (
            Inside("class Gamepads", "def button("),
            Inside("class Gamepads", "def action_for("),
        ),
        "controller: held with A at the top": (
            Inside("class Gamepads", "def axes("),
            Inside("class Gamepads", "self.button(name, on, stick)"),
        ),
        "controller: its buttons changed by the kit": (
            Inside("class Gamepads", "def reload("),
            "DEFAULTS: dict[str, dict[str, list[str]]] = {",
            'REVIEW = "review"',
            'OTHER = "other"',
            "def instance(",
            "def load_settings(",
            "def save_settings(",
        ),
        "controller: the D-pad zooms": (
            "class Action:",
            "ACTIONS: list[Action] = [",
            "ACTION_BY_ID = {",
            "REPEATING = {",
            "STICK_THRESHOLD = ",
            "META_KEY = ",
            "def overlaps(",
            "def action_label(",
            Inside("class Settings", "def remove("),
            Inside("class Gamepads", "def _down("),
            Inside("class Gamepads", "def connected("),
        ),
        "controller: scrolling right after the answers in Controls…": (
            Inside("class ControlsDialog(", "def actions_in("),
        ),
        "controller settings in the iOS look": (
            "class ControlsDialog(",
            "class BindingsDialog(",
            "class ButtonPicker(",
        ),
    },
    "app/kioku/mediaserver.py": {
        "dead listener guard": ("def ensure_running(",),
    },
    "app/kioku/patches.py": {
        "top bar: hiding the menu row": ('HIDE_MENU_ROW = "kioku_hide_menu_row"',),
        "tooltips in landscape": ("aqt.utils._kioku_fit_tooltip = ",),
        "no 1 s wake-up (Kioku's own patch)": ("def _patch_timers(",),
        "speed: review bar measured once": ("def _patch_review_bar_height",),
        "capsule messages": ("aqt.utils._kioku_tooltip = ",),
    },
    "app/kioku/screenedges.py": {
        "answer bar: home indicator padding": ("setProperty('--kioku-safe-",),
        "capsules close to the clock": ("mw.setContentsMargins(0, safe.top(), 0,",),
    },
    "app/kioku/webengine.py": {
        "two pages soon after each other: the first is broken off": (
            "def _on_load_finished(self, ok: bool) -> None:\n        if not ok and self._retry_local_load():",
        ),
        "two pages soon after each other": (
            "self._last_load = (qurl.toString(), self._profile._headers_for(qurl))\n        self._retried = False",
        ),
        "two pages soon after each other: which one is ready": (
            "def _on_channel_call(\n        self, obj: str, method: str, args: list, main_frame",
        ),
        "a finished deck's page that is left: no box": ("self._web.on_alert = self._on_alert",),
        "speed: one event filter": (
            "_popup_watcher = _PopupWatcher(",
            "_window_order: ",
        ),
        "an editor's page made ahead": ("self._web = platform.WebView()",),
        "Fast Settings": ("QEvent.Type.ParentChange,",),
        "windows open fast": (
            Inside("class QWebEnginePage(", "self._web = platform.WebView()"),
            Inside("class QWebEnginePage(", "self.destroyed.connect(self._web.close)"),
            Inside("class QWebEnginePage(", "loadFinished = pyqtSignal(bool)"),
            Inside("class QWebEnginePage(", "self._loading = (self.url(), qurl)"),
            Inside("class QWebEnginePage(", "self._web.on_load_finished = self._on_load_finished"),
        ),
        "an open editor drawn again when iOS ends its process": (
            Inside("class QWebEnginePage(", "self._last_load = (qurl.toString(), self._profile._headers_for(qurl))"),
        ),
    },
    "app/kioku/webscripts.py": {
        "faster touch (passive tap listener)": ('native.send("tap"',),
        "the editor at the screen's width": (
            "window.__kiokuZoom = z;",
            'm.getAttribute("data-kioku-viewport")',
            'key === "maximum-scale"',
        ),
        "text size by screen": ("html { -webkit-text-size-adjust: 100%; }",),
    },
    "app/kioku/windows.py": {
        "one title bar in Preferences": ("class TitleBar(",),
        "Preferences as a list": (
            "def _fit_tabs(",
            "class TabStrip",
            "TAB_STRIP = ",
        ),
        "Preferences' pages wrapped when opened": (
            "def _scroll_pages(tabs",
            "if page.objectName() == SCROLL_PAGE:",
        ),
        "Settings' unseen widgets not fitted": (
            "def _fit_children(w: QWidget, avail: QRect)",
            "def _scroll_dialog(",
            "def _is_small_dialog(",
        ),
        "speed: one event filter": ("_manager = WindowManager(app)",),
        "iOS 26 title bars": (
            "BAR_HEIGHT = ",
            "BAR_PROPERTY = ",
            Inside("class TitleBar(", "def __init__("),
            Inside("class TitleBar(", "def paintEvent("),
            Inside("class TitleBar(", "def update_title("),
            Inside("class TitleBar(", "def add_action("),
            Inside("class TitleBar(", "def place("),
        ),
        "add-on windows in the iOS look": (
            "    def _adopt(self, w: QWidget, early: bool = False)",
            "class WindowManager(",
            "def _relayout_windows(",
        ),
        "add-on windows with names of their own": (  # (and _layout, as Settings has it)
            "    def _refill(self, w: QWidget)",
            "    def _recenter_cards(self)",
            "def _relayout_page(tabs: QTabWidget)",
            "def _back(w: QWidget)",
            "self._window = window",
        ),
        "fields over the keyboard": (
            "def keyboard_overlap(w: QWidget)",
            "keyboard_overlap(w)) + own[3]",
            "def _is_web_view(",
        ),
        "iOS 26 title bars (back button)": ('    close = QPushButton("‹ " + _back_label(), self)',),
        "iOS 26 alerts: their size": ("def _card_size(",),
        "iOS 26 alerts: placed": ("def _center(",),
        "iOS 26 alerts: the screen's room": ("def _available(",),
        "iOS 26 alerts: no square card behind": ("class PopupBorder(",),
        "iOS 26 alerts: messages fitted": ("def _fit_message_box(",),
        "iOS 26 alerts: margins": (
            "CARD_MARGIN = ",
            "OWN_MARGINS = ",
        ),
        "Filtered Deck rows": ("def _stack_grid(",),
        "Anki's windows as grouped lists": ("SCROLL_BODY = ",),
        "Fast Sidebar in Browse": ("browser.showSidebar(show)",),
        "the sidebar's width in Browse": (
            Inside("browser.resizeDocks(", "browser.centralWidget().setMinimumWidth(1)"),
        ),
        "the sidebar's button beside Back": ("bar.add_action(tr.browsing_sidebar(), toggle)",),
        "Settings reach the bottom of the screen": (
            "    def _layout(self, w: QWidget)",
            "def _safe_area(",
        ),
    },
    "app/kioku_platform/__init__.py": {
        "Slate status bar": ("def key_window(",),
    },
    "app/kioku_platform/audio.py": {
        "sound end check": (
            "self._timer.timeout.connect(self._poll)",
            "def seek_relative(self, secs",
            Inside("class AVFoundationPlayer(", "def play("),
            Inside("class AVFoundationPlayer(", "def toggle_pause("),
        ),
    },
    "app/kioku_platform/donebar.py": {
        "speed: one event filter": ("_filter: ",),
    },
    "app/kioku_platform/files.py": {
        "the iPhone's own text prompt, its share sheet": ("def _top_view_controller(",),
    },
    "app/kioku_platform/gamepad.py": {
        "controller": (
            "def _address(",
            "class _Pad",
            Inside("class _Pad", "def _changed("),
        ),
    },
    "app/kioku_platform/webview.py": {
        "battery icon, status bar": ("def prop(",),
        "speed: scripts without results": ("def evaluate(self, js",),
        "a page's scripts put in once": ("def set_user_scripts(self, scripts",),
        "two pages soon after each other": ("def load_url(self, url: str, headers",),
        "two pages soon after each other: the first is broken off": (
            "def webView_didFailNavigation_withError_(self, webview, navigation, error)",
            "def webView_didFailProvisionalNavigation_withError_(\n        self, webview, navigation, error\n",
        ),
        "pages drawn again when iOS ends their process": (
            "class KiokuNavigationDelegate(",
            "def webViewWebContentProcessDidTerminate_(",
        ),
        "status bar tap scrolls to the top": ("_views: ",),
        "pages behind the capsules": (
            "def same(",
            "def attach(self, widget",
            'current = prop(self.webview, "superview")',
            "def set_background(self, r: float",
        ),
        "windows open fast": (
            "        config = WKWebViewConfiguration.alloc().init()\n",
            "WKWebView.alloc().initWithFrame_configuration_(",
            "        self.webview = webview\n",
            "    def close(self) -> None:\n        self.detach()",
            "from rubicon.objc.runtime import load_library, objc_id, send_message",
            "    SEL,\n",
            "        _views[webview.ptr.value] = self\n",
        ),
    },
    "app_packages/aqt/__init__.py": {
        "the kit's start once Anki's backend is up": ("def setupLangAndBackend(",),
        "page sizes in Qt's": ("class AnkiApp(",),
        "Qt at the interface size, like the pages": ('os.environ["QT_SCALE_FACTOR"] = str(pm.uiScale())',),
        "Edit Previous Card": (
            '"EditCurrent": [editcurrent.EditCurrent, None],',
            '"NewEditCurrent": [editcurrent.NewEditCurrent, None],',
            "def getInstance(self, name: str)",
        ),
    },
    "app_packages/aqt/addons.py": {
        "speed: add-ons keep their bytecode; Remaining Time and the heat map, built in": (
            "def loadAddons(",
            "for addon in self.all_addon_meta():",
        ),
        "Remaining Time, built in": ("def writeAddonMeta(",),
        "iOS Add-ons list": (
            "gui_hooks.addons_dialog_will_show(self)",
            Inside("class AddonsDialog(", "def redrawAddons("),
            Inside("class AddonsDialog(", "def onToggleEnabled("),
            Inside("class AddonsDialog(", "def onConfig("),
            Inside("class AddonsDialog(", "def onViewPage("),
            Inside("class AddonsDialog(", "def onViewFiles("),
            Inside("class AddonsDialog(", "def onDelete("),
            Inside("class AddonsDialog(", "def should_grey("),
            Inside("class AddonsDialog(", "def compatible_string("),
        ),
        "add-on config form": (
            "class ConfigEditor(QDialog)",
            Inside("class ConfigEditor(", "def __init__("),
            Inside("class ConfigEditor(", "def updateText("),
            Inside("class ConfigEditor(", "def accept("),
        ),
    },
    "app_packages/aqt/ankihub.py": {
        "rounded cards: the AnkiHub sign-in": ("diag = QDialog(mw)",),
    },
    "app_packages/aqt/browser/browser.py": {
        "no full screen: its row in Browse's View": (
            "qconnect(f.actionFullScreen.triggered",
            "gui_hooks.browser_menus_did_init(self)",
        ),
        "typing in Browse": ("self.form.fieldsArea,",),
        "iOS look for Anki's Browse window": ("class Browser(",),
        "Browse opens without the keyboard": (
            "def setupSearch(",
            "def reopen(",
            "self.form.searchEdit.setFocus()",
            "def delete_selected_notes(self)",
            "if focus != self.form.tableView:",
        ),
        "Browse opens before its cards are found": (
            "self.table.search(",
            "self.table.select_single_card(card.id)",
            "self._closeEventHasCleanedUp = False",
            "self._lastSearchTxt = search",
            "    def on_all_or_selected_rows_changed(self)",
            "    def on_current_row_changed(self)",
            "    def onNote(self)",
            "self._switch = ",
            "self.table.toggle_state(checked, self._lastSearchTxt)",
        ),
        "choosing cards in Browse": (
            "self.current_card = self.table.get_current_card()",
            "    def suspend_selected_cards(self, checked: bool)",
            "    def toggle_mark_of_selected_notes(self, checked: bool)",
            "    def set_flag_of_selected_cards(self, flag: int)",
            "self.form.actionToggle_Suspend.setEnabled(has_selection)",
            "self.form.menuFlag.setEnabled(has_selection)",
        ),
        "Undo in Browse's messages": (
            " suspend_cards(parent=self, card_ids=cids)",
            " unsuspend_cards(parent=self.mw, card_ids=cids)",
            " bury_cards(parent=self, card_ids=cids)",
            " unbury_cards(parent=self.mw, card_ids=cids)",
            " remove_notes(parent=self, note_ids=nids)",
        ),
        "Browse as a list": ("    def updateTitle(self)",),
        "Fast Sidebar in Browse": (
            "    def setupSidebar(self)",
            "    def showSidebar(self, show: bool = True)",
            "    def onSidebarVisibilityChange(self, visible)",
            "self.form.verticalLayout_3.setContentsMargins(margins)",
        ),
        "Card on Top in Browse": (
            "    def set_layout(self, mode",
            "    def resizeEvent(self",
            "    def _closeWindow(self)",
            "self.singleCard = ",
            "self.form.splitter.widget(1)",
            'saveSplitter(self.form.splitter, "editor3")',
            "gui_hooks.browser_did_change_row(self)",
        ),
    },
    "app_packages/aqt/browser/card_info.py": {
        "iOS look for Anki's Card Info window": ("class CardInfoDialog(",),
    },
    "app_packages/aqt/browser/layout.py": {
        "Card on Top in Browse": ("class QSplitterHandleEventFilter(QObject)",),
    },
    "app_packages/aqt/browser/previewer.py": {
        "iOS look for Anki's Preview window": ("class BrowserPreviewer(",),
        "one low row under the card preview": (
            "self.vbox = QVBoxLayout()",
            "self.bbox = QDialogButtonBox()",
            "self._replay = self.bbox.addButton(",
            "self.bbox.addButton(both_sides_button,",
            "self._prev = self.bbox.addButton(",
            "self._next = self.bbox.addButton(",
        ),
    },
    "app_packages/aqt/browser/sidebar/item.py": {
        "Fast Sidebar in Browse": (
            Inside("class SidebarItem:", "self._parent_item: "),
            Inside("class SidebarItem:", "self._row_in_parent: "),
            Inside("class SidebarItem:", "self.children: "),
            Inside("class SidebarItem:", "self.search_node = "),
            Inside("class SidebarItem:", "self.on_expanded = "),
            Inside("class SidebarItem:", "        name_prefix: "),
            Inside("class SidebarItem:", "    def has_same_id("),
            Inside("class SidebarItem:", "    def add_simple("),
            Inside("class SidebarItemType(Enum)", "TAG_ROOT = "),
            Inside("class SidebarItemType(Enum)", "TAG_NONE = "),
            Inside("class SidebarItemType(Enum)", "DECK_ROOT = "),
            Inside("class SidebarItemType(Enum)", "DECK_CURRENT = "),
        ),
    },
    "app_packages/aqt/browser/sidebar/model.py": {
        "Fast Sidebar in Browse": (
            Inside("class SidebarModel(QAbstractItemModel)", "    def _cache_rows(self, node: SidebarItem)"),
            Inside("class SidebarModel(QAbstractItemModel)", "    def item_for_index("),
            Inside("class SidebarModel(QAbstractItemModel)", "    def index_for_item("),
        ),
    },
    "app_packages/aqt/browser/sidebar/searchbar.py": {
        "Fast Sidebar in Browse": (Inside("class SidebarSearchBar(QLineEdit)", "self.timer = "),),
    },
    "app_packages/aqt/browser/sidebar/toolbar.py": {
        "Fast Sidebar in Browse": (Inside("class SidebarTool(Enum)", "SEARCH = auto()"),),
    },
    "app_packages/aqt/browser/sidebar/tree.py": {
        "Browse's sidebar scrolls sideways": (
            Inside("class SidebarTreeView(QTreeView)", "def _on_expansion("),
            Inside("class SidebarTreeView(QTreeView)", "def _on_collapse("),
            Inside("class SidebarTreeView(QTreeView)", "def search_for("),
        ),
        "Fast Sidebar in Browse": (
            Inside("class SidebarTreeView(QTreeView)", "QueryOp(\n"),
            Inside("class SidebarTreeView(QTreeView)", "    def refresh("),
            Inside("class SidebarTreeView(QTreeView)", "    def restore_current("),
            Inside("class SidebarTreeView(QTreeView)", "    def cleanup("),
            Inside("class SidebarTreeView(QTreeView)", "    def _root_tree("),
            Inside("class SidebarTreeView(QTreeView)", "    def _section_root("),
            Inside("class SidebarTreeView(QTreeView)", "    def _tag_tree("),
            Inside("class SidebarTreeView(QTreeView)", "    def _deck_tree("),
            Inside("class SidebarTreeView(QTreeView)", "    def _on_search("),
            Inside("class SidebarTreeView(QTreeView)", "    def _on_rename("),
            Inside("class SidebarTreeView(QTreeView)", "    def _on_selection_changed("),
            Inside("class SidebarTreeView(QTreeView)", "    def show_context_menu("),
            Inside("class SidebarTreeView(QTreeView)", "    @tool.setter\n    def tool(self, tool: SidebarTool)"),
            Inside("class SidebarTreeView(QTreeView)", "self.current_search = text"),
            Inside("class SidebarTreeView(QTreeView)", "self.edit("),
        ),
    },
    "app_packages/aqt/browser/table/__init__.py": {
        "Browse: the rows' type": ("self.font_size: int = font_size if font_size > 0 else 12",),
    },
    "app_packages/aqt/browser/table/model.py": {
        "Browse opens before its cards are found": (
            "context.ids = self._state.find_items(",
            "self.columns[self._state.sort_column]",
            "if context.order is True:",
            "if context.ids is None:",
            "context.addon_metadata = {}",
            "gui_hooks.browser_will_search(context)",
            "self._state = self._state.toggle_state()",
            "    def search(self, context: SearchContext)",
            "    def toggle_state(self, context: SearchContext)",
        ),
        "choosing cards in Browse": ("self._items = context.ids",),
        "columns in Browse": (
            "    def _fetch_row_from_backend(self, item",
            "self._fetch_row_from_backend(item)",
            "self._block_updates = ",
            "self._state.sort_column",
            "def get_row(",
            "def active_column_index(",
            "def mark_cache_stale(",
        ),
    },
    "app_packages/aqt/browser/table/state.py": {
        "Browse opens before its cards are found": (
            Inside("class CardState(ItemState)", "def find_items("),
            Inside("class NoteState(ItemState)", "def find_items("),
            Inside("class CardState(ItemState)", "self._active_columns = "),
            Inside("class NoteState(ItemState)", "self._active_columns = "),
        ),
        "columns in Browse": (
            "def column_label(",
            "active_columns",
            "sort_backwards",
        ),
    },
    "app_packages/aqt/browser/table/table.py": {
        "Browse as a list": (
            "def is_notes_mode(",
            "def _save_header(",
            "def _reverse(",
            "def _set_sort_indicator(",
            "def len_selection(",
            "def get_selected_card_ids(",
        ),
        "Browse opens before its cards are found": (
            "    def search(self, txt: str)",
            "    def toggle_state(self, is_notes_mode: bool, last_search: str)",
            "    def select_single_card(",
            "    def select_all(self)",
            "    def invert_selection(self)",
            "    def clear_selection(self)",
            "self._state = self._model.toggle_state(",
        ),
        "choosing cards in Browse": (
            "    def _qualify_selected_rows(self, rows",
            "rows = self._qualify_selected_rows(rows, current)",
            "return self._len_selection",
        ),
        "columns in Browse": (
            "def _on_column_toggled(",
            "def _save_selection(",
            "def _restore_selection(",
            "def _intersected_selection(",
            "def _restore_header(",
            "def _move_current_to_row(",
        ),
    },
    "app_packages/aqt/clayout.py": {
        "iOS look for Anki's Card Types window": ("class CardLayout(",),
        "one low row under Card Types": (
            "self.topArea = QWidget()",
            "self.mainArea = QSplitter()",
            "self.buttons = QHBoxLayout()",
            "self.add_field_button = QPushButton(",
        ),
    },
    "app_packages/aqt/customstudy.py": {
        "iOS look for Anki's Custom Study window": ("class CustomStudy(",),
    },
    "app_packages/aqt/deckbrowser.py": {
        "AnkiMobile deck list": ("class=decktd",),
        "RWKV amount in the deck list": ('class="review-limit"',),
        "deck list bar drawn again": ("def _drawButtons(",),
        "deck list drawn again": (
            "def __renderPage(",
            "_render_data: ",
        ),
        "deck list counts after drawing": ("self.mw.reviewer.run_deck_count_refresh(",),
        "deck list look": (Inside("class DeckBrowser:", "def refresh("),),
        "one error, one box": ("if self._refresh_needed:\n            self.refresh()",),
        "today's cards under the decks": ('id="studiedToday"',),
        "Search Decks, Due Only and the list where it was": (
            "<tr class='%s' id='%d' onclick=",
            'klass = "deck current"',
            'klass = "zero-count"',
            'f"deck-{node.deck_id}-new-count"',
            'f"deck-{node.deck_id}-learn-count"',
            'f"deck-{node.deck_id}-review-count"',
        ),
        "a new deck with Due Only on": ("if op := add_deck_dialog(",),
        "Fast Deck Pages": (
            Inside("class DeckBrowser:", "def show(self)"),
            Inside("class DeckBrowser:", "def _renderPage(self, reuse: bool = False)"),
            Inside("class DeckBrowser:", "def get_data(col: Collection)"),
            Inside("class DeckBrowser:", "def set_current_deck(self"),
            Inside("class DeckBrowser:", "def _collapse(self"),
            Inside("class DeckBrowser:", "def _render_rwkv_deck_counts(self)"),
            Inside("class DeckBrowser:", "_rwkv_pending_deck_ids: "),
            Inside("class DeckBrowser:", "_rwkv_unavailable_deck_ids: "),
        ),
    },
    "app_packages/aqt/deckchooser.py": {
        "Add window: deck chooser": ("def _update_button_label(",),
    },
    "app_packages/aqt/editcurrent.py": {
        "Edit Previous Card": (
            "self.editor.card = card\n            self.editor.set_note(card.note())",
            "self.editor.set_note(self.mw.reviewer.card.note(), focusTo=0)",
        ),
    },
    "app_packages/aqt/editcurrent_legacy.py": {
        "Edit Previous Card": (
            "self.editor.card = card\n            self.editor.set_note(card.note())",
            "self.editor.set_note(self.mw.reviewer.card.note(), focusTo=0)",
        ),
    },
    "app_packages/aqt/editor.py": {
        "‹ and › in the editor": ("gui_hooks.editor_did_init_buttons(righttopbtns, self)",),
        "Edit Previous Card": ("self.editorMode = editor_mode", Inside("class NewEditor:", "    def set_note(")),
    },
    "app_packages/aqt/editor_legacy.py": {
        "Edit Previous Card": (
            Inside("class EditorMode(", "EDIT_CURRENT = "),
            "self.editorMode = editor_mode",
            Inside("class Editor:", "    def set_note("),
        ),
        "a lighter start: bs4 waits for the editor": ("\nfrom bs4 import BeautifulSoup\n",),
        "an editor's page made ahead": ("self.web.eval(f\"setupEditor('{mode}', true)\")",),
        "untouched notes not saved": (
            Inside("    def _save_current_note(self) -> None:\n", "update_note(parent=self.widget, note=self.note)"),
            Inside("    def _check_and_update_duplicate_display_async(self) -> None:\n", "note.fields_check()"),
            "note_fields_status = self.note.fields_check()",
        ),
        "an open editor drawn again when iOS ends its process": (
            Inside("class Editor:", "gui_hooks.editor_did_init(self)"),
            Inside("class Editor:", "    def loadNoteKeepingFocus(self) -> None:"),
        ),
    },
    "app_packages/aqt/errors.py": {
        "iOS 26 alerts: Anki's error window": ("QMessageBox(parent=parent)",),
        "a lighter start: markdown waits": ("\nfrom markdown import markdown\n",),
    },
    "app_packages/aqt/fields.py": {
        "iOS look for Anki's Fields window": ("class FieldDialog(",),
    },
    "app_packages/aqt/flags.py": {
        "a held card's menu": (Inside("class FlagManager:", "def all(self)"),),
    },
    "app_packages/aqt/forms/__init__.py": {
        "a lighter start: a window's layout comes with it": ("\nfrom . import (\n",),
    },
    "app_packages/aqt/main.py": {
        "no full screen: its row in ☰ › View": (
            "qconnect(m.actionFullScreen.triggered",
            "self.fullscreen = False",
            "def show_menubar(",
        ),
        "Undo for a moment: gone when something else can be undone": ("gui_hooks.undo_state_did_change(info)",),
        "backup savings": ("def on_periodic_backup_timer(",),
        "backups in Settings: one made now, one restored": (
            "def on_create_backup_now(",
            Inside("def onOpenBackup(", "if not askUser("),
            Inside("def onOpenBackup(", "getFile("),
            Inside("def onOpenBackup(", "cb=do_open,"),
        ),
        "deck list refresh held while away": ("def onRefreshTimer(",),
        "Slate colour from the start": ("def setupMainWindow(",),
        "one sync when back": ("gui_hooks.sync_will_start()",),
        "sync when leaving and coming back": (
            "def on_sync_button_clicked(",
            "def can_auto_sync(",
            "def _sync_collection_and_media(",
            "def _refresh_after_sync(",
            "_background_op_count = ",
        ),
        "the sync at the start asks first": (
            "    def maybe_auto_sync_on_open_close(\n        self,\n        after_sync: Callable[[bool], None],",
            "        gui_hooks.profile_did_open()\n\n        self.maybe_auto_sync_on_open_close(",
            "after_sync(False)",
        ),
        "Undo: what Anki is still saving": (
            "gui_hooks.backend_will_block()",
            "gui_hooks.backend_did_block()",
        ),
        "Undo capsule": (
            "def update_undo_actions(self)",
            "def undo(self)",
            "def undo_actions_info(",
        ),
        "quick theme changes": ("def set_theme(",),
        "quiet memory clean-up": (
            "def garbage_collect_now(",
            "def deferred_delete_and_garbage_collect(",
            "gcWindow = ",
        ),
        "a card left open overnight": (
            Inside("def _check_day_rollover(self) -> None:", "if self._last_day_cutoff != current_cutoff:"),
            Inside(
                "def _check_day_rollover(self) -> None:",
                "RefreshNeeded.QUEUES\n                self.reviewer.refresh_if_needed()",
            ),
        ),
        "a flag set while a review opens": (
            "gui_hooks.operation_did_execute.append(self.on_operation_did_execute)",
            "gui_hooks.focus_did_change.append(self.on_focus_did_change)",
        ),
        "Show Answer without the engine": (
            "text = self.col.media.escape_media_filenames(text)",
            "if self.col.get_config_bool(Config.Bool.HIDE_AUDIO_PLAY_BUTTONS):",
        ),
        "a lighter start: loaded code isn't walked": (
            Inside("class AnkiQt(", "def disable_automatic_garbage_collection("),
        ),
        "no dimming behind the progress window": ("    def fade_out_webview(self)",),
        "leaving a review": ("def _reviewCleanup(",),
        "opening on the last deck": ("def moveToState(",),
        "the opening screen: the profile chooser": (
            Inside("def showProfileManager(", 'self.moveToState("profileManager")'),
        ),
        "a sync over a review that has just opened: its deck, then its card": (
            "gui_hooks.sync_did_finish()",
            "def finish_sync() -> None:\n                after_sync()\n",
        ),
        "decks and add-ons from the share sheet": ("def onAppMsg(",),
        "a held card's menu, Edit Previous Card": ("def onEditCurrent(",),
        "Fast Deck Pages": ("def _selectedDeck(self)",),
        "windows open fast": ("self.toolbarWeb = TopWebView(self)",),
        "RWKV's page": ("rwkv_state_progress = pyqtSignal(str, int, int)",),
    },
    "app_packages/aqt/mediasrv.py": {
        "two pages soon after each other: a name for each": (
            'if path == "legacyPageData":\n        return legacy_page_data',
        ),
        "a finished deck's page that is left: the review stays": (
            "def congrats_info() -> bytes:\n"
            "    if not aqt.mw.col.sched._is_finished():\n"
            '        aqt.mw.taskman.run_on_main(lambda: aqt.mw.moveToState("overview"))\n'
            '    return raw_backend_request("congrats_info")()\n',
        ),
        "a lighter start: asyncio waits": ("\nimport asyncio\n",),
        "the cursor stays when an editor saves": ("handler = active_window_or_main()",),
        "an editor's page made ahead": (
            "class LegacyPage:\n    html: str\n    context: PageContext",
            "def get_page(self, id: int)",
            "def clear_page_html(",
        ),
        "Fast Deck Pages": ("def set_page_html(",),
        "windows' texts sent once": ('    "i18n_resources",',),
        "windows' texts sent once; a finished deck's page that is left": ("if handler := post_handlers.get(path):",),
        "fabric only when it is used": ("def _builtin_data(path: str) -> bytes:",),
        "Statistics and Deck Options fade in": ('path = "sveltekit/index.html"',),
    },
    "app_packages/aqt/models.py": {
        "iOS look for Anki's Note Types window": ("class Models(",),
    },
    "app_packages/aqt/notetypechooser.py": {
        "Add window: note type chooser": ("def _update_button_label(",),
    },
    "app_packages/aqt/operations/__init__.py": {
        "untouched notes not saved": ("aqt.gui_hooks.operation_did_execute(changes, initiator)",),
        "Fast Sidebar in Browse": (Inside("class CollectionOp(", "        self._op = op"),),
        "Undo in Browse's messages": (Inside("class CollectionOp(", "self._success(result)"),),
    },
    "app_packages/aqt/operations/deck.py": {
        "dragging a deck": ("def reparent_decks(",),
        "Fast Sidebar in Browse": ("def set_deck_collapsed(",),
    },
    "app_packages/aqt/operations/note.py": {
        "Undo in Browse's messages": (  # (all that Delete does at its end, which the kit's message is in place of)
            Inside("def remove_notes(", ").success(lambda out: tooltip(tr.browsing_cards_deleted(count=out.count)))"),
        ),
    },
    "app_packages/aqt/operations/scheduling.py": {
        "rounded cards: Reposition, Reset": ("dialog = QDialog(parent)",),
    },
    "app_packages/aqt/operations/tag.py": {
        "Fast Sidebar in Browse": ("def set_tag_collapsed(",),
    },
    "app_packages/aqt/overview.py": {
        "swipe back from the overview": ("class Overview:",),
        "overview drawn again": (
            "def _renderBottom(",
            "def _renderPage(",
        ),
        "congrats page in the iOS look": ('self.web.load_sveltekit_page("congrats")',),
        "a deck's cards at a start, and those of a finished deck's Next": ('if url == "study":',),
        "overview capsules: Anki's links": ("def _make_bottom_links(self)",),
        "one error, one box": ("if self._refresh_needed:\n            self.refresh()",),
        "Fast Deck Pages": (
            Inside("class Overview:", "def show(self)"),
            Inside("class Overview:", "def refresh(self)"),
            Inside("class Overview:", "def get_counts(col: Collection)"),
            Inside("class Overview:", "def _table(self)"),
            Inside("class Overview:", "_rwkv_count_generation = "),
            Inside("class Overview:", "_rwkv_counts_pending = "),
        ),
        "the first review after a start": ('id="study",',),
    },
    "app_packages/aqt/preferences.py": {
        "Experiments' web page made when opened": (
            "self._setup_webview()",
            'self.web.load_sveltekit_page("preferences")',
            "self.web.cleanup()",
        ),
        "Timebox in Answer Bar": ("form.timeLimit.setValue(",),
        "Undo for Anki's own settings": (
            "set_preferences(parent=self, preferences=self.prefs)",
            "def setup_collection(self) -> None:",
            "self.prefs = self.mw.col.get_preferences()",
            "def current_lang_index(self)",
            "group = self.form.preferences_answer_keys",
        ),
    },
    "app_packages/aqt/profiles.py": {
        "Text Size, and the opening screen": ("def setupMeta(",),
        "a sync nobody tapped: whether there is anything to sync": (
            Inside("def sync_auth(self)", "io_timeout_secs="),
            "def set_current_sync_url(self, url: str | None)",
        ),
        "the kit's settings stored at once": (
            "update profiles set data = ? where name = ? collate nocase",
            "def _pickle(self, obj",
            "    def save(self) -> None:",
        ),
        "Undo for Anki's own settings": (
            "def set_update_check(",
            "def set_check_for_addon_updates(",
            "def set_custom_sync_url(",
            "def set_answer_key(",
            "def set_periodic_sync_media_minutes(",
            "def setLang(",
        ),
        "an editor's page made ahead": ("def editor_key(self, mode: EditorMode)",),
    },
    "app_packages/aqt/progress.py": {
        "iOS 26 alerts: the sync window": ("class ProgressDialog(QDialog)",),
        "the sync's box after the opening screen": (
            "def _showWin(self)",
            "self._levels",
            "        parent: QWidget | None = None,\n        immediate: bool = False,\n        title: str",
        ),
        "capsule messages": (Inside("class ProgressManager:", "def timer("),),
        "answers saved without a window made first, no dimming behind the progress window": (
            "self._win = ProgressDialog(parent)",
        ),
        "answers saved without a window made first": ("def _closeWin(self)",),
        "an operation's timers freed when it is over": (
            Inside("self._busy_cursor_timer = None", "self._show_timer = None"),
        ),
    },
    "app_packages/aqt/reviewer.py": {
        "answer bar": (
            "def _bottomHTML(",
            "class ReviewerBottomBar",
        ),
        "answer bar timer": ("def _showAnswerButton(",),
        "a sync over a review that has just opened: its card": ("def refresh_if_needed(self) -> None:",),
        "answer bar settings on each answer": ("def _showEaseButtons(",),
        "due counts in the top bar": (
            "def _remaining(self) -> str:",
            "<span class=new-count>{counts[0]}</span>",
            "def _finish_rwkv_remaining_count_refresh(",
        ),
        "RWKV's count in the answer bar while the answer is up": (
            'if self.state != "question":\n            return\n\n        queued = counts',
        ),
        "card text size (Aa)": ('<div id="qa"',),
        "text size in the ⋯ menu": ("reviewer_will_show_context_menu",),
        "a pinched card keeps its size where it is only drawn again": (
            'return f"{kind}:{self._qa_update_id}:{self.card.id}"',
            'f"_showQuestion({json.dumps(q)}, {json.dumps(a)}, "',
        ),
        "review gestures": ("def _linkHandler(",),
        "Tools overlay": (
            "def _contextMenu(",
            "def _addMenuItems(",
        ),
        "review drawn again": (
            "def _initWeb(",
            "def _showQuestion(",
            "def _render_answer(",
        ),
        "speed: Show Answer without asking the page": (
            '"getTypedAnswer();"',
            "def _getTypedAnswer(",
        ),
        "deck list counts after drawing": ("def run_deck_count_refresh(self, refresh",),
        "Auto Advance as a switch in ⋯": (
            "self.auto_advance_enabled",
            "tr.actions_auto_advance()",
        ),
        "review pace in kioku.log": ("def _answerCard(",),
        "review limit count in the background": (
            "def _review_limit_label(",
            "import rwkv_review_potential_label",
            "self._review_card_generation = ",
            "queued.rwkv_waiting_review_count",
        ),
        "the next card's pictures": (
            "aqt.rwkv_scheduler.reviewer_queue_order_refresh_required(self)",
            "aqt.rwkv_scheduler.reviewer_queue_order_refresh_before_next_card(self)",
        ),
        "the answer bar changes with the card": (
            "def _render_answer(self)",
            "def _on_question_rendered(self",
            "def _on_answer_rendered(self",
            "def _scheduling_states_are_populated(",
            "self._qa_transition_active = True",
            "self._qa_update_id += 1",
            'eval_js(f"setReviewerTransitionActive({json.dumps(active)});")',
            'f"_showQuestion({json.dumps(q)}, ',
            'f"_showAnswer({json.dumps(a)}, null, ',
        ),
        "answer buttons with the answer only when RWKV's intervals are final": (
            "aqt.rwkv_scheduler.update_reviewer_scheduling_states(",
        ),
        "nothing between a grade and the next card": (
            Inside("self._show_answer_timer = self.mw.progress.timer(", "self._on_show_answer_timeout,\n"),
            Inside("self._show_question_timer = self.mw.progress.timer(", "self._on_show_question_timeout,\n"),
            "def _redraw_current_card(self) -> None:",
            'self.state = "transition"\n        self._begin_qa_transition()\n        answer_card(',
            "def _after_answering(self, ease",
            "self._cancel_qa_transition()\n            self._answer_rendered = False",
            Inside("def nextCard(self) -> None:", "self._advance_card_generation()"),
        ),
        "a buried card doesn't work on": (
            "def _card_scheduling_state(card: Card)",
            "current_card_invalidated = self._current_card_was_deleted()",
        ),
        "a flag set while a review opens": (
            "elif self._refresh_needed is RefreshNeeded.FLAG:\n            self.card.load()",
        ),
        "a card suspended in Browse doesn't stay in the review": (
            "elif changes.card:\n                self._refresh_needed = RefreshNeeded.FLAG",
        ),
        "a card left open overnight": ('"_rwkv_undo_restored_card_active",',),
        "Show Answer without the engine": ("a = self.mw.col.media.escape_media_filenames(c.answer())",),
        "leaving a review, Undo outside one": (
            "def _set_qa_interaction_enabled(self",
            "def _set_bottom_transition_active(self",
            "def begin_undo(self",
            "def finish_undo(self",
        ),
        "a held card's menu": (
            "def bury_current_card(",
            "def suspend_current_card(",
            "def on_card_info(",
        ),
        "a held card's menu, taps and swipes": (
            "def set_flag_on_current_card(self, desired_flag",
            "def toggle_mark_on_current_note(",
            "def replayAudio(",
        ),
        "Edit Previous Card": (
            "def lastCard(self)",
            Inside("def op_executed(", "focused: bool\n    ) -> bool:\n        if handler is not self:"),
        ),
        "Timebox in Answer Bar": ('timebox_limit=self.mw.col.conf["timeLim"]',),
        "the answer bar opens with its button": (
            "def nextCard(self) -> None:",
            "def _initWeb(self) -> None:",
            "self._reps = None",
            "if self._reps is None:",
            'self.bottom.web.eval("showQuestion(%s,%d);" % (json.dumps(middle), maxTime))',
            '"setTimeboxProgress(%d, %d, %d);"',
        ),
        "the first review after a start": ('js=[\n                "js/reviewer.js",\n            ],',),
    },
    "app_packages/aqt/rwkv/cache_metadata.py": {
        "RWKV saved state across installs": (
            "def _rwkv_collection_cache_key(",
            "def _rwkv_state_cache_metadata_compatible(",
        ),
    },
    "app_packages/aqt/rwkv/constants.py": {
        "RWKV's graphs": ('"rwkv_calibration_recompute"',),
    },
    "app_packages/aqt/rwkv/runtime_state.py": {
        "answer buttons with the answer only when RWKV's intervals are final": ("_reviewer_backend: ",),
    },
    "app_packages/aqt/rwkv/scheduling_states.py": {
        "answer buttons with the answer only when RWKV's intervals are final": ("def _current_reviewer_prediction(",),
    },
    "app_packages/aqt/rwkv_metrics.py": {
        "RWKV's graphs": (
            "from retrievability_cache.search_stats_rwkv_review_retrievability",
            "source = 'rwkv_review'",
        ),
    },
    "app_packages/aqt/rwkv_review_potential.py": {
        "review limit count in the background": ("def rwkv_review_potential_label(",),
    },
    "app_packages/aqt/rwkv_status.py": {
        "RWKV's page": ("def state_files(",),
    },
    "app_packages/aqt/sound.py": {
        "review drawn again (no sound twice)": (
            Inside("class AVPlayer:", "def play_tags("),
            "av_player = AVPlayer()",
        ),
    },
    "app_packages/aqt/stats.py": {
        "iOS look for Anki's Statistics window": ("class NewDeckStats(",),
    },
    "app_packages/aqt/studydeck.py": {
        "iOS look for Anki's Study Deck window": ("class StudyDeck(",),
    },
    "app_packages/aqt/mediasync.py": {
        "a sync nobody tapped: the media sync, quietly": (
            "def start(self, is_periodic_sync: bool = False)",
            "def is_syncing(self)",
        ),
    },
    "app_packages/aqt/sync.py": {
        "a message of AnkiWeb's that the sync on leaving got": ("if out.server_message:",),
        "a sync nobody tapped: no warning without a connection": (
            "def handle_sync_error(mw: aqt.main.AnkiQt, err: Exception)",
            Inside("def sync_collection(", "handle_sync_error(mw, err)"),
            Inside("def _run_full_sync(", "gui_hooks.collection_will_temporarily_close(col)"),
        ),
        "rounded cards: the AnkiWeb sign-in": ("diag = QDialog(mw)",),
    },
    "app_packages/aqt/taskman.py": {
        "review limit count in the background": ("def run_in_background(",),
        "whether the collection is in use": (Inside("def run_in_background(", "            if uses_collection\n"),),
        "untouched notes not saved": ("self._collection_executor = ThreadPoolExecutor(max_workers=1)",),
    },
    "app_packages/aqt/theme.py": {
        "quick theme changes": (
            "def apply_style(",
            "def _apply_style(",
            "_default_style: ",
            "_current_widget_style: ",
        ),
    },
    "app_packages/aqt/toolbar.py": {
        "Slate, top bar": ("class ToolbarWebView",),
        "Slate": ("def update_background_image(",),
        "top bar ☰": ("top_toolbar_will_set_left_tray_content",),
        "battery icon": ("top_toolbar_will_set_right_tray_content",),
        "RWKV drop-down": ("top_toolbar_did_init_links",),
        "Sync in the top bar": (
            "def set_sync_status(",
            "def set_sync_active(",
        ),
        "top bar drawn again": (Inside("class Toolbar:", "def draw("),),
        "deck list and overview bar held closed": ("    def animate_height(self, height: int)",),
        "deck list and overview bar not drawn again": ("class BottomBar(Toolbar)",),
        "top bar": (
            Inside("class Toolbar:", "def redraw("),
            "class TopWebView(",
        ),
        "bottom bar": ("class BottomWebView(",),
        "Sync's colour asked for once": (Inside("class Toolbar:", "def update_sync_status("),),
        "a theme sent to each page once": (Inside("class TopWebView(", "def on_theme_did_change("),),
        "a rotation without questions to the card": (Inside("class TopWebView(", "def resizeEvent("),),
        "leaving a review": (
            Inside("class TopWebView(", "def hide(self)"),
            Inside("class TopWebView(", "def show(self)"),
        ),
        "the answer bar's height, once": (Inside("class BottomWebView(", "self.mw.progress.single_shot("),),
    },
    "app_packages/aqt/undo.py": {
        "Undo for a moment: only the answer it names": ("tr.undo_undo_action(val=status.undo)",),
    },
    "app_packages/aqt/utils.py": {
        "iOS 26 alerts: messages": ("class MessageBox(QMessageBox)",),
        "iOS 26 alerts: questions": ("class ButtonedDialog(QMessageBox)",),
        "iOS 26 alerts: name prompts": ("class GetTextDialog(QDialog)",),
        "capsule messages": (
            "def closeTooltip(",
            "_tooltipTimer: ",
            "_tooltipLabel: ",
        ),
        "the iPhone's own text prompt": (Inside("class GetTextDialog(", "self.l = edit"),),
        "a sync over a review that has just opened: no window over it": ("def current_window()",),
    },
    "app_packages/aqt/webview.py": {
        "two pages soon after each other: which one is ready": ('pycmd("domDone");',),
        "two pages soon after each other: a name for each": ("_anki/legacyPageData?id={webview_id}",),
        "deck list and overview bar held closed": ("    def _onHeight(self, qvar",),
        "congrats page in the iOS look": ("gui_hooks.webview_did_inject_style_into_page(self)",),
        "pages after the congrats page": ("self._uses_dynamic_styling = True",),
        "page sizes in Qt's": ("def evalWithCallback(",),
        "Slate, top bar": (
            "def stdHtml(",
            "def on_theme_did_change(",
        ),
        "speed: bottom bar measured once": ("def adjustHeightToFit(",),
        "one script per page and step": ("while self._pendingActions and self._domDone:",),
        "operations told only to the pages that listen": (
            "def on_operation_did_execute(",
            'BOTTOM_TOOLBAR = "bottom toolbar"',
        ),
        "a theme sent to each page once": (
            Inside("class AnkiWebView(", "def on_theme_did_change("),
            "self._domDone = True",
        ),
        "leaving a review": ('self.evalWithCallback("document.documentElement.offsetHeight"',),
        "an editor's page made ahead": ("self._pendingActions.append((name, args))",),
        "Fast Deck Pages": (
            "def setHtml(",
            "def load_url(",
            "self._domDone = ",
        ),
        "speed: nothing drawn under the pages": ("def _evalWithCallback(",),
        "windows open fast": (
            Inside("class AnkiWebPage(", "        kind: AnkiWebViewKind = AnkiWebViewKind.DEFAULT,"),
        ),
        "an open editor drawn again when iOS ends its process": (
            Inside("class AnkiWebView(", "self._pendingActions.append((name, args))"),
            Inside("class AnkiWebView(", 'if cmd == "domDone":\n            self._domDone = True'),
        ),
        "the answer bar's height, once": ("self._domDone = False",),
    },
    "app_packages/_aqt/data/web/js/editor.js": {
        "an editor's page made ahead": (
            "async function saveNow()",
            "function setNotetypeMeta(",
            'registerPackage("anki/ui"',
            "bridgeCommand(`key:${index2}:${getNoteId()}:",
            'registerPackage("anki/RichTextInput"',
        ),
    },
    "app_packages/_aqt/data/web/js/reviewer-bottom.js": {
        "answer bar": (
            "function showQuestion",
            "function showAnswer",
        ),
        "answer bar counts": ("function setRemainingCounts",),
        "answer bar timebox": ("function updateTimeboxProgress",),
        "answer bar timer": (
            "intervalId",
            "reviewerTransitionActive",
            "function updateTime(",
        ),
        "a tap before the card is up does nothing": ("function setReviewerTransitionActive(",),
        "the answer bar opens with its button": ("timerStopped=!1",),
    },
    "app_packages/_aqt/data/web/js/reviewer.js": {
        "review gestures": ("function _showQuestion", 'qa.toggleAttribute("inert", !enabled)'),
        "the bar after a card with pictures": ('bridgeCommand("updateToolbar")',),
        "fabric only when it is used": ("var import_fabric6 = __toESM(require_fabric(), 1);",),
    },
    "app_packages/_aqt/data/web/sveltekit/index.html": {
        "Statistics and Deck Options fade in": ('<div style="display: contents">',),
    },
    "app_packages/_aqt/forms/browser_qt6.py": {
        "iOS look for Anki's Browse window": (
            "self.searchEdit = ",
            "self.tableView = ",
        ),
        "Card on Top in Browse": (
            "self.splitter = ",
            "self.widget = ",
            "self.verticalLayoutWidget = ",
            "self.fieldsArea = ",
            "self.gridLayout = ",
            "self.verticalLayout = ",
            "self.verticalLayout_2 = ",
            "self.verticalLayout_3 = ",
        ),
        "choosing cards in Browse": (
            "self.actionSelectAll = ",
            "self.actionChange_Deck = ",
            "self.actionAdd_Tags = ",
            "self.actionRemove_Tags = ",
            "self.action_set_due_date = ",
            "self.actionToggle_Mark = ",
            "self.actionDelete = ",
        ),
    },
    "app_packages/_aqt/forms/clayout_top_qt6.py": {
        "iOS look for Anki's Card Types window": (
            "self.card_type_label = ",
            "self.templatesBox = ",
            "self.horizontalLayout = ",
        ),
    },
    "app_packages/_aqt/forms/customstudy_qt6.py": {
        "iOS look for Anki's Custom Study window": (
            "self.radioNew = ",
            "self.radioRev = ",
            "self.radioForgot = ",
            "self.radioAhead = ",
            "self.radioPreview = ",
            "self.radioCram = ",
            "self.groupBox = ",
            "self.spin = ",
            "self.preSpin = ",
            "self.postSpin = ",
            "self.title = ",
            "self.cardType = ",
            "self.buttonBox = ",
        ),
    },
    "app_packages/_aqt/forms/fields_qt6.py": {
        "iOS look for Anki's Fields window": (
            "self.fieldList = ",
            "self.fieldAdd = ",
            "self.fieldDelete = ",
            "self.fieldRename = ",
            "self.fieldPosition = ",
            "self.buttonBox = ",
        ),
    },
    "app_packages/_aqt/forms/models_qt6.py": {
        "iOS look for Anki's Note Types window": (
            "self.modelsList = ",
            "self.buttonBox = ",
        ),
    },
    "app_packages/_aqt/forms/preferences_qt6.py": {
        "Preferences as lists": ("self.someSettingsLabel = ",),
        "Experiments' web page made when opened": ("self.labsTab = ",),
    },
    "app_packages/_aqt/forms/preview_qt6.py": {
        "iOS look for Anki's Card Types window": (
            "self.preview_front = ",
            "self.preview_back = ",
            "self.cloze_number_combo = ",
            "self.horizontalLayout = ",
        ),
    },
    "app_packages/_aqt/forms/progress_qt6.py": {
        "iOS 26 alerts: the sync window": (
            "self.verticalLayout = ",
            "self.progressBar = ",
        ),
    },
    "app_packages/_aqt/forms/stats_qt6.py": {
        "iOS look for Anki's Statistics window": (
            "self.web = ",
            "self.deckArea = ",
            "self.buttonBox = ",
            "self.verticalLayout = ",
            "self.horizontalLayout_3 = ",
            "self.horizontalLayout_4 = ",
        ),
    },
    "app_packages/_aqt/forms/studydeck_qt6.py": {
        "iOS look for Anki's Study Deck window": (
            "self.label = ",
            "self.filter = ",
            "self.list = ",
            "self.buttonBox = ",
        ),
    },
    "app_packages/_aqt/forms/template_qt6.py": {
        "iOS look for Anki's Card Types window": (
            "self.front_button = ",
            "self.back_button = ",
            "self.changes_affect_label = ",
            "self.horizontalLayout = ",
        ),
    },
    "app_packages/_aqt/hooks.py": {
        "touch-sized menus": ("style_did_init",),
        "Profiling on from the last start": ("state_will_change = ",),
        "the kit's main_window_did_init hook": ("main_window_did_init = _MainWindowDidInit",),
        "the kit's profile_did_open hook": ("profile_did_open = _ProfileDidOpen",),
        "the kit's profile_will_close hook": ("profile_will_close = _ProfileWillClose",),
        "the kit's state_did_change hook": ("state_did_change = _StateDidChange",),
        "the kit's state_did_undo hook": ("state_did_undo = _StateDidUndo",),
        "the kit's theme_did_change hook": ("theme_did_change = _ThemeDidChange",),
        "the kit's webview_will_set_content hook": ("webview_will_set_content = _WebviewWillSetContent",),
        "the kit's webview_did_receive_js_message hook": (
            "webview_did_receive_js_message = _WebviewDidReceiveJsMessage",
        ),
        "the kit's reviewer_did_show_question hook": ("reviewer_did_show_question = _ReviewerDidShowQuestion",),
        "the kit's reviewer_did_show_answer hook": ("reviewer_did_show_answer = _ReviewerDidShowAnswer",),
        "the kit's reviewer_will_answer_card hook": ("reviewer_will_answer_card = _ReviewerWillAnswerCard",),
        "the kit's reviewer_did_answer_card hook": ("reviewer_did_answer_card = _ReviewerDidAnswerCard",),
        "the kit's sync_will_start hook": ("sync_will_start = _SyncWillStart",),
        "the kit's sync_did_finish hook": ("sync_did_finish = _SyncDidFinish",),
        "the kit's av_player_will_play hook": ("av_player_will_play = _AvPlayerWillPlay",),
        "the kit's av_player_did_end_playing hook": ("av_player_did_end_playing = _AvPlayerDidEndPlaying",),
        "the kit's deck_browser_will_render_content hook": (
            "deck_browser_will_render_content = _DeckBrowserWillRenderContent",
        ),
        "the kit's deck_browser_will_show_options_menu hook": (
            "deck_browser_will_show_options_menu = _DeckBrowserWillShowOptionsMenu",
        ),
        "the kit's card_will_show hook": ("card_will_show = _CardWillShow",),
        "the kit's overview_will_render_content hook": ("overview_will_render_content = _OverviewWillRenderContent",),
        "the kit's deck_browser_did_render hook": ("deck_browser_did_render = _DeckBrowserDidRender",),
        "the kit's deck_browser_did_update_counts hook": (
            "deck_browser_did_update_counts = _DeckBrowserDidUpdateCounts",
        ),
        "the kit's overview_did_refresh hook": ("overview_did_refresh = _OverviewDidRefresh",),
        "the kit's state_will_change hook": ("state_will_change = _StateWillChange",),
        "the kit's reviewer_will_end hook": ("reviewer_will_end = _ReviewerWillEnd",),
        "the kit's operation_did_execute hook": ("operation_did_execute = _OperationDidExecute",),
        "the kit's collection_did_load hook": ("collection_did_load = _CollectionDidLoad",),
        "the kit's collection_will_temporarily_close hook": (
            "collection_will_temporarily_close = _CollectionWillTemporarilyClose",
        ),
        "the kit's editor_did_load_note hook": ("editor_did_load_note = _EditorDidLoadNote",),
        "the kit's editor_will_load_note hook": ("editor_will_load_note = _EditorWillLoadNote",),
        "the kit's editor_will_use_font_for_field hook": (
            "editor_will_use_font_for_field = _EditorWillUseFontForField",
        ),
        "the kit's browser_did_change_row hook": ("browser_did_change_row = _BrowserDidChangeRow",),
        "the kit's browser_did_search hook": ("browser_did_search = _BrowserDidSearch",),
    },
    "app_packages/anki/cards.py": {
        "Show Answer without the engine": ("def autoplay(self) -> bool:",),
    },
    "app_packages/anki/collection.py": {
        "sync when leaving and coming back": (
            "def sync_collection(",
            "def abort_sync(",
        ),
        "a sync nobody tapped: whether there is anything to sync": ("def sync_status(self, auth: SyncAuth)",),
        "backups in Settings: how the last one went": ("def create_backup(", "def get_preferences("),
        "untouched notes not saved": ("def op_made_changes(self, changes: OpChanges)",),
        "columns in Browse": ("self._backend.set_active_browser_columns(columns)",),
    },
    "app_packages/anki/dbproxy.py": {
        "the heat map; slow reads named": ("def _query(", "first_row_only: bool = False", "def executemany("),
    },
    "app_packages/anki/errors.py": {
        "a sync nobody tapped: no warning without a connection": ("class NetworkError(BackendError)",),
    },
    "app_packages/anki/hooks_gen.py": {
        "untouched notes not saved": ("note_will_flush = _NoteWillFlushHook()",),
    },
    "app_packages/anki/httpclient.py": {
        "a sync nobody tapped: whether AnkiWeb answers at all": (
            Inside("class HttpClient(", "    timeout = "),
            Inside("class HttpClient(", "def __exit__("),
            Inside("class HttpClient(", "def get(self, url: str, "),
        ),
    },
    "app_packages/anki/notes.py": {
        "untouched notes not saved": (
            "            usn=self.usn,\n            tags=self.tags,\n            fields=self.fields,\n        )",
        ),
    },
    "app_packages/anki/scheduler/v3.py": {
        "the next card's pictures": ("def rebuild_queued_cards_preserving_current_card(",),
        "Undo capsule": ("def describe_next_states(",),
    },
    "app_packages/rubicon/objc/api.py": {
        "one method looked up, not whole classes": (
            "def _cache_method(self, name):",
            "def _cache_property_accessor(self, name):",
            "supercls = supercls.superclass",
        ),
        "no C type kept for every block": ("descriptor_struct = create_block_descriptor_struct(",),
    },
    "app_packages/waitress/adjustments.py": {
        "idle local web server": ("asyncore_loop_timeout = 1",),
    },
    "app_packages/waitress/wasyncore.py": {
        "dead listener guard": (
            "def accept(self):",
            Inside("class dispatcher:", "def close(self):"),
        ),
    },
}

_TOP_LEVEL = re.compile(r"\n(?:class |def |async def |@)")


def is_in(text: str, needle: str | tuple[str, str]) -> bool:
    if isinstance(needle, str):
        return needle in text
    where, inner = needle
    start = text.find(where)
    if start < 0:
        return False
    end = _TOP_LEVEL.search(text, start + len(where))
    return inner in text[start : end.start() if end else len(text)]


def listed() -> list[tuple[str, str | tuple[str, str], str]]:
    """(file, text, what depends on it), one by one."""
    return [(file, needle, what) for file, features in POINTS.items() for what, ns in features.items() for needle in ns]


def check(app: str) -> list[str]:
    """A line for each that isn't there."""
    problems = []
    texts: dict[str, str | None] = {}
    for file, needle, what in listed():
        if file not in texts:
            try:
                with open(os.path.join(app, file), encoding="utf-8") as f:
                    texts[file] = f.read()
            except (OSError, ValueError):
                texts[file] = None
        text = texts[file]
        shown = needle.strip() if isinstance(needle, str) else f"{needle[1]}' in '{needle[0]}"
        if text is None:
            problems.append(f"{file}: file missing, '{shown}' not found ({what})")
        elif not is_in(text, needle):
            problems.append(f"{file}: '{shown}' not found ({what})")
    return problems
