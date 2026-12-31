"""Settings' pages as data, for the web page that draws them (webprefs.py).

A row is a small object: what it says, what it holds, and what to call when a finger changes it. No widget is made for
it, nor styled or fitted to the screen.

`Page` and `Card` take the calls ui/cards.py's take, so the kit's pages (pages/, usagepage, rtpages) are built one way.
They get cards.py's own, widgets, when the web page can't be used (webprefs.fail).

`tell(read)` gives what the web page draws (web/settings/rows.js; read: webreader.Reader), `act` is a finger on it.
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import count
from typing import Any

from ..config import settings
from ..core.state import is_night

numbers = count(1)  # what the web page calls a row or a control by
ROW = 52  # a row is at least this high (web/settings/page.css)
RED = "#ff453a"  # a warning's, as the page builders give it to a note's or a value's style sheet


def plain(text: str) -> str:
    from ..ui import adoptplan

    return adoptplan.plain_label(text) if text else ""


def said(text: str) -> str:
    """A text as it reads (Qt's labels take rich text)."""
    from aqt.qt import Qt

    return plain(text) if "<" in text and Qt.mightBeRichText(text) else text


# --- rows ------------------------------------------------------------------------------------------------


class Line:
    """The hairline above a row."""

    shown = True

    def setVisible(self, on: bool) -> None:  # noqa: N802
        self.shown = bool(on)

    def hide(self) -> None:
        self.shown = False


class Row:
    """(Qt's names for what the page builders do with a widget and with this)"""

    title = ""  # what the search finds it by ("": it doesn't)
    line: Line | None = None

    def __init__(self, text: str = "") -> None:
        self.n = next(numbers)
        self.text = text
        self.e = self.shown = True

    def setEnabled(self, on: bool) -> None:  # noqa: N802
        self.e = bool(on)

    def isEnabled(self) -> bool:  # noqa: N802
        return self.e

    def setVisible(self, on: bool) -> None:  # noqa: N802
        self.shown = bool(on)

    def blockSignals(self, _on: bool) -> None:  # noqa: N802  (set_value tells nobody)
        pass

    def row(self, *controls: dict[str, Any], **more: Any) -> dict[str, Any]:
        return {
            "k": "row",
            "id": self.n,
            "t": said(self.text),
            "e": self.e,
            "c": [{"id": self.n, "e": self.e, **c} for c in controls],
            **more,
        }

    def tell(self, read: Any) -> dict[str, Any] | None:
        return self.row()

    def act(self, what: str, v: Any) -> None:
        pass


class Switch(Row):
    def __init__(self, text: str, v: bool, changed: Callable[[bool], None]) -> None:
        super().__init__(text)
        self.title, self.v, self.changed = text, bool(v), changed

    def isChecked(self) -> bool:  # noqa: N802
        return self.v

    def set_value(self, v: Any) -> None:
        self.v = bool(v)

    def tell(self, read: Any) -> dict[str, Any]:
        return self.row({"k": "sw", "v": self.v})

    def act(self, what: str, v: Any) -> None:
        if what == "set" and bool(v) != self.v:
            self.v = bool(v)
            self.changed(self.v)


class Stepper(Row):
    zero = ""  # what 0 reads as ("Off")

    def __init__(
        self, text: str, value: int, low: int, high: int, changed: Callable[[int], None], step: int, suffix: str
    ) -> None:
        super().__init__(text)
        self.title, self.changed = text, changed
        self.low, self.high, self.step, self.suffix = low, high, step, suffix
        self.set_value(value)

    def value(self) -> int:
        return self.v

    def set_value(self, value: Any) -> None:
        self.v = max(self.low, min(self.high, int(value)))

    def tell(self, read: Any) -> dict[str, Any]:
        return self.row(
            {
                "k": "num",
                "v": self.v,
                "lo": self.low,
                "hi": self.high,
                "step": self.step,
                "pre": "",
                "suf": self.suffix,
                "zero": "" if self.low else self.zero,
            }
        )

    def act(self, what: str, v: Any) -> None:
        if what == "set":
            old = self.v
            self.set_value(v)
            if self.v != old:
                self.changed(self.v)


class Picker(Row):
    def __init__(self, text: str, options: dict[str, str], current: str, chosen: Callable[[str], None] | None) -> None:
        super().__init__(text)
        self.title, self.options, self.chosen = text, dict(options), chosen
        self.key = current if current in options else next(iter(options))

    def value(self) -> str:
        return self.key

    def set_value(self, key: Any) -> None:
        key = key if key in self.options else str(key)  # (Processor Cores: a number, its options' names text)
        if key in self.options:
            self.key = key

    def tell(self, read: Any) -> dict[str, Any]:
        return self.row({"k": "sel", "v": list(self.options).index(self.key), "o": list(self.options.values())})

    def act(self, what: str, v: Any) -> None:
        if what == "pick":
            key = list(self.options)[int(v)]
            if key != self.key:
                self.key = key
                if self.chosen is not None:
                    self.chosen(key)


class Slider(Row):
    def __init__(
        self,
        text: str,
        value: int,
        ends: tuple[str, str],
        moved: Callable[[int], None],
        released: Callable[[int], None],
        low: int,
        high: int,
    ) -> None:
        super().__init__()
        self.title = text
        self.name, self.ends, self.moved, self.released, self.low, self.high = text, ends, moved, released, low, high
        self.icons: tuple[bool, list[Any]] | None = None  # (the theme they are for, the ends' pictures)
        self.set_value(value)

    def value(self) -> int:
        return self.v

    def set_value(self, value: Any) -> None:
        self.v = max(self.low, min(self.high, int(value)))

    def tell(self, read: Any) -> dict[str, Any]:
        from ..ui import pictures

        night = is_night()
        if self.icons is None or self.icons[0] is not night:
            self.icons = (night, [pictures.glyph(name) for name in self.ends])
        a, b = (read.image(pm) for pm in self.icons[1])
        return self.row({"k": "range", "v": self.v, "lo": self.low, "hi": self.high, "name": self.name, "a": a, "b": b})

    def act(self, what: str, v: Any) -> None:
        if what in ("slide", "up"):
            self.set_value(v)
            (self.moved if what == "slide" else self.released)(self.v)


class Color(Row):
    def __init__(self, text: str, value: Callable[[], str], chosen: Callable[[str], None]) -> None:
        super().__init__(text)
        self.title, self.value, self.chosen = text, value, chosen

    def set_value(self, _v: Any) -> None:  # (read as it is shown)
        pass

    def tell(self, read: Any) -> dict[str, Any]:
        return self.row({"k": "color", "v": self.value()})

    def act(self, what: str, v: Any) -> None:
        if what == "color":
            self.chosen(str(v))


class Info(Row):
    """A name and what it is now. Live Usage changes both, and shows and hides it."""

    waiting = bad = False

    def __init__(self, text: str, detail: str) -> None:
        super().__init__(text)
        self.detail = detail

    @property
    def title(self) -> str:  # type: ignore[override]
        return self.text

    def setText(self, detail: str) -> None:  # noqa: N802
        self.detail = detail

    def setStyleSheet(self, css: str) -> None:  # noqa: N802  (a warning's red)
        self.bad = RED in css

    def set(self, text: str, detail: str, waiting: bool = False) -> None:
        self.text, self.detail, self.waiting = text, detail, waiting

    def tell(self, read: Any) -> dict[str, Any]:
        value = {"k": "val", "t": said(self.detail), **({"bad": True} if self.bad else {})}
        return self.row(*([value] if self.detail else []), w=self.waiting)


class Told(Row):
    """Something to read, in two lines (Change Notes)."""

    def __init__(self, text: str, detail: str) -> None:
        super().__init__(text)
        self.title, self.detail = text, detail

    def tell(self, read: Any) -> dict[str, Any]:
        return self.row(s=said(self.detail))


class Tap(Row):
    """A row that a tap does something with: a page (nav), a choice (check), an action (act)."""

    def __init__(self, k: str, text: str, tapped: Callable[[], Any], icon: str | None = None, **more: Any) -> None:
        super().__init__(text)
        self.k, self.title, self.tapped, self.icon, self.more = k, text, tapped, icon, more

    def kc_tick(self, on: bool) -> None:
        self.more["v"] = bool(on)

    def kc_detail(self, text: str) -> None:
        self.more["d"] = text

    def tell(self, read: Any) -> dict[str, Any]:
        out = {
            "k": self.k,
            "id": self.n,
            "t": (plain if self.k == "act" else said)(self.text),
            "e": self.e,
            **self.more,
        }
        if self.icon:
            from ..ui import icons

            pm = icons.pixmap(self.icon)
            if pm is not None:
                out["i"] = read.image(pm)
        return out

    def act(self, what: str, v: Any) -> None:
        if what == "click":
            self.tapped()


class Drawn(Row):
    """A widget that draws itself (a preview, a graph): its picture. Or one that says what it holds: a palette
    (palettes.Swatches), an order (rtpages.Order). A finger works the widget (webreader.act)."""

    def __init__(self, w: Any, pad: bool = False) -> None:
        super().__init__()
        self.w, self.pad = w, pad
        if hasattr(w, "circle"):
            self.title = w.title
            w.setProperty("kcId", self.n)  # (a search's result is lit by the row's number)

    def tell(self, read: Any) -> dict[str, Any]:
        w = self.w
        if hasattr(w, "options") and hasattr(w, "circle"):
            pairs = [(k, n, c if isinstance(c, tuple) else (c, c)) for k, n, c in w.options]
            return {
                "k": "sws",
                "id": read.id(w),
                "t": w.title,
                "v": w.value(),
                "e": w.isEnabled(),
                "o": [[str(k), n, *c] for k, n, c in pairs],
            }
        if hasattr(w, "kc_order"):
            return {"k": "ord", "id": read.id(w), "o": [list(o) for o in w.kc_order()], "e": w.isEnabled()}
        if self.pad:
            return {**read.picture(w, read.width - 20), "pad": True}
        return read.picture(w, read.width)


# --- a card, a page ----------------------------------------------------------------------------------------


class Card:
    _last_sep: Line | None = None

    def __init__(self, holder: Any) -> None:
        self.holder = holder  # (the widgets that draw themselves are its children, unseen)
        self.rows: list[Row] = []
        self.shown = True
        self.frame = self

    def setVisible(self, on: bool) -> None:  # noqa: N802
        self.shown = bool(on)

    def _add(self, row: Any, pad: bool = False) -> Any:
        if not isinstance(row, Row):
            row.setParent(self.holder)
            row = Drawn(row, pad)
        self._last_sep = row.line = Line() if self.rows else None
        self.rows.append(row)
        return row

    def switch(self, text: str, checked: bool, changed: Callable[[bool], None]) -> Any:
        return self._add(Switch(text, checked, changed))

    def stepper(
        self,
        text: str,
        value: int,
        low: int,
        high: int,
        changed: Callable[[int], None],
        step: int = 1,
        suffix: str = "",
    ) -> Any:
        return self._add(Stepper(text, value, low, high, changed, step, suffix))

    def slider(
        self,
        text: str,
        value: int,
        ends: tuple[str, str],
        moved: Callable[[int], None],
        released: Callable[[int], None],
        _dropped: Any = None,
        low: int = 0,
        high: int = 100,
    ) -> Any:
        """(dropped: the page scrolled instead, which iOS keeps from its own sliders)"""
        return self._add(Slider(text, value, ends, moved, released, low, high))

    def picker(
        self,
        text: str,
        options: dict[str, str],
        current: str,
        _opened: Any = None,
        chosen: Callable[[str], None] | None = None,
    ) -> Any:
        return self._add(Picker(text, options, current, chosen))

    def color(self, text: str, value: Callable[[], str], chosen: Callable[[str], None]) -> Any:
        return self._add(Color(text, value, chosen))

    def picture(self, w: Any) -> None:
        self._add(w, pad=True)

    def info(self, text: str, detail: str) -> Any:
        return self._add(Info(text, detail))

    def figure(self, text: str) -> Any:
        return self.info(text, "")

    def note_row(self, text: str, detail: str) -> Any:
        return self._add(Told(text, detail))

    def check(self, text: str, checked: bool, chosen: Callable[[], None]) -> Any:
        return self._add(Tap("check", text, chosen, v=bool(checked)))

    def nav(
        self, text: str, opened: Callable[[], None], detail: str = "", icon: str | None = None, subtitle: str = ""
    ) -> Any:
        return self._add(
            Tap("nav", text, opened, icon, **({"d": detail} if detail else {}), **({"s": subtitle} if subtitle else {}))
        )

    def action(self, text: str, run: Callable[[], None], danger: bool = False) -> Any:
        return self._add(Tap("act", text, run, x=danger))

    def tell(self, read: Any) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for row in self.rows:
            if not row.shown:
                continue
            read.ids[row.n] = row
            got = row.tell(read)
            read.down += got.get("h", ROW)
            if out and row.line is not None and not row.line.shown:
                got["bare"] = True
            out.append(got)
        return out


class Note:
    def __init__(self, text: str) -> None:
        self.text, self.bad = text, False

    def setText(self, text: str) -> None:  # noqa: N802
        self.text = text

    def setVisible(self, _on: bool) -> None:  # noqa: N802  (one without a text isn't told)
        pass

    def setStyleSheet(self, css: str) -> None:  # noqa: N802
        self.bad = RED in css


class Page:
    """Titles, cards and notes. `scroll` is an empty widget that stands for it among Preferences' tabs."""

    pinned: Card | None = None

    def __init__(self, title: str = "", large: bool = False) -> None:
        from aqt.qt import QWidget

        self.title = title
        self.large = title if large and title else None
        # titles and gaps as they are told, cards, notes, and Anki's page of the same subject (forms.Form: onelist.join)
        self.blocks: list[Any] = [{"k": "h1", "t": said(title)}] if self.large else []
        self.scroll = self.outer = QWidget()
        self.scroll.kc_page = self

    def section(self, title: str = "") -> Card:
        card = Card(self.scroll)
        self.blocks += [{"k": "h2", "t": said(title)} if title else {"k": "gap"}, card]
        return card

    def note(self, text: str) -> Note:
        note = Note(text)
        self.blocks.append(note)
        return note

    def pin_picture(self, w: Any) -> Card:
        """w stays above the part that scrolls. What is returned shows and hides it."""
        self.pinned = Card(self.scroll)
        self.pinned.picture(w)
        return self.pinned

    def finish(self) -> None:
        pass

    def tell(self, read: Any) -> dict[str, Any]:
        out: list[dict[str, Any]] = []
        read.down = 0
        for b in self.blocks:
            if isinstance(b, Card):
                rows = b.tell(read) if b.shown else []
                if rows:
                    out.append({"k": "card", "r": rows})
                else:  # (nor its title)
                    out.pop()
            elif isinstance(b, Note):
                if b.text:
                    out.append({"k": "note", "t": said(b.text), "top": False, "bad": b.bad})
            elif isinstance(b, dict):
                out.append({**b, "first": not out} if b["k"] == "gap" else b)
            else:
                b.tell(read, out)
        pin: dict[str, Any] | None = None
        if self.pinned is not None and self.pinned.shown:
            folded, read.down = bool(settings().get("previews_folded")), 0
            pin = {"f": folded, "r": [] if folded else self.pinned.tell(read)}  # (a folded one isn't drawn)
        return {"key": read.id(self.scroll), "pin": pin, "b": out}

    def moves(self) -> bool:
        """Something on it can change by itself: Live Usage, a page of Anki's or Kioku's (a login, the sync server)."""
        return hasattr(self.scroll, "kc_live") or any(not isinstance(b, dict | Card | Note) for b in self.blocks)
