"""Lever Postings API (public, no key): https://github.com/lever/postings-api"""
from __future__ import annotations

import datetime as dt

from ..model import Posting, Request
from ..text import annualize, detect_clearance, html_to_text, is_us_location, salary_from_text

NAME, HOST, KIND = "lever", "api.lever.co", "board"


def board_url(slug: str) -> str:
    return f"https://{HOST}/v0/postings/{slug}?mode=json"


def requests(cfg, companies, creds):
    for c in companies:
        if c.get(NAME):
            yield Request(NAME, board_url(c[NAME]), {"board": c[NAME]}, c.get("name"))


def parse(req: Request, data) -> list[Posting]:
    out = []
    for j in data if isinstance(data, list) else []:
        cat = j.get("categories") or {}
        lists = "\n\n".join(f"{x.get('text', '')}\n{html_to_text(x.get('content'))}" for x in j.get("lists") or [])
        text = "\n\n".join(p for p in (j.get("descriptionPlain") or html_to_text(j.get("description")), lists,
                                       j.get("additionalPlain") or "") if p).strip()
        locs = cat.get("allLocations") or ([cat["location"]] if cat.get("location") else [])
        loc = " | ".join(locs)
        sr = j.get("salaryRange") or {}
        lo, hi = (annualize(sr.get("min"), sr.get("interval")), annualize(sr.get("max"), sr.get("interval"))) \
            if sr and (sr.get("currency") or "USD") == "USD" else salary_from_text(text)
        country = (j.get("country") or "").upper()
        created = j.get("createdAt")
        out.append(Posting(
            source=NAME, source_id=j.get("id", ""), company=req.company or req.outgoing["board"],
            title=(j.get("text") or "").strip(), url=j.get("hostedUrl") or "", location=loc,
            remote=(j.get("workplaceType") == "remote") or ("remote" in loc.lower()) or None,
            us=(country == "US") if country else is_us_location(loc),
            posted=dt.datetime.fromtimestamp(created / 1000, dt.timezone.utc).date().isoformat() if created else None,
            salary_min=lo, salary_max=hi, employment_type=cat.get("commitment") or "",
            clearance=detect_clearance(text), description=text))
    return out
