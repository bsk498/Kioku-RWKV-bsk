class _Hook(list):
    _hooks = property(lambda self: self)
    def __call__(self, *a, **k):
        for f in list(self): f(*a, **k)
main_window_did_init = _Hook(); webview_will_set_content = _Hook(); reviewer_did_show_question = _Hook()
profile_did_open = _Hook(); state_did_change = _Hook()
reviewer_did_show_answer = _Hook(); reviewer_did_answer_card = _Hook()
