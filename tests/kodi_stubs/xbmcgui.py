NOTIFICATION_INFO, NOTIFICATION_WARNING, NOTIFICATION_ERROR = "info", "warning", "error"
INPUT_ALPHANUM = 0
notifications = []
yesno_answers = []
textviews = []
oks = []
select_answers = []
selects = []
input_answers = []


class ListItem(object):
    def __init__(self, label="", label2="", path="", offscreen=False):
        self.label = label
        self.path = path
        self.art = {}
        self.properties = {}
        self.info = {}
        self.context = []
        self.mime = None
        self.content_lookup = True

    def setArt(self, art):
        self.art.update(art)

    def setProperty(self, key, value):
        self.properties[key] = value

    def getProperty(self, key):
        return self.properties.get(key, "")

    def setInfo(self, kind, info):
        self.info.update(info)

    def addContextMenuItems(self, items):
        self.context.extend(items)

    def setPath(self, path):
        self.path = path

    def getPath(self):
        return self.path

    def setMimeType(self, mime):
        self.mime = mime

    def setContentLookup(self, value):
        self.content_lookup = value

    def getLabel(self):
        return self.label


class Dialog(object):
    def notification(self, heading, message, icon="", time=5000, sound=True):
        notifications.append((message, icon))

    def input(self, heading, defaultt="", type=INPUT_ALPHANUM, option=0, autoclose=0):
        return input_answers.pop(0) if input_answers else ""


    def yesno(self, heading, message, *args, **kwargs):
        return yesno_answers.pop(0) if yesno_answers else False

    def select(self, heading, options, autoclose=0, preselect=-1, useDetails=False):
        selects.append((heading, list(options), preselect))
        return select_answers.pop(0) if select_answers else -1

    def multiselect(self, heading, options, autoclose=0, preselect=None, useDetails=False):
        selects.append((heading, list(options), preselect))
        return select_answers.pop(0) if select_answers else None

    def ok(self, heading, message):
        oks.append(message)
        return True

    def textviewer(self, heading, text, usemono=False):
        textviews.append((heading, text))


class DialogProgressBG(object):
    def create(self, heading, message=""):
        pass

    def update(self, percent=0, heading="", message=""):
        pass

    def close(self):
        pass


ACTION_MOVE_LEFT, ACTION_MOVE_RIGHT, ACTION_MOVE_UP, ACTION_MOVE_DOWN = 1, 2, 3, 4
ACTION_SELECT_ITEM, ACTION_PREVIOUS_MENU, ACTION_NAV_BACK = 7, 10, 92
windows = []


class Action(object):
    def __init__(self, action_id):
        self.action_id = action_id

    def getId(self):
        return self.action_id


class _Control(object):
    def __init__(self, x, y, w, h, *args, **kwargs):
        self.x, self.y, self.label = x, y, args[0] if args and isinstance(args[0], str) and kwargs.get("textColor") else ""
        self.kwargs = kwargs

    def setLabel(self, label):
        self.label = label

    def setPosition(self, x, y):
        self.x, self.y = x, y


class ControlImage(_Control):
    pass


class ControlLabel(_Control):
    def __init__(self, x, y, w, h, label="", **kwargs):
        _Control.__init__(self, x, y, w, h, **kwargs)
        self.label = label


class Window(object):
    def __init__(self, *args):
        self.controls, self.closed, self.shown = [], False, False
        windows.append(self)

    def addControl(self, control):
        self.controls.append(control)

    def doModal(self):
        self.shown = True

    def close(self):
        self.closed = True
