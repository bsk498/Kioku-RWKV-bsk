"""The kit's two calls in Kioku's __main__.py, and the compiled protobuf that the first of them may choose."""

from __future__ import annotations

import os
import plistlib
import re
import shutil
import sys

HOOK_MARK = "# kioku.custom hook (patch_ipa.py)"

ANCHOR = "patches.apply()"

PB_MARK = "# kioku.custom: compiled protobuf (fastpb)"

PB_ANCHOR = "_setup_environment()"

PB_VERSION = "7.36.2"  # the protobuf native/google._upb._message was built from


def put_hook(main_py: str, mark: str, anchor: str, call: str) -> str:
    """The kit's lines after `anchor` in Kioku's start: `call`, whose failure is printed and stops nothing. The lines an
    earlier patch put there (an IPA patched before) are replaced. What was done, or "" without the anchor."""
    with open(main_py, encoding="utf-8") as f:
        lines = f.read().split("\n")
    end = "_tb.print_exc()"
    for i in reversed([i for i, line in enumerate(lines) if mark in line]):
        del lines[i : next(k for k in range(i, len(lines)) if lines[k].strip() == end) + 1]
    at = next((i for i, line in enumerate(lines) if line.strip() == anchor), None)
    if at is None:
        return ""
    indent = lines[at][: len(lines[at]) - len(lines[at].lstrip())]
    body = [
        mark,
        "try:",
        "    from kioku import custom as _kioku_custom",
        "",
        f"    {call}",
        "except Exception:",
        "    import traceback as _tb",
        "",
        f"    {end}",
    ]
    lines[at + 1 : at + 1] = [indent + line if line else "" for line in body]
    with open(main_py, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return f"hook added after line {at + 1}"


def add_hook(main_py: str) -> str:
    if not os.path.isfile(main_py):
        sys.exit("error: no app/kioku/__main__.py in the IPA: not a Kioku IPA, or Kioku's start-up moved")
    return put_hook(main_py, HOOK_MARK, ANCHOR, "_kioku_custom.apply()") or sys.exit(
        f"error: '{ANCHOR}' not found in {main_py}: Kioku's start-up changed; "
        "the hook has to be placed by hand (right after Kioku's own patches)"
    )


def add_fastpb(app: str, here: str) -> str:
    """The compiled protobuf module (native/google._upb._message: protobuf PB_VERSION's C source built for arm64 iOS
    13+), packed like Kioku's other compiled modules, and the call that chooses it before anything imports protobuf
    (custom/core/fastpb.py, crash-guarded). Only when the app's protobuf and Python are what it was built for."""
    binary = os.path.join(here, "native", "google._upb._message")
    name = "google._upb._message"
    fw = os.path.join(app, "Frameworks", name + ".framework")
    if not os.path.isfile(binary):
        if os.path.isfile(os.path.join(fw, name)):  # an IPA patched before
            return "compiled protobuf: not in the kit; the IPA's own kept"
        return "compiled protobuf: not in the kit"
    init = os.path.join(app, "app_packages", "google", "protobuf", "__init__.py")
    try:
        with open(init, encoding="utf-8") as f:
            version = re.search(r"__version__ = ['\"]([^'\"]+)", f.read()).group(1)
    except (OSError, AttributeError):
        return "compiled protobuf: skipped (no protobuf in the app)"
    if version != PB_VERSION or not os.path.isdir(os.path.join(app, "python", "lib", "python3.13")):
        return f"compiled protobuf: skipped (the app has protobuf {version}; built for {PB_VERSION} / Python 3.13)"
    os.makedirs(fw, exist_ok=True)
    shutil.copy2(binary, os.path.join(fw, name))
    os.chmod(os.path.join(fw, name), 0o755)
    fwork_rel = "app_packages/google/_upb/_message.cpython-313-iphoneos.fwork"
    with open(os.path.join(fw, name + ".origin"), "w") as f:
        f.write(fwork_rel)
    with open(os.path.join(app, "Info.plist"), "rb") as f:
        app_id = plistlib.load(f).get("CFBundleIdentifier", "io.ankidesk.kioku")
    with open(os.path.join(fw, "Info.plist"), "wb") as f:
        plistlib.dump(
            {
                "CFBundleDevelopmentRegion": "en",
                "CFBundleExecutable": name,
                "CFBundleIdentifier": f"{app_id}.google-upb-message",
                "CFBundleInfoDictionaryVersion": "6.0",
                "CFBundlePackageType": "APPL",
                "CFBundleShortVersionString": "1.0",
                "CFBundleSupportedPlatforms": ["iPhoneOS"],
                "CFBundleVersion": "1",
                "MinimumOSVersion": "13.0",
            },
            f,
            fmt=plistlib.FMT_BINARY,
        )
    fwork = os.path.join(app, fwork_rel)
    os.makedirs(os.path.dirname(fwork), exist_ok=True)
    with open(fwork, "w") as f:
        f.write(f"Frameworks/{name}.framework/{name}")
    # the choice is made before Kioku's patches import Anki (and protobuf)
    if not put_hook(
        os.path.join(app, "app", "kioku", "__main__.py"), PB_MARK, PB_ANCHOR, "_kioku_custom.before_anki(DOCUMENTS)"
    ):
        return "compiled protobuf: skipped (Kioku's start-up changed: no _setup_environment() call)"
    return f"compiled protobuf {PB_VERSION} added"
