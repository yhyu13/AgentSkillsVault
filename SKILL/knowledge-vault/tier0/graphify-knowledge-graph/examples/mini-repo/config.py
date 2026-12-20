DEFAULTS = {"demo": {"title": "Graphify fixture", "enabled": True}}

def load_config(name):
    return DEFAULTS[name].copy()
