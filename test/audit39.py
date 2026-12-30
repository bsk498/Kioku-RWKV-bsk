"""Walk every Preferences page and Phone sub-page (and one choice list per
page) in the phone-sized stand-in, save what the screen shows and the whole
scrolling page, and list thin lines found in each.

    python3 audit39.py OUT [light|dark|both]
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39
from aqt.qt import QAbstractScrollArea, QLabel, QPushButton, QRect, QScrollArea

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/audit39"
modes = {"light": [False], "dark": [True], "both": [False, True]}[sys.argv[2] if len(sys.argv) > 2 else "light"]
report = []


def slug(text):
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")[:28]


def row_title(button):
    labels = [l.text() for l in button.findChildren(QLabel) if l.text() and l.text() not in ("›",)]
    return labels[0] if labels else button.text()


for night in modes:
    tag = "dark" if night else "light"
    env = ui39.Env(night=night)
    prefs = env.preferences()
    nav = prefs.kioku_nav
    seen = set()

    def save(name):
        img = env.shot(prefs, f"{tag}-{name}", out)
        page = nav.tabs.currentWidget()
        full = None
        if isinstance(page, QScrollArea) and page.widget() is not None:
            body = page.widget()
            body.resize(page.viewport().width(), max(body.sizeHint().height(), page.viewport().height()))
            env.settle(2)
            full = body.grab().toImage()
            full.save(os.path.join(out, f"{tag}-{name}-full.png"))
        found = ui39.lines(img, QRect(0, 60, ui39.W, 120))
        report.append((tag, name, "bar", found))
        if full is not None:
            report.append((tag, name, "page", ui39.lines(full, None)))

    def visit(path, depth):
        name = "-".join(slug(p) for p in path) or "root"
        if name in seen:
            return
        seen.add(name)
        save(name)
        if depth >= 3:
            return
        page = nav.tabs.currentWidget()
        rows = [b for b in page.findChildren(QPushButton, "kcNav") if b.isVisible()]
        chosen_list = False
        for b in rows:
            title = row_title(b)
            is_picker = b.__class__.__name__ == "PickerRow"
            if is_picker and chosen_list:
                continue  # one choice list per page is enough to look at
            before = nav.tabs.currentIndex()
            b.click()
            env.settle()
            if nav.tabs.currentIndex() != before:
                if is_picker:
                    chosen_list = True
                visit(path + [title], depth + 1)
                nav.back()
                env.settle()

    visit([], 0)
    prefs.close()

with open(os.path.join(out, "lines.txt"), "w") as f:
    for tag, name, where, found in report:
        if found:
            f.write(f"{tag} {name} {where}: {len(found)} lines: {found[:12]}\n")
print("pages:", len({(t, n) for t, n, _w, _f in report}))
print(open(os.path.join(out, "lines.txt")).read()[:6000])
