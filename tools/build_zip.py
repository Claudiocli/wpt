#!/usr/bin/env python3
"""Build the installable ZIP: dist/plugin.video.worldtv-<version>.zip

In Kodi: Add-ons > Install from zip file.
"""

import os
import re
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ADDON_ID = "plugin.video.worldtv"
SRC = os.path.join(ROOT, ADDON_ID)
SKIP_DIRS = {"__pycache__", ".pytest_cache"}
SKIP_EXT = {".pyc", ".pyo"}


def version():
    with open(os.path.join(SRC, "addon.xml"), encoding="utf-8") as handle:
        text = handle.read()
    match = re.search(r'<addon[^>]*\sversion="([^"]+)"', text)
    return match.group(1)


def main():
    dist = os.path.join(ROOT, "dist")
    os.makedirs(dist, exist_ok=True)
    target = os.path.join(dist, "%s-%s.zip" % (ADDON_ID, version()))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for folder, dirs, files in os.walk(SRC):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                if os.path.splitext(name)[1] in SKIP_EXT:
                    continue
                path = os.path.join(folder, name)
                archive.write(path, os.path.join(ADDON_ID, os.path.relpath(path, SRC)))
    print(target)


if __name__ == "__main__":
    main()
