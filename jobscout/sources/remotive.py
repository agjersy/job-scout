"""Remotive (remote jobs): https://remotive.com/api-documentation

Reveals nothing about you: it downloads the current list and filters locally. Remotive's terms: link back to the job on
Remotive and name Remotive as the source (every lead does: `source: remotive`, `url`), and fetch at most a few times a day
(the 24 h cache does). Remote only. Off by default (sources.remotive.enabled).
"""
from __future__ import annotations

from ..model import Posting, Request
from ..text import detect_clearance, html_to_text, salary_from_text

NAME, HOST, KIND = "remotive", "remotive.com", "board"
URL = f"https://{HOST}/api/remote-jobs"


def requests(cfg, companies, creds):
    yield Request(NAME, URL, {"list": "all remote jobs"})


def _us(where: str) -> bool | None:
    w = (where or "").lower()
    if not w or any(x in w for x in ("worldwide", "anywhere", "global")):
        return None
    if any(x in w for x in ("usa", "united states", "us only", "americas", "north america", "us timezones")) or w.strip() == "us":
        return True
    return False


def parse(req: Request, data) -> list[Posting]:
    out = []
    for j in (data or {}).get("jobs") or []:
        text = html_to_text(j.get("description"))
        lo, hi = salary_from_text(str(j.get("salary") or "")) if j.get("salary") else (None, None)
        if not lo:
            lo, hi = salary_from_text(text)
        where = j.get("candidate_required_location") or ""
        out.append(Posting(
            source=NAME, source_id=str(j.get("id")), company=(j.get("company_name") or "").strip(),
            title=(j.get("title") or "").strip(), url=j.get("url") or "", location=f"Remote ({where})" if where else "Remote",
            remote=True, us=_us(where), posted=(j.get("publication_date") or "")[:10] or None, salary_min=lo, salary_max=hi,
            employment_type=j.get("job_type") or "", clearance=detect_clearance(text), description=text))
    return out
