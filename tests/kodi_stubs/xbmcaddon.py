"""Fake xbmcaddon: settings/info come from module-level dicts set by tests."""
info = {"id": "plugin.video.worldtv", "name": "World TV", "path": "", "profile": ""}
settings = {}
opened_settings = []


class Addon(object):
    def __init__(self, addon_id=None):
        pass

    def getAddonInfo(self, key):
        return info.get(key, "")

    def getLocalizedString(self, sid):
        return "#%d" % sid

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

    def openSettings(self):
        opened_settings.append(True)
