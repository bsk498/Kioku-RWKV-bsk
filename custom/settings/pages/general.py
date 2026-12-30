"""Start and Sync, General with Redesigned Parts and About This Build, and RWKV's processor cores.

In the one list (onelist.py) Anki's cards of the same subject stand among these rows, and what the two have in common is
said once: Open at Start and Back Up Every change places.
"""

from __future__ import annotations

import logging
from typing import Any

from ... import VERSION
from ...core import compat, guard, safestart
from ...rwkv import rwkvcores
from ...system import lastdeck
from .. import onelist

logger = logging.getLogger(__name__)


def _one_list(phone: Any) -> bool:
    return phone.nav is not None and onelist.wanted()


def start(page: Any, phone: Any) -> None:
    one = _one_list(phone)
    if not one:
        card = page.section("When Kioku Starts")
        phone.choice(card, "resume_deck", "Open", lastdeck.CHOICES)
    card = page.section("While You Study" if one else "Sync")
    phone.switch(card, "auto_sync", "Sync When You Leave and Return")
    phone.switch(card, "pull_sync", "Pull Down to Sync")
    page.note("A full sync always asks first.")
    card = page.section("Files")
    phone.switch(card, "open_in", "Open Decks and Add-ons")
    page.note("Choose Kioku in the share sheet to import .apkg, .colpkg and .ankiaddon files.")
    if one:
        onelist.join(phone.nav, page, "Start and Sync", only="network")
        card = page.section("Backups")
        phone.stepper(card, "backup_hours", "Back Up Every", 1, 24, " h")


def general(page: Any, phone: Any) -> None:
    one = _one_list(phone)
    card = page.section()
    if one:
        phone.notes_row(card)
        card = page.section()
        phone.choice(card, "resume_deck", "Open at Start", lastdeck.CHOICES)
    phone.mapped(
        card,
        "awake",
        "Keep Screen On",
        {"off": "Off", "review": "While Reviewing", "always": "Always"},
        lambda s: "always" if s.get("keep_awake") else "review" if s.get("awake_review") else "off",
        {
            "off": {"keep_awake": False, "awake_review": False},
            "review": {"keep_awake": False, "awake_review": True},
            "always": {"keep_awake": True},
        },
    )
    phone.switch(card, "voiceover", "VoiceOver Labels")
    if not one:
        phone.stepper(card, "backup_hours", "Back Up Every", 1, 24, " h")
    page.note("While Reviewing lets the screen lock after 3 minutes without a card.")
    if phone.nav is None:  # (else on RWKV's own page)
        cores(page, phone)
    if one:
        onelist.join(phone.nav, page, "General")
    if not phone.redesign_first:
        redesign(page, phone)
    card = page.section("Diagnostics")
    phone.switch(card, "profiling", "Profiling Log")
    page.note(f"Logs are in Files › Kioku. {guard.status()}")
    _about(page)
    # last and in a card of its own, as iOS has its resets; "…": it asks first
    card = page.section()
    card.action("Reset All to Defaults…", phone.reset_all, danger=True)


def redesign(page: Any, phone: Any) -> None:
    card = page.section("Redesign")
    phone.switch(card, "enabled", "All Changes")
    if phone.nav is not None:
        card.nav("Redesigned Parts", lambda: phone.go("Redesigned Parts"))
    else:
        parts(page, phone)


def parts(page: Any, phone: Any) -> None:
    card = page.section()
    phone.switch(card, "ios_pages", "Deck List")
    phone.switch(card, "in_place", "Fast Deck Pages")
    phone.switch(card, "topbar", "Top Bar")
    phone.switch(card, "bottombar", "Answer Bar")
    phone.switches(card, ("navbar", "anki_windows", "addon_look"), "Windows")
    phone.switches(card, ("round_menus", "ios_toasts", "ios_alerts"), "Menus and Alerts")
    phone.switch(card, "native_prompts", "iPhone Text Prompts")
    phone.switch(card, "ankimobile", "Settings")
    phone.switch(card, "web_settings", "Fast Settings")
    phone.switch(card, "web_sidebar", "Fast Sidebar in Browse")
    phone.switch(card, "one_list", "One Settings List")
    phone.switch(card, "tidy_prefs", "Short Anki Settings")
    page.note(
        "Turn a part off to use Kioku's original. Short Anki Settings hides settings that do "
        "nothing on this device or are set in Phone."
    )


def cores(page: Any, phone: Any) -> None:
    card = page.section("Settings" if phone.nav is not None else "RWKV")
    phone.choice(card, "rwkv_threads", "Processor Cores", {"0": "All (6)", "4": "4", "3": "3", "2": "2"})
    page.note(f"Fewer cores run cooler and take longer. Applies the next time Kioku starts. {rwkvcores.status()}")


def problems(page: Any, above: str = "") -> None:
    """What an update of Kioku moved out of the kit's reach, in red."""
    note = page.note(f"{above}Some changes are off after an update:\n" + "\n".join(compat.problems))
    note.setStyleSheet("color: #ff453a;")


def build_line() -> str:
    """ "Phone layout 2026.12.14-42 on Kioku 26.11 (18.42.7)"."""
    try:
        info = safestart.build_info()
        if info.get("bundle_version"):
            return f"Phone layout {VERSION} on Kioku {info.get('kioku') or '?'} ({info['bundle_version']})"
    except Exception:
        logger.exception("build info")
    return f"Phone layout {VERSION}"


def _about(page: Any) -> None:
    """What this build is made of (patch_ipa.py's BUILD.json), to tell builds apart after automatic updates."""
    info = safestart.build_info()
    card = page.section("About This Build")
    card.info("Build", str(info.get("bundle_version") or "?"))
    card.info("Kioku", f"{info.get('kioku') or '?'} (build {info.get('kioku_build') or '?'})")
    card.info("Anki", f"{info.get('anki') or '?'} ({info.get('anki_hash') or '?'})")
    card.info("Phone Layout", VERSION)
    if info.get("built"):
        card.info("Made", str(info["built"])[:10])
    moved = info.get("moved") or []
    page.note(
        f"Start check: {safestart.status()}. "
        + (
            f"Patch points that moved in this build: {len(moved)}."
            if moved
            else "Every patch point was found when this build was made."
        )
    )
