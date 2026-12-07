"""Tests for the scripts in tools/ used by the TV guide workflow."""
import gzip  # noqa: F401
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import check_guide  # noqa: E402
import gen_epg_channels  # noqa: E402
import merge_guides  # noqa: E402

M3U = '#EXTM3U\n#EXTINF:-1 tvg-id="Rai1.it@HD",Rai 1\nhttp://a\n#EXTINF:-1 tvg-id="TV8.it@SD",TV8\nhttp://b\n'
RAI = ('<channels><channel site="raiplay.it" site_id="rai-1" lang="it" xmltv_id="Rai1.it@SD">RAI 1</channel>'
       '<channel site="raiplay.it" site_id="x" lang="it" xmltv_id="">X</channel></channels>')
SGTV = ('<channels><channel site="superguidatv.it" site_id="rai1/1" lang="it" xmltv_id="Rai1.it@SD">Rai 1</channel>'
        '<channel site="superguidatv.it" site_id="tv8/237" lang="it" xmltv_id="TV8.it@SD">TV8 &amp; co</channel>'
        '<channel site="superguidatv.it" site_id="z/1" lang="it" xmltv_id="Other.it@SD">Other</channel></channels>')


def test_gen_epg_channels(tmp_path):
    (tmp_path / "it.m3u").write_text(M3U)
    (tmp_path / "raiplay.it.channels.xml").write_text(RAI)
    (tmp_path / "superguidatv.it.channels.xml").write_text(SGTV)
    for site in ("mediasetinfinity.mediaset.it", "guidatv.sky.it"):
        (tmp_path / (site + ".channels.xml")).write_text("<channels></channels>")
    out = tmp_path / "out" / "it.channels.xml"
    gen_epg_channels.main(["--data", str(tmp_path), "--out", str(out)])
    text = out.read_text()
    assert 'site="raiplay.it" site_id="rai-1"' in text          # preferred site wins
    assert 'site_id="rai1/1"' not in text and "Other" not in text  # one source per channel, only ours
    assert 'xmltv_id="TV8.it@SD">TV8 &amp; co</channel>' in text
    import xml.etree.ElementTree as ET
    assert len(ET.parse(str(out)).getroot()) == 2


def test_check_guide(tmp_path):
    guide = tmp_path / "guide.xml"
    guide.write_text('<tv><channel id="a"/>' + '<programme channel="a"/>' * 3 + "</tv>")
    assert check_guide.stats(str(guide)) == (1, 3, 1)
    check_guide.main([str(guide), "--min-programmes", "3"])
    with pytest.raises(SystemExit):
        check_guide.main([str(guide), "--min-programmes", "4"])


def test_second_pass_uses_next_site(tmp_path):
    (tmp_path / "it.m3u").write_text(M3U)
    (tmp_path / "raiplay.it.channels.xml").write_text(RAI)
    (tmp_path / "superguidatv.it.channels.xml").write_text(SGTV)
    sky = SGTV.replace("superguidatv.it", "guidatv.sky.it").replace("tv8/237", "sky-tv8")
    (tmp_path / "guidatv.sky.it.channels.xml").write_text(sky)
    first = tmp_path / "ch1.xml"
    gen_epg_channels.main(["--data", str(tmp_path), "--out", str(first)])
    assert 'site="guidatv.sky.it" site_id="sky-tv8"' in first.read_text()
    # pass 1: Rai 1 got programmes, TV8 did not (its site failed)
    guide = tmp_path / "guide1.xml"
    guide.write_text('<tv><channel id="Rai1.it@SD"/><programme channel="Rai1.it@SD"/></tv>')
    second = tmp_path / "ch2.xml"
    gen_epg_channels.main(["--data", str(tmp_path), "--out", str(second),
                           "--have", str(guide), "--tried", str(first)])
    text = second.read_text()
    assert "Rai1" not in text
    assert 'site="superguidatv.it" site_id="tv8/237"' in text
    # pass 3: nothing left to try
    with pytest.raises(SystemExit):
        gen_epg_channels.main(["--data", str(tmp_path), "--out", str(tmp_path / "ch3.xml"),
                               "--have", str(guide), "--tried", str(first), str(second)])


def test_merge_guides(tmp_path):
    one = tmp_path / "g1.xml"
    one.write_text('<tv><channel id="a"/><channel id="b"/><programme channel="a" start="1"/></tv>')
    two = tmp_path / "g2.xml"
    two.write_text('<tv><channel id="b"/><programme channel="a" start="9"/>'
                   '<programme channel="b" start="2"/></tv>')
    out = tmp_path / "guide.xml"
    assert merge_guides.merge([str(one), str(two), str(tmp_path / "missing.xml")], str(out)) == (2, 2)
    assert check_guide.stats(str(out)) == (2, 2, 2)
    assert 'start="9"' not in out.read_text()   # "a" already came from the first guide
