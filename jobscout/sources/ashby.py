"""Ashby Posting API (public, no key): https://developers.ashbyhq.com/docs/public-job-posting-api"""
from __future__ import annotations

from ..model import Posting, Request
from ..text import annualize, detect_clearance, html_to_text, is_us_location, salary_from_text

NAME, HOST, KIND = "ashby", "api.ashbyhq.com", "board"
_US = {"usa", "us", "united states", "united states of america"}


def board_url(slug: str) -> str:
    return f"https://{HOST}/posting-api/job-board/{slug}?includeCompensation=true"


def requests(cfg, companies, creds):
    for c in companies:
        if c.get(NAME):
            yield Request(NAME, board_url(c[NAME]), {"board": c[NAME]}, c.get("name"))


def _country(x) -> str:
    return (((x or {}).get("address") or {}).get("postalAddress") or {}).get("addressCountry", "") or ""


def parse(req: Request, data) -> list[Posting]:
    out = []
    for j in (data or {}).get("jobs") or []:
        if j.get("isListed") is False:
            continue
        text = j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml"))
        locs = [j.get("location") or ""] + [s.get("location") or "" for s in j.get("secondaryLocations") or []]
        countries = [_country(j)] + [_country(s) for s in j.get("secondaryLocations") or []]
        us = any(c.lower() in _US for c in countries if c) or (None if not any(countries) else False)
        if us is None or us is False:
            us = True if any(is_us_location(l) for l in locs) else us
        lo = hi = None
        for tier in ((j.get("compensation") or {}).get("compensationTiers") or []):
            for comp in tier.get("components") or []:
                if comp.get("compensationType") == "Salary" and (comp.get("currencyCode") or "USD") == "USD":
                    lo, hi = annualize(comp.get("minValue"), comp.get("interval")), annualize(comp.get("maxValue"), comp.get("interval"))
                    break
            if lo:
                break
        if not lo:
            lo, hi = salary_from_text(text)
        out.append(Posting(
            source=NAME, source_id=j.get("id", ""), company=req.company or req.outgoing["board"],
            title=(j.get("title") or "").strip(), url=j.get("jobUrl") or "", location=" | ".join(l for l in locs if l),
            remote=bool(j.get("isRemote")) or (str(j.get("workplaceType") or "").lower() == "remote") or None,
            us=us, posted=(j.get("publishedAt") or "")[:10] or None, salary_min=lo, salary_max=hi,
            employment_type=j.get("employmentType") or "", clearance=detect_clearance(text), description=text))
    return out
