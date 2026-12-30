"""Every Settings page as the phone draws it (3 pixels a point), and each rounded box in it looked at corner by
corner: what is drawn square where it should be round.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 UI39_DPR=3 python3 corners39.py OUT [light|dark]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("UI39_SCREEN", "393x852")
os.environ.setdefault("UI39_SAFE", "59,34")
os.environ.setdefault("UI39_DPR", "3")
import ui39  # noqa: E402
from aqt.qt import QFrame, QGroupBox, QLabel, QPoint, QPushButton, QScrollArea, QWidget  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/corners39"
night = len(sys.argv) > 2 and sys.argv[2] == "dark"
os.makedirs(out, exist_ok=True)
env = ui39.Env(night=night, settings={"text_size": os.environ.get("KC_TEXT", "85")})
prefs = env.preferences()
prefs.show()
env.settle()
nav = prefs.kioku_nav
D = int(float(os.environ["UI39_DPR"]))
found, seen = [], set()


def rgb(img, x, y):
    c = img.pixel(max(0, min(img.width() - 1, x)), max(0, min(img.height() - 1, y)))
    return (c >> 16) & 255, (c >> 8) & 255, c & 255


def near(a, b, k=6):
    return all(abs(i - j) <= k for i, j in zip(a, b))


def squares(img, at, w, h, corners="tl tr bl br"):
    """Which corners of the box at `at` (points) are filled to their very end."""
    x0, y0, x1, y1 = at.x() * D, at.y() * D, (at.x() + w) * D - 1, (at.y() + h) * D - 1
    inside = {"tl": (x0 + 40 * D, y0 + 1), "tr": (x1 - 40 * D, y0 + 1), "bl": (x0 + 40 * D, y1 - 1), "br": (x1 - 40 * D, y1 - 1)}
    ends = {"tl": (x0 + 1, y0 + 1), "tr": (x1 - 1, y0 + 1), "bl": (x0 + 1, y1 - 1), "br": (x1 - 1, y1 - 1)}
    return [k for k in corners.split() if near(rgb(img, *inside[k]), rgb(img, *ends[k]))]


def look(name, body):
    img = body.grab().toImage()
    assert img.width() == body.width() * D, (img.size(), body.size())
    img.save(os.path.join(out, f"{name}.png"))
    for w in body.findChildren(QWidget):
        if not w.isVisibleTo(body) or w.width() < 60:
            continue
        card = w.objectName() == "kcCard" and isinstance(w, QFrame)
        group = isinstance(w, QGroupBox) and not w.property("kcEmpty")
        if card or group:
            at = w.mapTo(body, QPoint(0, 0))
            top = 0
            if group:  # (its card starts under its title)
                top = w.contentsRect().top()
            bad = squares(img, QPoint(at.x(), at.y() + top), w.width(), w.height() - top)
            if bad:
                found.append((name, "card", w.width(), w.height() - top, bad))


def visit(path, depth):
    name = "-".join(p.lower().replace(" ", "_").replace("/", "_") for p in path) or "root"
    if name in seen:
        return
    seen.add(name)
    page = nav.tabs.currentWidget()
    area = page if isinstance(page, QScrollArea) else page.findChild(QScrollArea)
    look(name, area.widget() if area is not None and area.widget() is not None else page)
    if depth >= 3:
        return
    for b in [b for b in page.findChildren(QPushButton, "kcNav") if b.isVisible()]:
        title = next((x.text() for x in b.findChildren(QLabel) if x.text()), b.text())
        before = nav.tabs.currentIndex()
        if b.__class__.__name__ == "PickerRow":
            continue
        b.click()
        env.settle()
        if nav.tabs.currentIndex() != before:
            visit(path + [title], depth + 1)
            nav.back()
            env.settle()


visit([], 0)
print(len(seen), "pages:", ", ".join(sorted(seen)))
for f in found:
    print("SQUARE", f)
print("square corners:", len(found))
sys.stdout.flush()
os._exit(0)
