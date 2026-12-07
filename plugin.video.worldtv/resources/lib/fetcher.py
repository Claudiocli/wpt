# -*- coding: utf-8 -*-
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

DEFAULT_USER_AGENT = "Mozilla/5.0 (Kodi; plugin.video.worldtv)"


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
            data = response.read()
            encoding = ""
            if hasattr(response, "headers") and response.headers is not None:
                encoding = response.headers.get("Content-Encoding", "") or ""
        finally:
            close = getattr(response, "close", None)
            if close:
                close()
        if encoding.lower() == "gzip":
            data = gzip.decompress(data)
        return data

    def _download(self, url):
        data = self._download_bytes(url)
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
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
        except Exception as exc:
            if has_cache:
                return path
            raise FetchError("Cannot download %s: %s" % (url, exc))
        if not os.path.isdir(self.cache_dir):
            os.makedirs(self.cache_dir)
        with open(path + ".tmp", "wb") as handle:
            handle.write(data)
        os.replace(path + ".tmp", path)
        return path

    def get_text(self, url, ttl=None):
        """Return the content of ``url`` (http(s) URL or local file path)."""
        if not url.lower().startswith(("http://", "https://")):
            path = url[7:] if url.startswith("file://") else url
            try:
                return self._read_cache(path)
            except (IOError, OSError) as exc:
                raise FetchError("Cannot read %s: %s" % (path, exc))

        ttl = self.ttl if ttl is None else ttl
        path = self._cache_path(url)
        has_cache = os.path.isfile(path)
        if has_cache and ttl > 0 and time.time() - os.path.getmtime(path) < ttl:
            return self._read_cache(path)

        try:
            text = self._download(url)
        except Exception as exc:  # network errors of any kind
            if has_cache:
                return self._read_cache(path)
            raise FetchError("Cannot download %s: %s" % (url, exc))

        try:
            self._write_cache(path, text)
        except (IOError, OSError):
            pass
        return text
