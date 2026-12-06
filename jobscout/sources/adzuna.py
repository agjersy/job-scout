"""Adzuna API (US job aggregator; free app id + key): https://developer.adzuna.com/docs/search

Keys travel in the query string (Adzuna's design), so they are passed as secret_params: never cached, logged, or shown.
Descriptions are snippets, so scores lean on titles more than for full-text sources.
"""
from __future__ import annotations

import urllib.parse

from ..model import Posting, Request
from ..text import detect_clearance, html_to_text, is_us_location

NAME, HOST, KIND = "adzuna", "api.adzuna.com", "search"
NEEDS_KEY = True
KEY_NOTE = "Adzuna also receives your app id and key, in the query string, as its API requires"
KEY_HELP = "set JOBSCOUT_ADZUNA_APP_ID and JOBSCOUT_ADZUNA_APP_KEY"


def requests(cfg, companies, creds):
    app_id, app_key = creds.get("adzuna_app_id"), creds.get("adzuna_app_key")
    places = [l for l in (cfg["locations"] or []) if str(l).strip().lower() != "remote"] or [""]
    for kw in cfg["keywords"]:
        for where in places:
            params = {"what": kw, "results_per_page": "50", "max_days_old": str(int(cfg["max_age_days"]) or 60),
                      "content-type": "application/json"}
            if where:
                params["where"] = where
            url = f"https://{HOST}/v1/api/jobs/us/search/1?" + urllib.parse.urlencode(params)
            out = {"keyword": kw, **({"where": where} if where else {})}
            yield Request(NAME, url, out, None, {},
                          {"app_id": app_id, "app_key": app_key} if app_id and app_key else {})


def parse(req: Request, data) -> list[Posting]:
    out = []
    for j in (data or {}).get("results") or []:
        loc = ((j.get("location") or {}).get("display_name")) or ""
        area = (j.get("location") or {}).get("area") or []
        predicted = str(j.get("salary_is_predicted", "0")) == "1"
        text = html_to_text(j.get("description"))
        lo = None if predicted or not j.get("salary_min") else int(float(j["salary_min"]))
        hi = None if predicted or not j.get("salary_max") else int(float(j["salary_max"]))
        out.append(Posting(
            source=NAME, source_id=str(j.get("id")), company=((j.get("company") or {}).get("display_name")) or "?",
            title=html_to_text(j.get("title")), url=j.get("redirect_url") or "", location=loc,
            remote=("remote" in f"{loc} {j.get('title', '')}".lower()) or None,
            us=True if (area[:1] == ["US"] or is_us_location(loc)) else is_us_location(loc),
            posted=(j.get("created") or "")[:10] or None, salary_min=lo, salary_max=hi,
            employment_type=j.get("contract_time") or "", clearance=detect_clearance(text), description=text))
    return out
