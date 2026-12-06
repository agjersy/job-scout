"""HTTP GET for JSON, with a cache, polite pacing, and an offline fixture mode for tests and the demo.

JOBSCOUT_FIXTURES=DIR  answer every request from DIR/<url as a file name>.json (no network at all).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import __version__
from .paths import CACHE

USER_AGENT = f"job-scout/{__version__} (+https://github.com/agjersy/job-scout)"
TTL = 24 * 3600
PACE = 0.5                                    # seconds between requests to the same host
_last: dict[str, float] = {}


class NotFound(Exception):
    pass


class FetchError(Exception):
    pass


def fixture_name(url: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", url.split("://", 1)[-1]).strip("_")[:180] + ".json"


def get_json(url: str, headers: dict | None = None, refresh: bool = False, cache: bool = True,
             secret_params: dict | None = None):
    """`url` is the public part (cache key, fixture name); `secret_params` (API keys) are appended only on the wire."""
    fx = os.environ.get("JOBSCOUT_FIXTURES")
    if fx:
        f = Path(fx) / fixture_name(url)
        if not f.exists():
            raise NotFound(f"no fixture {f.name}")
        return json.loads(f.read_text())

    key = hashlib.sha1(url.encode()).hexdigest()           # auth headers are never part of the key or the file
    cf = CACHE / f"{key}.json"
    if cache and not refresh and cf.exists() and time.time() - cf.stat().st_mtime < TTL:
        return json.loads(cf.read_text())

    host = url.split("/")[2]
    wait = PACE - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    h = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
    wire = url
    if secret_params:
        import urllib.parse
        wire += ("&" if "?" in url else "?") + urllib.parse.urlencode(secret_params)
    req = urllib.request.Request(wire, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise NotFound(url) from None
        raise FetchError(f"HTTP {e.code} from {host}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FetchError(f"{host}: {getattr(e, 'reason', e)}") from None
    finally:
        _last[host] = time.time()
    data = json.loads(body)
    if cache:
        CACHE.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps(data))
    return data
