from PyQt6.QtCore import QEvent, QObject, Qt

class QWidget:
    pass


class QTimer:
    pending = []
    @staticmethod
    def singleShot(ms, fn):
        QTimer.pending.append((ms, fn))
    @staticmethod
    def run():
        n = 0
        while QTimer.pending:
            ms, fn = QTimer.pending.pop(0)
            fn(); n += 1
        return n

class _App:
    state = Qt.ApplicationState.ApplicationActive
    active = None
    def applicationState(self): return self.state
    class _Sig:
        def __init__(self): self.slots = []
        def connect(self, f): self.slots.append(f)
        def emit(self, *a):
            for f in list(self.slots): f(*a)
    applicationStateChanged = _Sig()
    focusWindowChanged = _Sig()

class QApplication:
    app = _App()
    @staticmethod
    def instance(): return QApplication.app
    @staticmethod
    def activeWindow(): return QApplication.app.active

class QGuiApplication(QApplication):
    @staticmethod
    def applicationState(): return QApplication.app.state
