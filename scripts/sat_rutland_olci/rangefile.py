"""A read-only, seekable file over HTTP range requests, with a byte and request counter shared by all files."""
from __future__ import annotations

import io
import json
import time
import urllib.request

ALLOWED = ("https://sentinel3euwest.blob.core.windows.net/", "https://planetarycomputer.microsoft.com/")


class Budget:
    def __init__(self, max_bytes: int, max_requests: int, ledger=None):
        self.max_bytes, self.max_requests = max_bytes, max_requests
        self.bytes, self.requests, self.ledger = 0, 0, ledger

    def charge(self, n: int, url: str) -> None:
        self.requests += 1
        self.bytes += n
        if self.ledger:
            with open(self.ledger, "a") as f:
                f.write(json.dumps({"t": time.time(), "bytes": n, "url": url.split("?")[0][-90:]}) + "\n")
        if self.bytes > self.max_bytes or self.requests > self.max_requests:
            raise SystemExit(f"cap reached: {self.requests} requests, {self.bytes} bytes")


class RangeFile(io.RawIOBase):
    BLOCK = 256 * 1024

    def __init__(self, url: str, size: int, budget: Budget):
        assert url.startswith(ALLOWED), url
        self.url, self.size, self.pos, self.b, self.cache = url, size, 0, budget, {}

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, off: int, whence: int = 0) -> int:
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def _block(self, i: int) -> bytes:
        if i not in self.cache:
            a = i * self.BLOCK
            z = min(self.size, a + self.BLOCK) - 1
            data = b""
            for attempt in (1, 2):
                try:
                    req = urllib.request.Request(self.url, headers={"Range": f"bytes={a}-{z}"})
                    with urllib.request.urlopen(req, timeout=60) as r:
                        data = r.read()
                    break
                except Exception:
                    if attempt == 2:
                        raise
            self.b.charge(len(data), self.url)
            self.cache[i] = data
        return self.cache[i]

    def readinto(self, buf) -> int:
        n = min(len(buf), self.size - self.pos)
        if n <= 0:
            return 0
        out = bytearray()
        while len(out) < n:
            i, o = divmod(self.pos + len(out), self.BLOCK)
            out += self._block(i)[o:o + n - len(out)]
        buf[:n] = out[:n]
        self.pos += n
        return n
