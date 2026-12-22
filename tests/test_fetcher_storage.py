import gzip
import os
import time

import pytest

from resources.lib.fetcher import Fetcher, FetchError
from resources.lib.m3u import Channel
from resources.lib.storage import ChannelList


class FakeResponse(object):
    def __init__(self, body, headers=None):
        self.body, self.headers = body, headers or {}

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]

    def close(self):
        pass


class Opener(object):
    def __init__(self, body=b"hello", headers=None, fail=False):
        self.calls, self.body, self.headers, self.fail = 0, body, headers, fail

    def __call__(self, request, timeout=None):
        self.calls += 1
        if self.fail:
            raise IOError("offline")
        return FakeResponse(self.body, self.headers)


def test_cache_hit_and_expiry(tmp_path):
    opener = Opener()
    f = Fetcher(str(tmp_path), ttl_seconds=60, opener=opener)
    assert f.get_text("https://x/a") == "hello"
    assert f.get_text("https://x/a") == "hello"
    assert opener.calls == 1
    path = f._cache_path("https://x/a")
    old = time.time() - 120
    os.utime(path, (old, old))
    f.get_text("https://x/a")
    assert opener.calls == 2


def test_gzip(tmp_path):
    f = Fetcher(str(tmp_path), opener=Opener(gzip.compress("ciao è".encode()), {"Content-Encoding": "gzip"}))
    assert f.get_text("https://x/g") == "ciao è"


def test_stale_cache_when_offline(tmp_path):
    Fetcher(str(tmp_path), opener=Opener(b"old")).get_text("https://x/s")
    offline = Fetcher(str(tmp_path), ttl_seconds=0, opener=Opener(fail=True))
    assert offline.get_text("https://x/s") == "old"
    with pytest.raises(FetchError):
        offline.get_text("https://x/never")


def test_local_file_and_clear(tmp_path):
    p = tmp_path / "list.m3u"
    p.write_text("#EXTM3U", encoding="utf-8")
    f = Fetcher(str(tmp_path / "cache"), opener=Opener())
    assert f.get_text(str(p)) == "#EXTM3U"
    assert f.get_text("file://" + str(p)) == "#EXTM3U"
    f.get_text("https://x/a")
    assert f.clear() == 1


def test_channel_list(tmp_path):
    favs = ChannelList(str(tmp_path / "sub" / "fav.json"))
    a, b, c = (Channel(n, "http://x/" + n) for n in "abc")
    assert favs.add(a) and favs.add(b) and favs.add(c)
    assert not favs.add(a)  # re-adding moves to the end
    assert [ch.name for ch in favs.load()] == ["b", "c", "a"]
    favs.move("http://x/a", -1)
    assert [ch.name for ch in favs.load()] == ["b", "a", "c"]
    assert favs.remove("http://x/b") and not favs.remove("http://x/b")
    assert favs.contains("http://x/c") and not favs.contains("http://x/b")


def test_recent_limit(tmp_path):
    recent = ChannelList(str(tmp_path / "r.json"), limit=3)
    for n in "abcd":
        recent.add(Channel(n, "http://x/" + n), front=True)
    assert [ch.name for ch in recent.load()] == ["d", "c", "b"]


def test_corrupted_file(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    assert ChannelList(str(path)).load() == []


def test_download_size_limit(tmp_path, monkeypatch):
    from resources.lib import fetcher as fetcher_mod
    monkeypatch.setattr(fetcher_mod, "MAX_DOWNLOAD_BYTES", 10)
    f = Fetcher(str(tmp_path), opener=Opener(b"x" * 11))
    with pytest.raises(FetchError):
        f.get_text("https://x/big")


def test_gzip_bomb_refused(tmp_path, monkeypatch):
    from resources.lib import fetcher as fetcher_mod
    monkeypatch.setattr(fetcher_mod, "MAX_TEXT_BYTES", 1000)
    f = Fetcher(str(tmp_path), opener=Opener(gzip.compress(b"a" * 100000)))
    with pytest.raises(FetchError):
        f.get_text("https://x/bomb")


def test_useless_answers_are_not_kept(tmp_path):
    valid = lambda text: "#EXTINF" in text  # noqa: E731
    good = b"#EXTM3U\n#EXTINF:-1,A\nhttp://a\n"
    # an empty answer is refused and not cached
    f = Fetcher(str(tmp_path), ttl_seconds=3600, opener=Opener(b""))
    with pytest.raises(FetchError):
        f.get_text("https://x/list", validate=valid)
    assert not os.path.exists(f._cache_path("https://x/list"))
    # a good answer is cached; a later bad one does not replace it
    Fetcher(str(tmp_path), ttl_seconds=0, opener=Opener(good)).get_text("https://x/list", validate=valid)
    bad = Fetcher(str(tmp_path), ttl_seconds=0, opener=Opener(b"<html>error</html>"))
    assert "#EXTINF" in bad.get_text("https://x/list", validate=valid)
    # a bad answer cached earlier (before this check existed) is ignored, even if fresh
    path = f._cache_path("https://x/old")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as handle:
        handle.write("")
    fresh = Fetcher(str(tmp_path), ttl_seconds=3600, opener=Opener(good))
    assert "#EXTINF" in fresh.get_text("https://x/old", validate=valid)


def test_probe_reports_ok_or_the_reason():
    from resources.lib.fetcher import probe
    assert probe("https://x/y", opener=lambda request, timeout=None: FakeResponse(b"")) == "OK"

    def refuse(request, timeout=None):
        raise IOError("Network is unreachable")
    assert probe("https://x/y", opener=refuse) == "Network is unreachable"
