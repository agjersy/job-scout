"""Greenhouse Job Board API (public, no key): https://developers.greenhouse.io/job-board.html"""
from __future__ import annotations

from ..model import Posting, Request
from ..text import detect_clearance, html_to_text, is_us_location, salary_from_text

NAME, HOST, KIND = "greenhouse", "boards-api.greenhouse.io", "board"


def board_url(slug: str) -> str:
    return f"https://{HOST}/v1/boards/{slug}"


def requests(cfg, companies, creds):
    for c in companies:
        if c.get(NAME):
            yield Request(NAME, f"{board_url(c[NAME])}/jobs?content=true", {"board": c[NAME]}, c.get("name"))


def parse(req: Request, data) -> list[Posting]:
    out = []
    for j in data.get("jobs") or []:
        text = html_to_text(j.get("content"))
        loc = (j.get("location") or {}).get("name") or ""
        meta = " ".join(str(m.get("value") or "") for m in j.get("metadata") or [] if isinstance(m, dict))
        offices_us = any((o.get("location") or "").upper() == "US" for o in j.get("offices") or [])
        lo, hi = salary_from_text(text)
        us = is_us_location(loc)
        out.append(Posting(
            source=NAME, source_id=str(j.get("id")), company=j.get("company_name") or req.company or req.outgoing["board"],
            title=(j.get("title") or "").strip(), url=j.get("absolute_url") or "", location=loc,
            remote=("remote" in f"{loc} {meta}".lower()) or None,
            us=True if (us or offices_us) else us,
            posted=(j.get("first_published") or j.get("updated_at") or "")[:10] or None,
            salary_min=lo, salary_max=hi, clearance=detect_clearance(text), description=text))
    return out
