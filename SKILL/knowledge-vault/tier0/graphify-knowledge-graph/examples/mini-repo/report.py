def build_report(settings):
    if not settings.get("enabled"):
        return "disabled"
    return settings["title"]
