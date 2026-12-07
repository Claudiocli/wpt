#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Build installable ZIPs: dist/<addon id>-<version>.zip

Usage: python3 tools/build_zip.py [addon folder ...]   (default: plugin.video.worldtv)
In Kodi: Add-ons > Install from zip file.
"""

import os
import re
import sys
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIP_DIRS = {"__pycache__", ".pytest_cache"}
SKIP_EXT = {".pyc", ".pyo"}


def addon_info(src):
    with open(os.path.join(src, "addon.xml"), encoding="utf-8") as handle:
        text = handle.read()
    addon_id = re.search(r'<addon[^>]*\sid="([^"]+)"', text).group(1)
    version = re.search(r'<addon[^>]*\sversion="([^"]+)"', text).group(1)
    return addon_id, version


def build(src, dist):
    src = os.path.abspath(src)
    addon_id, version = addon_info(src)
    os.makedirs(dist, exist_ok=True)
    target = os.path.join(dist, "%s-%s.zip" % (addon_id, version))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for folder, dirs, files in os.walk(src):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                if os.path.splitext(name)[1] in SKIP_EXT:
                    continue
                path = os.path.join(folder, name)
                info = zipfile.ZipInfo(os.path.join(addon_id, os.path.relpath(path, src)),
                                       date_time=(2020, 1, 1, 0, 0, 0))  # reproducible zips
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                with open(path, "rb") as handle:
                    archive.writestr(info, handle.read())
    return target


def main():
    for folder in sys.argv[1:] or ["plugin.video.worldtv"]:
        print(build(os.path.join(ROOT, folder), os.path.join(ROOT, "dist")))


if __name__ == "__main__":
    main()
