import json
import os
import time

import pytest

from resources.lib import onair
from resources.lib.m3u import Channel

# Dec 7 2026, 20:30 in Rome (+0100) = 19:30 UTC
NOW = onair.parse_time("20261207203000 +0100")
GUIDE = """<?xml version="1.0" encoding="UTF-8"?>
<tv>
  <programme start="20261207200000 +0100" stop="20261207210000 +0100" channel="Rai.1.it">
    <title lang="it">Telegiornale &amp; meteo</title><desc>Le notizie del giorno.</desc></programme>
  <programme start="20261207210000 +0100" stop="20261207223000 +0100" channel="Rai.1.it">
    <title>Film</title></programme>
  <programme start="20261207160000 +0100" stop="20261207170000 +0100" channel="Rai.1.it">
    <title>Too old</title></programme>
  <programme start="20261210200000 +0100" stop="20261210210000 +0100" channel="Rai.1.it">
    <title>Too far</title></programme>
  <programme start="20261207200000 +0100" stop="20261207210000 +0100" channel="Other.it">
    <title>Not ours</title></programme>
</tv>
"""


def test_parse_time():
    assert onair.parse_time("20261207200000 +0100") == onair.parse_time("20261207190000 +0000")
    assert onair.parse_time("20261207190000") == onair.parse_time("20261207190000 +0000")  # no offset: UTC
    assert onair.parse_time("garbage") is None and onair.parse_time(None) is None


def test_index_now_next_and_roundtrip(tmp_path):
    guide = tmp_path / "guide.xml"
    guide.write_text(GUIDE, encoding="utf-8")
    rai1, nolist = Channel("Rai 1", "http://r/1.m3u8"), Channel("Local TV", "http://l/1.m3u8")
    rows = [(1, rai1, ["Italy"]), (10, nolist, ["Italy"])]
    index = onair.build_index(rows, {"http://r/1.m3u8": "Rai.1.it"}, str(guide), now=NOW)
    assert [c["number"] for c in index["channels"]] == [1, 10]
    titles = [p[2] for p in index["channels"][0]["programmes"]]
    assert titles == ["Telegiornale & meteo", "Film"]            # old, far and other channels left out
    assert index["channels"][1]["programmes"] == []               # no guide: still listed
    assert index["channels"][0]["channel"]["url"] == "http://r/1.m3u8"

    current, following = onair.now_next(index["channels"][0]["programmes"], NOW)
    assert current[2] == "Telegiornale & meteo" and following[2] == "Film"
    assert onair.percent(current, NOW) == 50
    assert onair.now_next([], NOW) == (None, None)
    assert onair.now_next(index["channels"][0]["programmes"], NOW + 3 * 3600) == (None, None)  # guide over

    path = str(tmp_path / "onair.json")
    onair.write_index(path, index)
    assert onair.load_index(path)["channels"][0]["programmes"][0][2] == "Telegiornale & meteo"
    open(path, "w").write("{broken")
    assert onair.load_index(path) is None and onair.load_index(str(tmp_path / "none.json")) is None


def test_clock_is_hours_and_minutes():
    assert len(onair.clock(NOW)) == 5 and onair.clock(NOW)[2] == ":"
