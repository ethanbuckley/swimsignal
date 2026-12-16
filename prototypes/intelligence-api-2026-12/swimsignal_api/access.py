"""API keys, plans and rate limits for the prototype (docs/INTELLIGENCE-API-2026-12.md, section 7a).

A key decides two things: the profile (which licence statuses a response may carry, sources.ALLOWED) and the
plan's rate limits. The free research plan is for permitted uses only (RESEARCH_TERMS); its key is the user's
agreement to those terms, so a key is needed for every data route. The three service routes (/v1/status,
/v1/coverage, /v1/sources) answer without a key, at a lower rate per client address, so anyone can see what the
API covers and under which licences before asking for a key.

Keys are stored as SHA-256 hashes, never in clear. The demo keys in fixtures/demo-keys.json are made up for the
local prototype, are printed in the README on purpose, and open nothing anywhere else.

Limits are fixed windows (a minute and a UTC day), the kind a Cloudflare Worker can keep in KV or D1 counters.
Each answer carries RateLimit-Policy and RateLimit header fields as the IETF httpapi editor's draft defines them
(draft-ietf-httpapi-ratelimit-headers, read on GitHub 16 Dec 2026; a draft, so the syntax may still change).
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DEFAULT_KEYS = HERE / "fixtures" / "demo-keys.json"
OPEN_ROUTES = (("status",), ("coverage",), ("sources",))

RESEARCH_TERMS = {
    "id": "research-terms-draft-1",
    "status": "draft for review; not offered to anyone",
    "permitted": [
        "non-commercial research and teaching",
        "journalism and reporting in the public interest",
        "charity, club and community information given free of charge",
        "personal, non-commercial apps and tools",
    ],
    "not_permitted": [
        "resale, sublicensing or bulk redistribution of the data",
        "use in a product or service that is sold, or that carries advertising",
        "safety-critical decisions: the forecasts are planning aids, never a statement that water is safe",
        "implying that SwimSignal or any data provider endorses the user",
        "removing or changing the attribution and the disclaimer carried in meta",
    ],
    "attribution": "Show meta.attribution and meta.disclaimer wherever the data is shown.",
}


@dataclass(frozen=True)
class Plan:
    id: str
    profile: str
    per_minute: int
    per_day: int


PLANS = {
    "anonymous": Plan("anonymous", "research", per_minute=10, per_day=200),
    "research": Plan("research", "research", per_minute=60, per_day=1000),
    "organisation": Plan("organisation", "commercial", per_minute=120, per_day=5000),
}


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


@dataclass
class Key:
    id: str
    plan: Plan
    terms: str | None


class KeyStore:
    def __init__(self, path: Path = DEFAULT_KEYS):
        rows = json.loads(Path(path).read_text())["keys"]
        self.by_hash = {r["sha256"]: Key(r["id"], PLANS[r["plan"]], r.get("terms")) for r in rows}

    def lookup(self, key: str | None) -> Key | None:
        return self.by_hash.get(key_hash(key)) if key else None


@dataclass
class Limiter:
    """Fixed-window counters per partition (a key id, or a client address for keyless calls)."""
    now: callable = time.time
    counts: dict = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def check(self, partition: str, plan: Plan):
        """Count one request. Returns (allowed, headers, violated policy names)."""
        t = int(self.now())
        windows = (("minute", plan.per_minute, 60), ("day", plan.per_day, 86400))
        out, violated = [], []
        with self.lock:
            for name, quota, width in windows:
                start = t - t % width
                k = (partition, name)
                if self.counts.get(k, (None, 0))[0] != start:
                    self.counts[k] = (start, 0)
                out.append((name, quota, width, start))
            for name, quota, width, start in out:
                if self.counts[(partition, name)][1] >= quota:
                    violated.append(name)
            if not violated:
                for name, *_ in out:
                    s, n = self.counts[(partition, name)]
                    self.counts[(partition, name)] = (s, n + 1)
            avail = [(name, quota - self.counts[(partition, name)][1], start + width - t)
                     for name, quota, width, start in out]
        headers = {
            "RateLimit-Policy": ", ".join(f'"{n}";q={q};w={w}' for n, q, w, _ in out),
            "RateLimit": ", ".join(f'"{n}";a={max(a, 0)};w={w}' for n, a, w in avail),
        }
        if violated:
            headers["Retry-After"] = str(max(w for n, a, w in avail if n in violated))
        return not violated, headers, violated
