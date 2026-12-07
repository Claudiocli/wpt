"""Minimal fake of Kodi's xbmc module for tests."""
LOGDEBUG, LOGINFO, LOGWARNING, LOGERROR = 0, 1, 2, 3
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


def executebuiltin(cmd, wait=False):
    builtins.append(cmd)


class Monitor(object):
    def abortRequested(self):
        return True

    def waitForAbort(self, timeout=0):
        return True
