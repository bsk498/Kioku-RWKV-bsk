"""One of Anki's or Kioku's own pages in Settings, read as rows.

Their widgets stay as they were made, since their code fills them in and saves from them, and are read as the rows that
adopt.adopt_page would make of them: a setting that a new build adds is a row by itself. A page with something no row
can stand for (a web view) has no Form and is shown as it is.
"""

from __future__ import annotations

import re
from typing import Any

from aqt.qt import QCheckBox, QComboBox, QLabel, QLineEdit, QPushButton, QScrollArea

from ..core.state import unmarked
from ..ui import adoptplan, fit
from .rows import Row, plain, said


class Theirs(Row):
    """A row of theirs: the widgets adopt.py would put in it, in its order."""

    def __init__(self, members: list[Any], top: Any) -> None:
        super().__init__()
        self.members, self.top = members, top
        self.name: Any = None  # the label or the check box whose text names the row
        self.rest = list(members)
        checks = [w for w in members if isinstance(w, QCheckBox)]
        if checks:
            check = self.name = checks[0]
            self.rest.remove(check)
            for w in self.rest:
                if isinstance(w, QLabel) and getattr(w, "_button", None) is check:  # (Kioku's wrapped text for it)
                    self.name = w
                    self.rest.remove(w)
                    break
            self.rest.append(check)
        elif len(members) > 1:
            self.name = next((w for w in members if isinstance(w, QLabel)), None)
            if self.name is not None:
                self.rest.remove(self.name)
            buttons = [w for w in self.rest if isinstance(w, QPushButton)]
            edits = [w for w in self.rest if isinstance(w, QLineEdit)]
            if self.name is None and len(self.rest) == 2 and buttons and edits:  # (a button that names its field)
                self.rest = [buttons[0], edits[0]]
            # an empty field shows where to type
            for edit in edits + [w.lineEdit() for w in self.rest if isinstance(w, QComboBox) and w.isEditable()]:
                if edit is None or edit.placeholderText():
                    continue
                if self.name is None and len(self.rest) == 2 and buttons:
                    edit.setPlaceholderText(unmarked(buttons[0].text()))
                elif self.name is not None and not fit.stacks(self.name, self.rest):
                    edit.setPlaceholderText(plain(self.called()))

    def called(self, w: Any = None) -> str:
        """The row's name (w's, when the label that names it is hidden)."""
        w = self.name if w is None else w
        if isinstance(w, QCheckBox):  # (adopt.py moves its text to a label)
            return said(unmarked(w.property("kcText") or w.text()).rstrip(":").rstrip())
        text = w.text().rstrip(":").rstrip()
        bold = re.fullmatch(r"\s*<b>([^<>]*)</b>", text)
        text = bold.group(1).strip().rstrip(":").strip() if bold else said(text)
        return unmarked(text) if w.buddy() is not None else text

    def seen(self) -> list[Any]:
        return [w for w in self.members if w.isVisibleTo(self.top)]

    def tell(self, read: Any) -> dict[str, Any] | None:
        seen = self.seen()
        if not seen:
            return None
        read.ids[self.n] = self
        if len(self.members) == 1 and isinstance(seen[0], QPushButton):
            w = seen[0]
            return {
                "k": "act",
                "id": self.n,
                "t": plain(w.text().replace("\u2068", "").replace("\u2069", "")),
                "e": w.isEnabled(),
                "x": False,
            }
        name = self.name if isinstance(self.name, QCheckBox) or any(w is self.name for w in seen) else None
        rest = [w for w in self.rest if any(w is s for s in seen)]
        if name is None:
            name = next((w for w in rest if isinstance(w, QLabel)), None)
            rest = [w for w in rest if w is not name]
        if not rest and name is not None:
            return {
                "k": "say",
                "id": self.n,
                "t": read.label(name) if len(self.members) == 1 else self.called(name),
                "e": True,
            }
        controls = [c for c in (read.control(w) for w in rest) if c is not None]
        return {
            "k": "row",
            "id": self.n,
            "t": "" if name is None else self.called(name),
            "e": not controls or any(c["e"] for c in controls),
            "c": controls,
        }

    def act(self, what: str, v: Any) -> None:
        if what == "click" and self.members[0].isEnabled():
            self.members[0].click()


class Form:
    """One of Anki's or Kioku's own pages, read as rows."""

    def __init__(self, body: Any, plan: list[tuple[str, Any]]) -> None:
        self.body = body
        # (its group box or None, that one's title, the rows, the notes under them, whether these are the page's own)
        self.parts: list[tuple[Any, str, list[Theirs], list[Any], bool]] = []

        def part(group: Any, rows: list[list[Any]], own: bool = False) -> None:
            notes = [r for r in rows if own or adoptplan.explanation(r)]
            made = [Theirs(r, group or body) for row in rows if row not in notes for r in adoptplan.split_row(row)]
            title = "" if group is None else group.title() if body.property("kcAdopted") else unmarked(group.title())
            self.parts.append((group, title, made, [r[0] for r in notes], own))

        loose: list[list[Any]] = []

        def flush() -> None:
            if loose:
                part(None, list(loose), all(len(r) == 1 and isinstance(r[0], QLabel) for r in loose))
                loose.clear()

        for kind, data in plan:
            if kind == "group":
                flush()
                part(*data)
            else:
                loose.append(data)
        flush()

    @staticmethod
    def of(page: Any) -> Form | None:
        """The page's (it may be in a scroll area). None: something on it can't be a row."""
        body = page.widget() if isinstance(page, QScrollArea) else page
        if body is None:
            return None
        form = getattr(body, "kc_form", None)
        if form is None:
            plan = getattr(body, "kc_plan", None)  # (adopt_page's, whose cards these widgets are in by now)
            if plan is None:
                plan = adoptplan.plan_page(body)
            form = body.kc_form = Form(body, plan) if plan is not None else False
        return form or None

    def tell(self, read: Any, out: list[dict[str, Any]]) -> None:
        for group, title, rows, notes, own in self.parts:
            if group is not None and group.isHidden():
                continue
            got = [r for r in (row.tell(read) for row in rows) if r is not None]
            if got:
                gap = {"k": "gap"} if group is not None else {"k": "gap", "first": not out}
                out += [{"k": "h2", "t": title} if title else gap, {"k": "card", "r": got}]
            for w in notes:
                if w.text() and w.isVisibleTo(self.body):
                    out.append({"k": "note", "t": read.label(w), "top": own, "bad": "#ff453a" in w.styleSheet()})

    def found(self) -> list[tuple[str, str, Any]]:
        """For the search: (a group's title, a name in it, its row); a note is the page's."""
        out: list[tuple[str, str, Any]] = []
        for group, title, rows, notes, own in self.parts:
            if group is not None and group.isHidden():
                continue
            for row in rows:
                seen = row.seen()
                if seen and row.name is not None:
                    out.append((title, row.called(), row))
                    out += [
                        (title, w.text(), row) for w in row.rest if isinstance(w, QLabel) and any(w is s for s in seen)
                    ]
            if not own:
                out += [("", w.text(), None) for w in notes if w.isVisibleTo(self.body)]
        return out
