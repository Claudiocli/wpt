#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Check a downloaded XMLTV guide before publishing it.

    python3 tools/check_guide.py build/guide.xml [--min-programmes 100]

Exits with an error when the guide is broken or almost empty, so that the
workflow keeps the previous published guide instead of replacing it.
"""

import argparse
import sys
import xml.etree.ElementTree as ET


def stats(path):
    channels, programmes, with_programmes = 0, 0, set()
    for _, elem in ET.iterparse(path, events=("end",)):
        if elem.tag == "channel":
            channels += 1
            elem.clear()
        elif elem.tag == "programme":
            programmes += 1
            with_programmes.add(elem.get("channel"))
            elem.clear()
    return channels, programmes, len(with_programmes)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--min-programmes", type=int, default=100)
    args = parser.parse_args(argv)
    channels, programmes, filled = stats(args.path)
    print("guide: %d channels, %d with programmes, %d programmes" % (channels, filled, programmes))
    if programmes < args.min_programmes:
        sys.exit("guide too small, not publishing")


if __name__ == "__main__":
    main()
