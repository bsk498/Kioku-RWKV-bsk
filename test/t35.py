"""-35: no box around Kioku's title bar buttons under Anki's own app style
sheet (rendered offscreen, pixels compared), and the RWKV core setting."""
import os, sys, tempfile, types

import paths

paths.fakes(real_aqt=True)
import anki.lang
anki.lang.set_lang("en_US")
import aqt
from aqt.qt import QApplication, QColor, QDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy, Qt, QWidget
from aqt.theme import theme_manager

app = QApplication.instance() or QApplication([])
from kioku import custom
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import fastpb
from kioku.custom.rwkv import rwkvcores
from kioku.custom.ui import menus, sheets

meta = {custom.config.KEY: {}}
aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta=meta, minimalist_mode=lambda: False, reduce_motion=lambda: False), app=app)
custom.core.start._backend_ready = True
out = sys.argv[1] if len(sys.argv) > 1 else None

def title_bar(window):
    """Kioku's TitleBar, as kioku/windows.py builds it."""
    bar = QWidget(window); bar.setObjectName(sheets.TITLE_BAR); bar.setAutoFillBackground(True)
    close = QPushButton("‹ Back", bar); close.setFlat(True); close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    f = close.font(); f.setBold(True); close.setFont(f)
    title = QLabel("Deck Options", bar); title.setAlignment(Qt.AlignmentFlag.AlignCenter)
    title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    right = QWidget(bar); QHBoxLayout(right).setContentsMargins(0, 0, 0, 0)
    action = QPushButton("Save", right); action.setFlat(True); right.layout().addWidget(action)
    lay = QHBoxLayout(bar); lay.setContentsMargins(8, 0, 8, 0)
    lay.addWidget(close); lay.addWidget(title, 1); lay.addWidget(right)
    bar.setGeometry(0, 0, window.width(), 44)
    return bar, close, action

def box_pixels(image, rect, background):
    """Pixels on the button's outline (2 px in from its edge) that differ from the bar's background."""
    r = rect.adjusted(2, 2, -3, -3)
    edge = [(x, y) for x in range(r.left(), r.right() + 1, 3) for y in (r.top(), r.bottom())]
    edge += [(x, y) for y in range(r.top(), r.bottom() + 1, 3) for x in (r.left(), r.right())]
    return sum(1 for x, y in edge if QColor(image.pixel(x, y)) != background)

def render(kit, night, state):
    from aqt.theme import Theme, WidgetStyle
    aqt.mw.pm.theme = lambda: Theme.DARK if night else Theme.LIGHT
    aqt.mw.pm.get_widget_style = lambda: WidgetStyle.ANKI
    meta[custom.config.KEY] = {"enabled": kit}
    hooks = aqt.gui_hooks.style_did_init
    saved = list(hooks._hooks); hooks._hooks[:] = [menus._style]
    try:
        theme_manager.night_mode = night
        theme_manager._apply_palette(app)
        theme_manager._apply_style(app)                 # Anki's own app style sheet, plus the kit's filter
    finally:
        hooks._hooks[:] = saved
    win = QDialog(); win.resize(393, 200)
    bar, close, action = title_bar(win)
    if state == "default":
        close.setAutoDefault(True); close.setDefault(True)
    win.show(); app.processEvents()
    if state == "hover":
        from aqt.qt import QEvent, QEnterEvent, QPointF
        close.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, True)
        app.sendEvent(close, QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5))); close.update()
    app.processEvents()
    image = bar.grab().toImage()
    background = QColor(image.pixel(bar.width() // 2, 3))
    found = (box_pixels(image, close.geometry(), background), box_pixels(image, action.parentWidget().geometry(), background))
    if out:
        image.save(os.path.join(out, f"bar-{'kit' if kit else 'stock'}-{'dark' if night else 'light'}-{state}.png"))
    win.close()
    return found

seen_box = False
for night in (False, True):
    for state in ("plain", "hover", "default"):
        stock, kit = render(False, night, state), render(True, night, state)
        seen_box = seen_box or stock[0] > 0
        assert kit == (0, 0), (night, state, kit)
        print(f"{'dark' if night else 'light'} {state:8s}: outline pixels off the bar's colour: Back {stock[0]:3d} -> {kit[0]}, action {stock[1]:3d} -> {kit[1]}")
assert seen_box, "expected Anki's own style to draw a box somewhere (else this test shows nothing)"
assert sheets.TITLE_BAR == open(os.path.join(paths.need_app(), "app", "kioku", "windows.py")).read().split('BAR_PROPERTY = "')[1].split('"')[0]

# RWKV cores: the file in Documents is what a start reads; the setting and the file follow each other
d = tempfile.mkdtemp()
os.environ.pop(rwkvcores.ENV, None)
rwkvcores.choose(d)
assert rwkvcores.ENV not in os.environ and rwkvcores._asked == 0 and "all cores" in rwkvcores.status()
rwkvcores.set_threads(2)
assert open(os.path.join(d, rwkvcores.FILE)).read() == "2" and rwkvcores.ENV not in os.environ   # not before the next start
rwkvcores._asked = 0; rwkvcores.choose(d)
assert os.environ[rwkvcores.ENV] == "2" and rwkvcores._asked == 2
meta[custom.config.KEY] = {"rwkv_threads": "2"}
assert rwkvcores.status() == "Now: 2 threads."
meta[custom.config.KEY] = {"rwkv_threads": "0"}
assert rwkvcores.status() == "Now: 2 threads. From the next start: all cores."
rwkvcores._started()                               # the file follows the setting
assert not os.path.exists(os.path.join(d, rwkvcores.FILE))
open(os.path.join(d, rwkvcores.FILE), "w").write("17")      # nonsense in the file: ignored
os.environ.pop(rwkvcores.ENV); rwkvcores._asked = 0; rwkvcores.choose(d)
assert rwkvcores.ENV not in os.environ
# the app's early hook calls it
os.remove(os.path.join(d, rwkvcores.FILE)); rwkvcores._documents = d; rwkvcores.set_threads(3)
custom.before_anki(d)
assert os.environ[rwkvcores.ENV] == "3"
os.environ.pop(rwkvcores.ENV)
print("t35: ok")
