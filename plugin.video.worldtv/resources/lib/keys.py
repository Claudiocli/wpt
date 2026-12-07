# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Normalised keys used to recognise the same channel in different lists."""

import re
import unicodedata

_BRACKETS_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_QUALITY_RE = re.compile(r"\b(?:hd|fhd|uhd|sd|4k|hevc|h265|1080p|720p|576p|480p|360p)\b")
_COUNTRY_SUFFIX_RE = re.compile(r"\.[a-z]{2}$")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def name_key(text):
    """'Rai 1 HD (1080p) [Geo-blocked]' -> 'rai1'."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = _BRACKETS_RE.sub(" ", text)
    text = text.replace("&", "and").replace("+", "plus")
    text = _QUALITY_RE.sub(" ", text)
    return _NON_ALNUM_RE.sub("", text)


def id_key(tvg_id):
    """'Rai1.it@SD' -> 'rai1', 'Rai.1.it' -> 'rai1'."""
    tvg_id = (tvg_id or "").split("@")[0].lower()
    tvg_id = _COUNTRY_SUFFIX_RE.sub("", tvg_id)
    return _NON_ALNUM_RE.sub("", tvg_id)


def words(text):
    """'Tele Liguria Sud (720p)' -> ' tele liguria sud ' (for whole-word search)."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = _BRACKETS_RE.sub(" ", text)
    return " " + " ".join(_NON_ALNUM_RE.sub(" ", text).split()) + " "


def display_name(text):
    """'Rai 1 (1080p) [Geo-blocked]' -> 'Rai 1' (tags are useful in lists, not on TV)."""
    clean = " ".join(_BRACKETS_RE.sub(" ", text or "").split())
    return clean or (text or "").strip()
