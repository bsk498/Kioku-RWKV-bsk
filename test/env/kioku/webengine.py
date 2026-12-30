class QWebEngineView:  # stand-in; tests subclass it
    pass
class _Order:
    def __init__(self): self.window = None
    def front(self): return self.window
_window_order = _Order()
