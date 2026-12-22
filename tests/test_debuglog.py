import os

import xbmc

from resources.lib import debuglog


def test_off_writes_nothing_to_the_file(tmp_path):
    path = str(tmp_path / "debug.log")
    debuglog.configure(path, False)
    debuglog.debug("hidden")
    debuglog.write("normal message")
    assert not os.path.exists(path) and debuglog.tail(path) == []
    assert not any("hidden" in m for _, m in xbmc.logs) and any("normal message" in m for _, m in xbmc.logs)


def test_on_writes_file_and_kodi_log(tmp_path):
    path = str(tmp_path / "debug.log")
    debuglog.configure(path, True)
    debuglog.debug("fine detail")
    try:
        raise ValueError("boom")
    except ValueError:
        debuglog.exception("it failed")
    text = open(path, encoding="utf-8").read()
    assert "DEBUG" in text and "fine detail" in text and "ERROR" in text
    assert "Traceback" in text and "ValueError: boom" in text
    assert any("fine detail" in m for _, m in xbmc.logs)           # mirrored to kodi.log
    assert debuglog.size(path) > 0 and len(debuglog.tail(path, 2)) == 2
    debuglog.clear(path)
    assert not os.path.exists(path)
    debuglog.configure(None, False)


def test_secrets_are_hidden():
    out = debuglog.redact("http://user:pw@host/x.m3u8?token=abc123&a=1 https://h/p?hdnts=exp=1~hmac=zz")
    assert "pw" not in out and "abc123" not in out and "hmac=zz" not in out and "a=1" in out


def test_file_is_cut_when_too_big(tmp_path, monkeypatch):
    path = str(tmp_path / "debug.log")
    monkeypatch.setattr(debuglog, "MAX_BYTES", 200)
    debuglog.configure(path, True)
    for n in range(30):
        debuglog.debug("line number %d" % n)
    assert os.path.exists(path + ".1") and debuglog.size(path) < 400
    debuglog.configure(None, False)
