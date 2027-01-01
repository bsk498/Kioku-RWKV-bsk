#!/usr/bin/env python3
"""Put the kit (custom/) into any Kioku IPA.

    python3 patch_ipa.py Kioku-new.ipa
    python3 patch_ipa.py Kioku-new.ipa --from Kioku-RWKV-custom.ipa
    python3 patch_ipa.py Kioku-new.ipa --custom path/to/custom -o Out.ipa
    python3 patch_ipa.py Kioku-new.ipa --seq 7 --report report.json

tools/kioku_update.py does all of it for the newest Kioku RWKV release (on a computer, or on GitHub every few hours,
publishing a source for BariStore, SideStore and AltStore).

What it does, each step in a module of tools/ipa:
1. copies the kit into Payload/*.app/app/kioku/custom (from ./custom beside this script, from --custom DIR, or out of an
   IPA patched before with --from), with the Remaining Time add-on;
2. puts two calls into app/kioku/__main__.py: before Anki is imported, and right after Kioku's own patches (once: a
   second run changes nothing);
3. checks that every place the kit patches still exists in this Kioku and Anki, and lists any that moved (those features
   switch themselves off on the phone, the rest keep working);
4. gives the app a version and a build number of its own, 26.11.19133 and 19.133.0 for Kioku 26.11 build 19 with kit
   -133, so that BariStore, SideStore and AltStore see every new build as an update; adds the alternate icons, the file
   types it opens, a black launch screen, the compiled protobuf;
5. compiles the app's Python, puts what a start needs of it into one file (app/kioku/custom/code.pack) as well, and
   writes what went in to app/kioku/custom/BUILD.json (Diagnostics shows it);
6. writes the new IPA, unsigned, for SideStore, AltStore or Sideloadly. Files it didn't change are copied from the IPA
   as they were, still compressed.

Needs only Python 3.9+ (macOS's python3 is fine). Nothing is downloaded. Bytecode is made with the app's Python version
(3.13): this Python if it is that version, else python3.13 if it is on the PATH, else skipped (the app then compiles at
its first starts).
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import sys
import tempfile

from tools.ipa import archive, bytecode, hooks, infoplist, kit, launchscreen, points


def anki_version(app: str) -> dict:
    out = {"anki": "", "anki_hash": ""}
    try:
        with open(os.path.join(app, "app_packages", "anki", "buildinfo.py"), encoding="utf-8") as f:
            text = f.read()
        for key, name in (("anki", "version"), ("anki_hash", "buildhash")):
            found = re.search(rf"^{name} = ['\"]([^'\"]*)", text, re.M)
            if found:
                out[key] = found.group(1)
    except OSError:
        pass
    return out


def _kit_or_icon(parts: list[str]) -> bool:
    """Payload/X.app/app/kioku/custom/… or Payload/X.app/AnkiIcon….png"""
    if len(parts) < 3 or parts[0] != "Payload" or not parts[1].endswith(".app"):
        return False
    return parts[2:5] == ["app", "kioku", "custom"] or (
        len(parts) == 3 and parts[2].startswith(infoplist.ICON_PREFIXES)
    )


def patch(
    ipa: str,
    output: str,
    custom: str | None = None,
    from_ipa: str | None = None,
    seq: int = 0,
    here: str | None = None,
    anki_build: int = 0,
) -> dict:
    """Everything main() does, for tools/kioku_update.py. Returns the report."""
    here = here or os.path.dirname(os.path.abspath(__file__))
    if not os.path.isdir(os.path.dirname(os.path.abspath(output))):
        sys.exit(f"error: no folder {os.path.dirname(os.path.abspath(output))} for {output}")
    with tempfile.TemporaryDirectory() as tmp:
        new = os.path.join(tmp, "new")
        archive.extract(ipa, new)
        app = archive.app_dir(new)

        if from_ipa:
            old = os.path.join(tmp, "old")
            # only the kit and the icons: reading the whole IPA takes as long as the build
            archive.extract(from_ipa, old, lambda name: _kit_or_icon(name.split("/")))
            if not os.path.isdir(os.path.join(old, "Payload")):
                sys.exit(f"error: no kit in {from_ipa} (app/kioku/custom): --from takes an IPA patched before")
            custom = os.path.join(archive.app_dir(old), "app", "kioku", "custom")
        else:
            custom = custom or os.path.join(here, "custom")
        if not os.path.isfile(os.path.join(custom, "__init__.py")):
            raise SystemExit(f"error: no custom package at {custom}")
        with open(os.path.join(custom, "__init__.py"), encoding="utf-8") as f:
            if "def before_anki(" not in f.read():
                raise SystemExit("error: this kit is older than -127: patch with the patch_ipa.py that came with it")

        bad = kit.syntax(custom)
        if bad:
            raise SystemExit("error: syntax errors in the custom package:\n  " + "\n  ".join(bad))

        target = os.path.join(app, "app", "kioku", "custom")
        if os.path.exists(target):
            shutil.rmtree(target)
        shutil.copytree(
            custom,
            target,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "BUILD.json", bytecode.ONE_FILE, ".DS_Store", "._*"),
        )
        built_in = os.path.join(target, "addons", kit.ADDON, "manifest.json")
        addon = kit.add_addon(
            target, "" if from_ipa and os.path.isfile(built_in) else os.path.join(here, "addons", kit.ADDON)
        )
        hook = hooks.add_hook(os.path.join(app, "app", "kioku", "__main__.py"))
        icons = infoplist.add_icons(
            app,
            [
                os.path.join(here, "appicons"),
                archive.app_dir(os.path.join(tmp, "old")) if from_ipa else "",
            ],
        )

        file_types = infoplist.add_file_types(app)
        frames = infoplist.all_frames(app)
        launch = launchscreen.make_dark(app)
        fastpb = hooks.add_fastpb(app, here)
        problems = points.check(app)
        report = {
            "kit": kit.version(custom),
            **infoplist.stamp_version(app, custom, seq, anki_build),
            **anki_version(app),
            "python": bytecode.app_python(app),
            "built": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
            "hook": hook,
            "addon": addon,
            "icons": icons,
            "file_types": file_types,
            "frames": frames,
            "launch": launch,
            "fastpb": fastpb,
            "moved": problems,
        }
        # last of all that touches a source file: the bytecode, and what the start needs of it in one file
        report["bytecode"] = bytecode.precompile(app)
        together = bytecode.one_file(app, target)
        report["bytecode"] += together["text"]
        report[bytecode.MARK] = together[bytecode.MARK]  # custom/core/onefile.py compares it
        with open(os.path.join(target, "BUILD.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1)
        packed = archive.pack(new, output, reuse=ipa)
    report["packed"] = packed  # (not in BUILD.json: how many files were copied as they were)
    report["output"] = output
    report["size"] = os.path.getsize(output)
    report["sha256"] = kit.sha256(output)
    return report


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("ipa", help="the new Kioku IPA")
    p.add_argument("-o", "--output", help="output IPA (default: <name>-custom.ipa)")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--custom", help="the custom folder to use (default: ./custom)")
    source.add_argument("--from", dest="from_ipa", help="take the custom folder out of this patched IPA")
    p.add_argument("--strict", action="store_true", help="exit with an error (after writing) if anything moved")
    p.add_argument(
        "--seq",
        type=int,
        default=0,
        help="third part of the build number (<Kioku build>.<kit>.<seq>); the GitHub build uses its run number",
    )
    p.add_argument("--report", help="also write what went in as JSON to this file")
    args = p.parse_args()

    output = args.output or os.path.splitext(args.ipa)[0] + "-custom.ipa"
    report = patch(args.ipa, output, args.custom, args.from_ipa, args.seq)
    print(
        f"Kioku {report['kioku']} (build {report['kioku_build']}, now {report['bundle_version']}), "
        f"Anki {report['anki']} ({report['anki_hash']}), kit {report['kit']}: "
        f"{report['hook']}; {report['addon']}; {report['icons']}; {report['launch']}; {report['fastpb']}; "
        f"{report['bytecode']}"
    )
    if report["moved"]:
        print("These patch points moved; the features named switch themselves off:")
        for line in report["moved"]:
            print("  - " + line)
    else:
        print("All patch points found.")
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1)
    print(f"Wrote {output} (unsigned; SideStore, AltStore or Sideloadly sign it)")
    if report["moved"] and args.strict:
        sys.exit(1)


if __name__ == "__main__":
    main()
