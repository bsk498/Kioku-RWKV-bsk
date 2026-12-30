"""Layout check over every Preferences page and Phone sub-page (as audit39
walks them) or every Anki window ui43 makes, phone or iPad size: widgets on
top of each other, text cut short, widgets past their parent's edge.

    python3 audit44.py prefs [light|dark]
    python3 audit44.py windows [light|dark]      (needs KIOKU_REAL, as ui43)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
what = sys.argv[1] if len(sys.argv) > 1 else "prefs"
tag = sys.argv[2] if len(sys.argv) > 2 else "light"
report: dict[str, list[str]] = {}

if what == "prefs":
    import ui39
    from aqt.qt import QLabel, QPushButton
    from overlaps import issues

    env = ui39.Env(night=tag == "dark")
    prefs = env.preferences()
    nav = prefs.kioku_nav
    seen = set()

    def slug(text):
        return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")[:28]

    def row_title(button):
        labels = [lb.text() for lb in button.findChildren(QLabel) if lb.text() and lb.text() != "›"]
        return labels[0] if labels else button.text()

    def visit(path, depth):
        name = "-".join(slug(p) for p in path) or "root"
        if name in seen:
            return
        seen.add(name)
        page = nav.tabs.currentWidget()
        body = page.widget() if hasattr(page, "widget") and callable(page.widget) and page.widget() else page
        report[name] = issues(prefs)
        if depth >= 3:
            return
        rows = [b for b in page.findChildren(QPushButton, "kcNav") if b.isVisible()]
        for b in rows:
            title = row_title(b)
            if b.__class__.__name__ == "PickerRow":
                continue
            before = nav.tabs.currentIndex()
            b.click()
            env.settle()
            if nav.tabs.currentIndex() != before:
                visit(path + [title], depth + 1)
                nav.back()
                env.settle()

    visit([], 0)
else:
    sys.argv = [sys.argv[0], "/tmp/audit44-shots", tag, "none"]
    import ui43
    from aqt.qt import QDialog
    from overlaps import issues

    QDialog.exec = lambda self: self.show()
    for name, make in ui43.NAMES.items():
        try:
            w = make()
        except Exception as e:  # noqa: BLE001
            report[name] = [f"(not made here: {type(e).__name__}: {e})"]
            continue
        if w is None:
            continue
        w.show()
        ui43.env.settle(10)
        report[name] = issues(w)
        try:
            w.close()
        except Exception:
            pass
        ui43.env.settle()

total = 0
for name, lines in report.items():
    for line in lines:
        print(f"{name}: {line}")
        total += 1
print(f"{what} {tag} {os.environ.get('UI39_SCREEN', 'phone')}: {len(report)} screens, {total} problems")
