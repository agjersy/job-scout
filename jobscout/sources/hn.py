"""Hacker News "Ask HN: Who is hiring?" (monthly thread), via the public Algolia HN API: https://hn.algolia.com/api

Reveals nothing about you: it always fetches the latest thread. Each top-level comment is one posting, by convention
"Company | Role | Location | REMOTE/ONSITE | ...". Mostly tech and startups. Off by default (sources.hn.enabled).
"""
from __future__ import annotations

import re

from ..model import Posting, Request
from ..text import detect_clearance, html_to_text, is_us_location, salary_from_text

NAME, HOST, KIND = "hn", "hn.algolia.com", "board"
SEARCH = f"https://{HOST}/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=10"
ROLE = re.compile(r"\b(engineer|developer|manager|scientist|designer|analyst|lead|director|head of|architect|sre|devops|"
                  r"founding|product|researcher|technician|specialist|administrator|recruiter|marketing|sales|roles?)\b", re.I)
WHERE = re.compile(r"\b(remote|onsite|on-site|hybrid|in office)\b", re.I)


def requests(cfg, companies, creds):
    yield Request(NAME, SEARCH, {"thread": "latest Who is hiring"})


def fetch(req: Request, get) -> list[Posting]:
    hits = (get(SEARCH) or {}).get("hits") or []
    story = next((h for h in hits if "who is hiring" in (h.get("title") or "").lower()), None)
    if not story:
        return []
    return parse(req, get(f"https://{HOST}/api/v1/items/{story['objectID']}"))


def _header(text_html: str) -> str:
    first = re.split(r"<p>|\n", text_html or "", maxsplit=1)[0]
    return html_to_text(first)


def parse(req: Request, item) -> list[Posting]:
    out = []
    for c in (item or {}).get("children") or []:
        if not c.get("text"):
            continue
        head = _header(c["text"])
        segs = [s.strip() for s in head.split("|") if s.strip()]
        if len(segs) < 2:
            continue
        company = re.sub(r"\s*\(.*?\)\s*$", "", segs[0]).strip()
        rest = segs[1:]
        placeish = lambda s: bool(WHERE.search(s)) or is_us_location(s) is not None or bool(re.search(r"\d|full.?time|part.?time|contract|intern", s, re.I))
        title = next((s for s in rest if ROLE.search(s) and not WHERE.fullmatch(s.strip())), None) \
            or next((s for s in rest if not placeish(s)), "(see posting)")
        locs = [s for s in rest if s is not title and (WHERE.search(s) or is_us_location(s) is not None)]
        loc = " | ".join(locs)
        text = html_to_text(c["text"])
        lo, hi = salary_from_text(text)
        out.append(Posting(
            source=NAME, source_id=str(c.get("id")), company=company, title=title,
            url=f"https://news.ycombinator.com/item?id={c.get('id')}", location=loc,
            remote=bool(re.search(r"\bremote\b", head, re.I)) or None, us=is_us_location(head),
            posted=(c.get("created_at") or "")[:10] or None, salary_min=lo, salary_max=hi,
            clearance=detect_clearance(text), description=text))
    return out
