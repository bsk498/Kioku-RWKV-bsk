_views = {}
class KiokuNavigationDelegate: pass
def prop(obj, name):
    value = getattr(obj, name)
    return value() if callable(value) else value
