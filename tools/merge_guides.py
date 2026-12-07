#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Merge the XMLTV guides of several passes into one file.

    python3 tools/merge_guides.py --out build/guide.xml build/guide1.xml build/guide2.xml

Missing files are skipped (a pass whose download failed). A channel is
written once; programmes are taken only from the first guide that has
programmes for that channel, so nothing is duplicated.
"""

import argparse
import os
import xml.etree.ElementTree as ET


def merge(paths, out):
    channels, programmes, owner = {}, [], {}
    for index, path in enumerate(p for p in paths if os.path.isfile(p)):
        for _, elem in ET.iterparse(path, events=("end",)):
            if elem.tag == "channel":
                channels.setdefault(elem.get("id"), ET.tostring(elem, encoding="unicode").strip())
            elif elem.tag == "programme":
                cid = elem.get("channel")
                if owner.setdefault(cid, index) == index:
                    programmes.append(ET.tostring(elem, encoding="unicode").strip())
                elem.clear()
    with open(out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write('<?xml version="1.0" encoding="UTF-8"?>\n<tv>\n')
        for text in list(channels.values()) + programmes:
            handle.write("  %s\n" % text)
        handle.write("</tv>\n")
    return len(channels), len(programmes)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("guides", nargs="+")
    args = parser.parse_args(argv)
    print("merged: %d channels, %d programmes" % merge(args.guides, args.out))


if __name__ == "__main__":
    main()
