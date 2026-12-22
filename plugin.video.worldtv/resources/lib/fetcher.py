# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""HTTP download with an on-disk cache.

If the network fails, a stale cached copy is returned instead of an error,
so the add-on keeps working offline with the last known lists.
"""

import gzip
import hashlib
import io
import os
import time
from urllib.request import Request, urlopen

from . import debuglog

DEFAULT_USER_AGENT = "Mozilla/5.0 (Kodi; plugin.video.worldtv)"

# Safety limits: a broken or malicious source must not fill the memory or
# the disk of a small device such as a Fire TV Stick.
MAX_DOWNLOAD_BYTES = 150 * 1024 * 1024
MAX_TEXT_BYTES = 100 * 1024 * 1024


def gunzip_limited(data, limit=None):
    """Decompress gzip data, refusing anything that expands beyond ``limit``."""
    if limit is None:
        limit = MAX_TEXT_BYTES
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as handle:
        out = handle.read(limit + 1)
    if len(out) > limit:
        raise FetchError("Decompressed data too large")
    return out


class FetchError(Exception):
    pass


class Fetcher(object):
    def __init__(self, cache_dir, ttl_seconds=12 * 3600, user_agent=DEFAULT_USER_AGENT,
                 timeout=20, opener=None):
        self.cache_dir = cache_dir
        self.ttl = ttl_seconds
        self.user_agent = user_agent or DEFAULT_USER_AGENT
        self.timeout = timeout
        self._opener = opener or urlopen

    # -- cache helpers -----------------------------------------------------
    def _cache_path(self, url):
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()
        return os.path.join(self.cache_dir, digest + ".cache")

    def _read_cache(self, path):
        with io.open(path, "r", encoding="utf-8") as handle:
            return handle.read()

    def _write_cache(self, path, text):
        if not os.path.isdir(self.cache_dir):
            os.makedirs(self.cache_dir)
        tmp = path + ".tmp"
        with io.open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)

    def clear(self):
        if not os.path.isdir(self.cache_dir):
            return 0
        removed = 0
        for name in os.listdir(self.cache_dir):
            if name.endswith((".cache", ".bin", ".tmp")):
                os.remove(os.path.join(self.cache_dir, name))
                removed += 1
        return removed

    # -- download ------------------------------------------------------------
    def _download_bytes(self, url):
        request = Request(url, headers={
            "User-Agent": self.user_agent,
            "Accept-Encoding": "gzip",
        })
        response = self._opener(request, timeout=self.timeout)
        try:
            data = response.read(MAX_DOWNLOAD_BYTES + 1)
            if len(data) > MAX_DOWNLOAD_BYTES:
                raise FetchError("Download too large: %s" % url)
            encoding = ""
            if hasattr(response, "headers") and response.headers is not None:
                encoding = response.headers.get("Content-Encoding", "") or ""
        finally:
            close = getattr(response, "close", None)
            if close:
                close()
        if encoding.lower() == "gzip":
            data = gunzip_limited(data, MAX_DOWNLOAD_BYTES)
        return data

    def _download(self, url):
        started = time.time()
        try:
            data = self._download_bytes(url)
        except Exception as exc:
            debuglog.debug("download FAILED %s after %.1fs: %s: %s" % (url, time.time() - started,
                                                                        type(exc).__name__, exc))
            raise
        debuglog.debug("download %s -> %d bytes in %.1fs" % (url, len(data), time.time() - started))
        if data[:2] == b"\x1f\x8b":
            data = gunzip_limited(data)
        return data.decode("utf-8", errors="replace")

    def get_file(self, url, ttl=None):
        """Download ``url`` to the cache and return the local path (raw bytes,
        e.g. a .xml.gz guide). Local paths are returned as they are."""
        if not url.lower().startswith(("http://", "https://")):
            path = url[7:] if url.startswith("file://") else url
            if not os.path.isfile(path):
                raise FetchError("File not found: %s" % path)
            return path
        ttl = self.ttl if ttl is None else ttl
        path = self._cache_path(url)[:-len(".cache")] + ".bin"
        has_cache = os.path.isfile(path)
        if has_cache and ttl > 0 and time.time() - os.path.getmtime(path) < ttl:
            return path
        try:
            data = self._download_bytes(url)
            debuglog.debug("download file %s -> %d bytes" % (url, len(data)))
        except Exception as exc:
            debuglog.debug("download file %s FAILED: %s: %s" % (url, type(exc).__name__, exc))
            if has_cache:
                return path
            raise FetchError("Cannot download %s: %s" % (url, exc))
        if not os.path.isdir(self.cache_dir):
            os.makedirs(self.cache_dir)
        with open(path + ".tmp", "wb") as handle:
            handle.write(data)
        os.replace(path + ".tmp", path)
        return path

    def get_text(self, url, ttl=None, validate=None):
        """Return the content of ``url`` (http(s) URL or local file path).

        validate: optional function(text) -> bool. An answer it rejects is never
        cached and never returned; an older cached copy is used instead."""
        if not url.lower().startswith(("http://", "https://")):
            path = url[7:] if url.startswith("file://") else url
            try:
                if os.path.getsize(path) > MAX_TEXT_BYTES:
                    raise FetchError("File too large: %s" % path)
                return self._read_cache(path)
            except (IOError, OSError) as exc:
                raise FetchError("Cannot read %s: %s" % (path, exc))

        ttl = self.ttl if ttl is None else ttl
        path = self._cache_path(url)
        has_cache = os.path.isfile(path)
        if has_cache and ttl > 0 and time.time() - os.path.getmtime(path) < ttl:
            cached = self._read_cache(path)
            if validate is None or validate(cached):
                debuglog.debug("cache hit %s (%d bytes)" % (url, len(cached)))
                return cached
            # a bad answer was cached earlier (empty list, error page): ignore it

        try:
            text = self._download(url)
            if validate is not None and not validate(text):
                raise FetchError("unexpected content (%d bytes)" % len(text))
        except Exception as exc:  # network errors of any kind, or a useless answer
            debuglog.debug("get_text %s failed (%s), old copy %s" % (url, exc, "used" if has_cache else "none"))
            if has_cache:
                cached = self._read_cache(path)
                if validate is None or validate(cached):
                    return cached
            raise FetchError("Cannot download %s: %s" % (url, exc))

        try:
            self._write_cache(path, text)
        except (IOError, OSError):
            pass
        return text


def probe(url, timeout=8, opener=None):
    """'OK' when ``url`` answers, otherwise the reason (for the diagnostics screen)."""
    opener = opener or urlopen
    request = Request(url, headers={"User-Agent": "Kodi"}, method="HEAD")
    try:
        response = opener(request, timeout=timeout)
        response.close()
        return "OK"
    except Exception as exc:  # the text is what matters here
        return str(getattr(exc, "reason", None) or exc)[:80]
