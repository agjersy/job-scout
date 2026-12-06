"""Keep personal data out of outgoing requests.

Private terms come from your profile (name, email, phone, LinkedIn handle, employers, context ids, banned terms) and from
two optional lists, one term per line: local/jobs/denylist.txt and local/export-denylist.txt (a resume-builder workspace's).
A search keyword or board name that contains one is blocked, unless you list it under `allow_terms` in search.yaml.
"""
from __future__ import annotations

import re

from .paths import LOCAL
from .profile import Profile

COMMON = {"community", "education", "work", "personal", "volunteer", "school", "military", "service", "research"}


def private_terms(prof: Profile) -> set[str]:
    t: set[str] = set()
    ident = prof.identity or {}
    for k in ("name", "email", "phone", "linkedin"):
        v = str(ident.get(k) or "").strip()
        if v:
            t.add(v)
    t.update(w for w in re.split(r"\W+", str(ident.get("name") or "")) if len(w) >= 3)
    if ident.get("email"):
        t.add(str(ident["email"]).split("@")[0])
    if ident.get("phone"):
        d = re.sub(r"\D", "", str(ident["phone"]))
        t.update({d[-10:], d[-7:]} if len(d) >= 10 else {d})
    if ident.get("linkedin"):
        t.add(str(ident["linkedin"]).rstrip("/").split("/")[-1])
    for cid, c in prof.contexts.items():
        if str(cid).lower() not in COMMON:
            t.add(str(cid))
        if isinstance(c, dict) and c.get("org"):
            t.add(str(c["org"]).strip())
    t.update(prof.banned)
    for f in (LOCAL / "jobs" / "denylist.txt", LOCAL / "export-denylist.txt"):
        if f.exists():
            t.update(l.strip() for l in f.read_text().splitlines() if l.strip() and not l.strip().startswith("#"))
    return {x for x in t if len(x) >= 2}


def blocked(values: list[str], terms: set[str], allow: list[str]) -> list[tuple[str, str]]:
    """(value, private term) pairs for every outgoing value that contains a private term."""
    allow_l = {a.lower() for a in allow or []}
    hits = []
    for v in values:
        for t in terms:
            if t.lower() in allow_l:
                continue
            pat = rf"(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])" if re.fullmatch(r"[A-Za-z0-9]+", t) else re.escape(t)
            if re.search(pat, v, re.I):
                hits.append((v, t))
    return hits
