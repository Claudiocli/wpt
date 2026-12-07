#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Build the Kodi repository in repo/ (served from GitHub).

    python3 tools/build_repo.py

For every add-on folder listed in ADDONS it writes
    repo/<id>/<id>-<version>.zip      the installable zip (+ .sha256 checksum)
    repo/<id>/addon.xml, icon, fanart  shown by Kodi while browsing
and then repo/addons.xml + addons.xml.md5 (Kodi checks the md5 to find
updates) and repo/index.html (lets Kodi browse the folder as a file source).

To publish an update: raise the version in plugin.video.worldtv/addon.xml,
run this script, commit and push. Kodi updates the add-on by itself.
"""

import hashlib
import os
import re
import shutil

from build_zip import ROOT, addon_info, build

ADDONS = ["plugin.video.worldtv", "repository.worldtv"]
REPO = os.path.join(ROOT, "repo")


def addon_xml_body(src):
    with open(os.path.join(src, "addon.xml"), encoding="utf-8") as handle:
        text = handle.read()
    return re.sub(r"^<\?xml[^>]*\?>\s*", "", text).strip()


def asset_paths(src):
    with open(os.path.join(src, "addon.xml"), encoding="utf-8") as handle:
        text = handle.read()
    return re.findall(r"<(?:icon|fanart)>([^<]+)</", text)


def main():
    if os.path.isdir(REPO):
        shutil.rmtree(REPO)
    os.makedirs(REPO)
    bodies, links = [], []
    for folder in ADDONS:
        src = os.path.join(ROOT, folder)
        addon_id, version = addon_info(src)
        target_dir = os.path.join(REPO, addon_id)
        zip_path = build(src, target_dir)
        # Kodi checks every downloaded zip against <zip>.sha256 (see <hashes>)
        with open(zip_path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        with open(zip_path + ".sha256", "w", encoding="ascii", newline="\n") as handle:
            handle.write(digest)
        shutil.copy(os.path.join(src, "addon.xml"), target_dir)
        for asset in asset_paths(src):
            dest = os.path.join(target_dir, asset)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy(os.path.join(src, asset), dest)
        bodies.append(addon_xml_body(src))
        links.append("%s/%s" % (addon_id, os.path.basename(zip_path)))
        print("%s %s" % (addon_id, version))

    addons_xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n%s\n</addons>\n' % (
        "\n".join(bodies))
    with open(os.path.join(REPO, "addons.xml"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(addons_xml)
    with open(os.path.join(REPO, "addons.xml.md5"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(hashlib.md5(addons_xml.encode("utf-8")).hexdigest())

    # Plain directory-style listing: Kodi's file manager can browse it as a source.
    repo_zip = [l for l in links if l.startswith("repository.")][0]
    html = ["<!DOCTYPE html>", "<html><head><meta charset='utf-8'><title>World TV</title></head><body>",
            "<h1>World TV - Kodi repository</h1>",
            '<a href="%s">%s</a><br>' % (repo_zip.split("/")[-1], repo_zip.split("/")[-1])]
    html.extend('<a href="%s">%s</a><br>' % (l, l) for l in links)
    html.append("</body></html>")
    with open(os.path.join(REPO, "index.html"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(html) + "\n")
    # a copy of the repository zip at the top level, easy to reach from a browser or Downloader
    shutil.copy(os.path.join(REPO, repo_zip), REPO)
    print("repo/ ready")


if __name__ == "__main__":
    main()
