SORT_METHOD_UNSORTED, SORT_METHOD_LABEL_IGNORE_THE = 0, 2
directory = {"items": [], "succeeded": None, "content": None}
resolved = {}


def reset():
    directory.update(items=[], succeeded=None, content=None)
    resolved.clear()


def addDirectoryItems(handle, items, total=0):
    directory["items"].extend(items)
    return True


def setContent(handle, content):
    directory["content"] = content


def addSortMethod(handle, method, label2Mask=""):
    pass


def endOfDirectory(handle, succeeded=True, updateListing=False, cacheToDisc=True):
    directory["succeeded"] = succeeded


def setResolvedUrl(handle, succeeded, listitem):
    resolved.update(succeeded=succeeded, item=listitem)
