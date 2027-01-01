"""What the kit changes in the app's Info.plist: build number, alternate icons, files it opens, frame rate."""

from __future__ import annotations

import contextlib
import copy
import os
import plistlib
import re
import shutil
from collections.abc import Iterator

from . import kit

ALT_ICON = "Anki"

# the icon's name (custom/system/appicon.py's NAMES) and how its pictures' names begin (tools/make_icons.py makes them)
ICONS = {
    ALT_ICON: "AnkiIcon",
    "AnkiDark": "AnkiDarkIcon",
    "AnkiTinted": "AnkiTintedIcon",
    "KiokuDark": "KiokuDarkIcon",
    "KiokuTinted": "KiokuTintedIcon",
}

ICON_PREFIXES = tuple(ICONS.values())

# the files other apps can open in Kioku (custom/system/openin.py)
FILE_TYPES = (("apkg", "Anki Deck Package"), ("colpkg", "Anki Collection Package"), ("ankiaddon", "Anki Add-on"))

# Kioku's own CFBundleVersion and CFBundleShortVersionString, kept in Info.plist
BASE_KEY = "KCBaseBundleVersion"
BASE_VERSION_KEY = "KCBaseShortVersion"


@contextlib.contextmanager
def _info(app: str) -> Iterator[dict]:
    """Info.plist to change, written back in the format it had (not after an error)."""
    path = os.path.join(app, "Info.plist")
    with open(path, "rb") as f:
        raw = f.read()
    info = plistlib.loads(raw)
    yield info
    with open(path, "wb") as f:
        plistlib.dump(info, f, fmt=plistlib.FMT_BINARY if raw.startswith(b"bplist") else plistlib.FMT_XML)


def add_icons(app: str, sources: list[str]) -> str:
    """The alternate app icons (Anki's logo, and dark and tinted ones): the PNGs go next to Kioku's own icons and
    Info.plist names them (CFBundleAlternateIcons), so the app can switch to one with UIApplication's
    setAlternateIconName. Idempotent."""
    files = []
    for folder in sources:
        if folder and os.path.isdir(folder):
            files = sorted(f for f in os.listdir(folder) if f.startswith(ICON_PREFIXES) and f.endswith(".png"))
            if files:
                break
    for name in files:
        shutil.copy2(os.path.join(folder, name), os.path.join(app, name))

    def base(name: str) -> str:
        return name.split("@")[0].replace("~ipad", "").removesuffix(".png")

    phone = sorted({base(n) for n in files if "~ipad" not in n})
    pad = sorted({base(n) for n in files})
    made = [name for name, prefix in ICONS.items() if any(n.startswith(prefix) for n in files)]
    with _info(app) as info:
        if not files:
            listed = info.get("CFBundleIcons", {}).get("CFBundleAlternateIcons", {}).get(ALT_ICON)
            names = listed.get("CFBundleIconFiles", []) if listed else []
            if names and all(os.path.isfile(os.path.join(app, n + "@2x.png")) for n in names):
                return f"no Anki icon images in the kit; the IPA's alternate icon {ALT_ICON!r} kept"
            return "no Anki icon images found: App icon switching off"
        for key, names in (("CFBundleIcons", phone), ("CFBundleIcons~ipad", pad)):
            # an iPad list made here starts as a copy of the iPhone one: one with no primary
            # icon would leave the iPad's home screen without Kioku's own
            icons = info.setdefault(key, copy.deepcopy(info.get("CFBundleIcons", {})))
            for name in made:
                icons.setdefault("CFBundleAlternateIcons", {})[name] = {
                    "CFBundleIconFiles": [n for n in names if n.startswith(ICONS[name])],
                    "UIPrerenderedIcon": False,
                }
    listed = ", ".join(repr(name) for name in made)
    return f"alternate icon{'s' if len(made) > 1 else ''} {listed} ({len(files)} images)"


def add_file_types(app: str) -> str:
    """Kioku opens Anki's decks, collections and add-ons, so iOS offers it in the share sheet and in Files. The types
    are declared as imported ones (Anki's, not Kioku's own) and rank as an alternative, so another app's claim stays.
    Idempotent."""
    with _info(app) as info:
        types = {t.get("UTTypeIdentifier"): t for t in info.get("UTImportedTypeDeclarations", [])}
        docs = {d.get("CFBundleTypeName"): d for d in info.get("CFBundleDocumentTypes", [])}
        for ext, name in FILE_TYPES:
            uti = f"net.ankiweb.{ext}"
            types[uti] = {
                "UTTypeIdentifier": uti,
                "UTTypeDescription": name,
                "UTTypeConformsTo": ["public.data", "public.archive"],
                "UTTypeTagSpecification": {"public.filename-extension": [ext]},
            }
            docs[name] = {
                "CFBundleTypeName": name,
                "CFBundleTypeRole": "Editor",
                "LSHandlerRank": "Alternate",
                "LSItemContentTypes": [uti],
            }
        info["UTImportedTypeDeclarations"] = list(types.values())
        info["CFBundleDocumentTypes"] = list(docs.values())
    return "opens " + ", ".join("." + ext for ext, _n in FILE_TYPES) + " from other apps"


def all_frames(app: str) -> str:
    """On an iPhone whose screen shows 120 frames a second an app gets 60 for what it draws itself unless it asks
    (custom/input/glide.py's lists). Idempotent."""
    with _info(app) as info:
        info["CADisableMinimumFrameDurationOnPhone"] = True
    return "may use every frame of a 120 Hz screen"


def launch_storyboard(app: str) -> str:
    """The launch screen's name (its .storyboardc is beside Info.plist)."""
    with open(os.path.join(app, "Info.plist"), "rb") as f:
        return str(plistlib.load(f).get("UILaunchStoryboardName", ""))


def white_clock(app: str) -> None:
    """iOS's status bar in white over the launch screen; once the app runs it says itself (custom/core/uikit.py)."""
    with _info(app) as info:
        info["UIStatusBarStyle"] = "UIStatusBarStyleLightContent"


def stamp_version(app: str, custom: str, seq: int, anki_build: int = 0) -> dict:
    """Version and build are <JSchoreels/anki's build>.<kit number>.<seq>: 128.145.22 is J128 with -145.
    SideStore and AltStore offer an update when either differs from the installed app's, BariStore only for a higher
    version, and Kioku's own stays the same for months. Kioku itself reads neither.

    Without anki_build (an IPA patched by hand: it doesn't say which it has) the build starts with Kioku's own
    (19.133.0), and the version is <Kioku's>.<both in one> (26.11.19133)."""
    kit_number = kit.number(custom)
    with _info(app) as info:
        base = str(info.get(BASE_KEY) or info.get("CFBundleVersion") or "0")
        base = str(int((re.match(r"\d*", base) or [""])[0] or 0))
        number = f"{anki_build or base}.{kit_number}.{max(0, int(seq))}"
        info[BASE_KEY] = base
        info["CFBundleVersion"] = number
        version = str(info.get(BASE_VERSION_KEY) or info.get("CFBundleShortVersionString") or "0")
        info[BASE_VERSION_KEY] = version
        # (three numbers, as iOS wants them. A third one of Kioku's own is left out: its build counts on anyway)
        first, second = (version.split(".") + ["0"])[:2]
        ours = f"{first}.{second}.{1000 * int(base) + kit_number}"
        info["CFBundleShortVersionString"] = number if anki_build else ours
    return {
        "kioku": version,
        "kioku_build": base,
        "anki_build": anki_build,
        "bundle_version": number,
        "bundle_id": str(info.get("CFBundleIdentifier", "")),
    }
