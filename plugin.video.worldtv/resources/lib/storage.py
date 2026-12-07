# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Small JSON-backed lists: favourites and recently watched channels."""

import io
import json
import os

from .m3u import Channel


class ChannelList(object):
    def __init__(self, path, limit=None):
        self.path = path
        self.limit = limit

    def _load_raw(self):
        try:
            with io.open(self.path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, list) else []
        except (IOError, OSError, ValueError):
            return []

    def _save_raw(self, items):
        folder = os.path.dirname(self.path)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        tmp = self.path + ".tmp"
        with io.open(tmp, "w", encoding="utf-8") as handle:
            json.dump(items, handle, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def load(self):
        return [Channel.from_dict(item) for item in self._load_raw() if item.get("url")]

    def contains(self, url):
        return any(item.get("url") == url for item in self._load_raw())

    def add(self, channel, front=False):
        """Add or move the channel. Returns True if it was not present before."""
        items = self._load_raw()
        existing = [i for i in items if i.get("url") != channel.url]
        is_new = len(existing) == len(items)
        if front:
            existing.insert(0, channel.to_dict())
        else:
            existing.append(channel.to_dict())
        if self.limit:
            existing = existing[:self.limit]
        self._save_raw(existing)
        return is_new

    def remove(self, url):
        items = self._load_raw()
        kept = [i for i in items if i.get("url") != url]
        if len(kept) != len(items):
            self._save_raw(kept)
            return True
        return False

    def move(self, url, offset):
        items = self._load_raw()
        for index, item in enumerate(items):
            if item.get("url") == url:
                target = max(0, min(len(items) - 1, index + offset))
                items.insert(target, items.pop(index))
                self._save_raw(items)
                return True
        return False

    def clear(self):
        self._save_raw([])
