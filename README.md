<p align="center">
  <img src="docs/images/icon.svg" width="120" alt="Kioku icon">
</p>

<h1 align="center">Kioku RWKV (bsk)</h1>

<p align="center">
  <b>Anki desktop on your iPhone, made to look and work like an iPhone app.</b><br>
  Built on <a href="https://github.com/mcgrizzz/kioku-rwkv">mcgrizzz's Kioku RWKV</a>, the fork of
  <a href="https://github.com/krmanik/kioku">Kioku</a> with the FSRS-7 and RWKV schedulers of
  <a href="https://github.com/JSchoreels/anki">JSchoreels/anki</a>.
</p>

<p align="center">
  <img alt="FSRS-7" src="https://img.shields.io/badge/FSRS--7-scheduler-7C3AED">
  <img alt="RWKV" src="https://img.shields.io/badge/RWKV-scheduler-DB2777">
  <img alt="iPhone and iPad" src="https://img.shields.io/badge/iPhone%20%26%20iPad-iOS%2017%2B-000000?logo=apple&logoColor=white">
  <a href="LICENSE"><img alt="AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-2563EB"></a>
</p>

<h3 align="center">⬇️ Download ⬇️</h3>

<p align="center">
  <a href="https://bsk498.github.io/Kioku-RWKV-bsk/"><img alt="Add to BariStore, SideStore, AltStore or LiveContainer" src="https://img.shields.io/badge/Add%20source-BariStore%20%C2%B7%20SideStore%20%C2%B7%20AltStore%20%C2%B7%20LiveContainer-2557D6?labelColor=333333&style=for-the-badge&logo=apple&logoColor=white"></a>
</p>

<p align="center">
  <sub>Open it on your phone and add the source to the store you use; each new build then shows up there as an update.</sub><br>
  <a href="https://github.com/bsk498/Kioku-RWKV-bsk/releases/latest">Latest build</a> ·
  <a href="CHANGELOG.md">What changed</a> ·
  <a href="https://github.com/bsk498/Kioku-RWKV-bsk/actions/workflows/build.yml">Build runs</a> ·
  <a href="https://github.com/bsk498/Kioku-RWKV-bsk/issues">Issues</a>
</p>

---

Kioku runs the real Anki desktop app on a phone, add-ons included. This build of Kioku RWKV puts a layer over it that makes
the screens fit a phone and a thumb: the deck list, the review, Settings, Browse, the menus and the alerts. Anki, Kioku and
the schedulers underneath stay as they are.

<p align="center">
  <img src="docs/images/strip.png" alt="iPhone: the deck list, a card with its answer buttons, Settings and the Calibration page">
</p>

## What it adds

**Decks**
- The deck list as an iPhone list, with today's counts at the top, a tile for each deck and a background you can choose.
- Find a deck by typing part of its name, or show only the decks with cards due.
- Hold a deck for a preview and its menu, swipe a row for its actions, or drag a deck into another one or back out.
- The list stays where you left it, and a finished deck offers the next one.
- A heat map of your reviews, under the list and on a deck's page. Tap a day to see how many there were and which cards.
- Pull down to sync. Kioku also syncs when you leave it and when you come back, without a window when nothing is new.

**Studying**
- An answer bar within reach of your thumb, with the counts and the timer where you want them, and Undo and Edit after each
  answer. Its sizes, shape and colors are settings.
- Taps and swipes on the card, swipe to grade, and a haptic tick for each answer. Hold a card to flag or mark it.
- Game controllers for the whole app, with Undo on any screen. The D-pad scrolls a card and makes its text larger or smaller.
- The screen stays on while you review, and the next card's pictures are loaded ahead.

**Remaining Time**
- How long the rest of the deck will take, on the card while you study.
- A dashboard of your session, your days, weeks and hours, what slows you down, and how good the estimates were. Slide a finger
  along a chart to read it.
- The cards and the topics that take most of your time, each one a tap away.

**RWKV at a glance**
- RWKV is a neural network that predicts from your review history how likely you are to remember a card.
- A drop-down in the top bar says what RWKV is doing.
- The Calibration page compares what RWKV expected with what you remembered.

**The rest of the app**
- Settings as one searchable list, with short notes where they help.
- Backups: when the last one was made, a word when one was skipped, and a list to restore from or share.
- Browse, the editor, Custom Study, Add-ons, menus and alerts drawn for a phone, upright and on its side.
- In Browse, hold one card and tap the others, then suspend, flag, tag, move or delete them all at once.
- Light, dark, or a shade that follows the sun, and a text size for each part of the app.
- Less battery and heat, and a page that shows what Kioku uses.

<p align="center">
  <img src="docs/images/strip-more.png" alt="iPhone: the deck list in the dark, a deck's page, the settings of the answer bar and the Remaining Time dashboard">
</p>

## Install

