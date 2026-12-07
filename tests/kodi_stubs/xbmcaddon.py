"""Fake xbmcaddon: settings/info come from module-level dicts set by tests."""
info = {"id": "plugin.video.worldtv", "name": "World TV", "path": "", "profile": ""}
settings = {}
opened_settings = []


_STRINGS = {}


def _english():
    if not _STRINGS:
        import os
        import re
        po = os.path.join(info["path"], "resources", "language", "resource.language.en_gb", "strings.po")
        with open(po, encoding="utf-8") as handle:
            for sid, msgid in re.findall(r'msgctxt "#(\d+)"\nmsgid "(.*)"', handle.read()):
                _STRINGS[int(sid)] = msgid
    return _STRINGS


import re  # noqa: E402


class Addon(object):
    def __init__(self, addon_id=None):
        pass

    def getAddonInfo(self, key):
        return info.get(key, "")

    def getLocalizedString(self, sid):
        # "#<id>", plus the placeholders of the real English string, so that
        # formatting in the add-on is exercised
        text = _english().get(sid, "")
        named = re.findall(r"\{\w+\}", text)
        return "#%d" % sid + "".join(" %d" for _ in range(text.count("%d"))) + "".join(" " + n for n in named)

    def getSetting(self, key):
        value = settings.get(key, "")
        if isinstance(value, bool):
            return "true" if value else "false"
        return str(value)

    def getSettingString(self, key):
        return str(settings.get(key, ""))

    def getSettingBool(self, key):
        if key not in settings:
            raise TypeError("unknown setting")
        return bool(settings[key])

    def getSettingInt(self, key):
        if key not in settings:
            raise TypeError("unknown setting")
        return int(settings[key])

    def setSetting(self, key, value):
        settings[key] = value == "true" if value in ("true", "false") else value

    def openSettings(self):
        opened_settings.append(True)
