"""Minimal fake of Kodi's xbmc module for tests."""
import json

LOGDEBUG, LOGINFO, LOGWARNING, LOGERROR = 0, 1, 2, 3
ISO_639_1 = 0
language = ["en"]
logs = []
builtins = []
cond_visibility = {"System.HasAddon(inputstream.adaptive)": True}
info_labels = {"System.BuildVersion": "21.1 (21.1.0) Git:20240818-xxx"}


def log(msg, level=LOGDEBUG):
    logs.append((level, msg))


def getInfoLabel(label):
    return info_labels.get(label, "")


def getCondVisibility(cond):
    return cond_visibility.get(cond, False)


# installed add-ons: id -> {"name", "enabled", "type"}
addons = {}


def executebuiltin(cmd, wait=False):
    builtins.append(cmd)
    if cmd.startswith("InstallAddon("):
        addon_id = cmd[len("InstallAddon("):-1]
        addons[addon_id] = {"name": addon_id, "enabled": True, "type": "xbmc.pvrclient"}
        cond_visibility["System.HasAddon(%s)" % addon_id] = True


def executeJSONRPC(request):
    req = json.loads(request)
    method, params = req["method"], req.get("params", {})
    if method == "Addons.GetAddons":
        found = [{"addonid": i, "name": a["name"]} for i, a in sorted(addons.items())
                 if a["type"] == params.get("type") and a["enabled"] == params.get("enabled", a["enabled"])]
        return json.dumps({"id": 1, "jsonrpc": "2.0", "result": {"addons": found} if found else {}})
    if method == "Addons.SetAddonEnabled":
        if params["addonid"] not in addons:
            return json.dumps({"id": 1, "jsonrpc": "2.0", "error": {"code": -32602}})
        addons[params["addonid"]]["enabled"] = params["enabled"]
        return json.dumps({"id": 1, "jsonrpc": "2.0", "result": "OK"})
    raise NotImplementedError(method)


def sleep(ms):
    pass


class Monitor(object):
    def abortRequested(self):
        return True

    def waitForAbort(self, timeout=0):
        return True


def getLanguage(fmt=None, region=False):
    return language[0]