You need an iPhone or iPad with iOS 17 or later, and one of the apps that sign and install others:
[BariStore](https://github.com/barismd/BariStore), [SideStore](https://sidestore.io), [AltStore](https://altstore.io) or
[LiveContainer](https://github.com/LiveContainer/LiveContainer).

1. Open **[bsk498.github.io/Kioku-RWKV-bsk](https://bsk498.github.io/Kioku-RWKV-bsk/)** on the phone and tap the button for your store.
   Or add this address under Sources there:
   ```
   https://github.com/bsk498/Kioku-RWKV-bsk/releases/download/source/apps.json
   ```
2. Install Kioku RWKV from that source. Updates come through it from then on.

**Coming from Kioku or mcgrizzz's Kioku RWKV?** This is the same app to iOS, so it goes over the one you have and your
collection stays, as long as the same store and Apple ID installed both. Sync first, or export a backup (☰ › File ›
Export). Take mcgrizzz's source out of your store before you add this one: both are called Kioku RWKV there, and its next
update would replace this app. If you have both already, remove the one whose website is mcgrizzz.github.io.

**Coming from Kioku Custom?** That was this app's name until January 2027. If your store finds no more updates, open the page
above and add the source again.

**With a computer:** the [latest build](https://github.com/bsk498/Kioku-RWKV-bsk/releases/latest) has the IPA, for
[Sideloadly](https://sideloadly.io) and the like.

Everything about Kioku itself is in the [Kioku manual](https://krmanik.github.io/kioku/), and everything about Anki in
[Anki's manual](https://docs.ankiweb.net/).

## If something goes wrong

- **Switch it off:** in the app, ☰ › Settings… › General › All Changes. Redesigned Parts, below it, has a switch for each
  part. Off, the app is as mcgrizzz made it, but for Remaining Time, an add-on with its own switch in Tools › Add-ons.
- **Switch it on again:** Tools › Preferences › Phone, the last tab. All Changes is at its top.
- **Kioku doesn't start after an update:** if two starts in a row don't finish, the third runs without these changes and
  asks whether to turn them on again. Your collection isn't touched.
- **Report it:** open an [issue](https://github.com/bsk498/Kioku-RWKV-bsk/issues) with what you did, what you saw, and what is
  under About This Build at the end of ☰ › Settings… › General.

## Repository

| Folder | What's in it |
| --- | --- |
| [`custom/`](custom/) | the changes: a Python package that goes into the app beside Kioku ([how it is built](docs/ARCHITECTURE.md)) |
| [`addons/rt_rwkv/`](addons/rt_rwkv/) | Remaining Time, an Anki add-on that also runs on a computer |
| [`patch_ipa.py`](patch_ipa.py), [`tools/`](tools/) | put both into a Kioku IPA, and follow new builds of mcgrizzz's Kioku RWKV ([how to build](docs/BUILDING.md)) |
| [`test/`](test/) | tests that run on a computer against the app's own Anki ([how to run them](test/README.md)) |
| [`native/`](native/), [`appicons/`](appicons/) | a compiled protobuf for iOS, and the other app icons |
| [`docs/`](docs/) | the guides above, and the [install page](https://bsk498.github.io/Kioku-RWKV-bsk/) |

## Building

With Python 3.9 or later and nothing else (3.13 makes the app's first starts faster):

```sh
python3 tools/kioku_update.py local     # mcgrizzz's newest build + these changes → out/Kioku-RWKV-custom-<build>.ipa
```

GitHub does the same every six hours: when mcgrizzz has a new build, or something here changed, it builds the app, tests
it against that build's own Anki, and offers it through the source. [docs/BUILDING.md](docs/BUILDING.md) has the details,
and how to run your own copy.

## Credits

- [Anki](https://apps.ankiweb.net), by Ankitects and its contributors.
- [Kioku](https://github.com/krmanik/kioku) by krmanik, which runs Anki desktop on a phone. The app and its icon are Kioku's.
- [Kioku RWKV](https://github.com/mcgrizzz/kioku-rwkv) by mcgrizzz and [JSchoreels/anki](https://github.com/JSchoreels/anki),
  for FSRS-7 and RWKV in it. Every build here starts from theirs.
- The [Remaining Time](https://ankiweb.net/shared/info/872689792) add-on, which this one began as a replacement for.
- [Review Heatmap](https://ankiweb.net/shared/info/1771074083) by Glutanimate, the add-on that the heat map is modeled on.
- [Protocol Buffers](https://github.com/protocolbuffers/protobuf), whose compiled module is in `native/` ([BSD license](native/LICENSE)).

## License

The [GNU Affero General Public License v3.0 or later](LICENSE), as Anki and Kioku. Forks and redistributed builds must
keep that license and offer their source.

"Anki" is a trademark of Ankitects. This is an independent project, not affiliated with or endorsed by Ankitects, Kioku or
mcgrizzz's Kioku RWKV.
