"""USAJOBS Search API (US federal jobs; free key): https://developer.usajobs.gov/api-reference/get-api-search

The API requires two headers: Authorization-Key (your key) and User-Agent (the email you registered with). Both come from
your environment (JOBSCOUT_USAJOBS_KEY, JOBSCOUT_USAJOBS_EMAIL) or local/jobs/credentials.yaml, never from a tracked file.
"""
from __future__ import annotations

import urllib.parse

from ..model import Posting, Request
from ..text import annualize, clearance_rank, detect_clearance, html_to_text

NAME, HOST, KIND = "usajobs", "data.usajobs.gov", "search"
NEEDS_KEY = True
KEY_NOTE = "USAJOBS also receives your API key and registered email, as its terms require"
KEY_HELP = "set JOBSCOUT_USAJOBS_KEY and JOBSCOUT_USAJOBS_EMAIL"


def requests(cfg, companies, creds):
    key, email = creds.get("usajobs_key"), creds.get("usajobs_email")
    for kw in cfg["keywords"]:
        params = {"Keyword": kw, "ResultsPerPage": "250", "DatePosted": str(min(int(cfg["max_age_days"]) or 60, 60))}
        if cfg["remote"] == "only":
            params["RemoteIndicator"] = "True"
        url = f"https://{HOST}/api/search?" + urllib.parse.urlencode(params)
        headers = {"Authorization-Key": key, "User-Agent": email, "Host": HOST} if key and email else {}
        yield Request(NAME, url, {"keyword": kw, **({"remote": "only"} if cfg["remote"] == "only" else {})},
                      None, headers)


# SecurityClearance values seen in live results (2026-12): Sensitive Compartmented Information, Top Secret, Secret,
# Confidential, Q Access Authorization, L Access Authorization, Not Required, Other.
CLEARANCE_FIELD = {
    "sensitive compartmented information": "ts_sci", "top secret/sci": "ts_sci", "ts/sci": "ts_sci",
    "top secret": "top_secret", "q access authorization": "top_secret", "secret": "secret",
    "l access authorization": "secret", "confidential": "secret", "public trust": "public_trust",
    "not required": "none", "not applicable": "none", "other": "none",
}


def _clearance(details: dict, text: str) -> str:
    raw = str(details.get("SecurityClearance") or "").strip().lower()
    lvl = CLEARANCE_FIELD.get(raw, "none")
    found = detect_clearance(text)
    return found if clearance_rank(found) > clearance_rank(lvl) else lvl


def parse(req: Request, data) -> list[Posting]:
    out = []
    items = (((data or {}).get("SearchResult") or {}).get("SearchResultItems")) or []
    for it in items:
        d = it.get("MatchedObjectDescriptor") or {}
        det = ((d.get("UserArea") or {}).get("Details")) or {}
        duties = det.get("MajorDuties") or []
        text = "\n\n".join(p for p in (
            det.get("JobSummary") or d.get("QualificationSummary") or "",
            "\n".join(f"- {x}" for x in duties) if isinstance(duties, list) else str(duties),
            d.get("QualificationSummary") or "", det.get("Requirements") or "", det.get("Education") or "") if p)
        text = html_to_text(text)
        rem = (d.get("PositionRemuneration") or [{}])[0]
        lo = annualize(float(rem["MinimumRange"]), rem.get("RateIntervalCode")) if rem.get("MinimumRange") else None
        hi = annualize(float(rem["MaximumRange"]), rem.get("RateIntervalCode")) if rem.get("MaximumRange") else None
        sched = (d.get("PositionSchedule") or [{}])[0].get("Name", "")
        out.append(Posting(
            source=NAME, source_id=str(it.get("MatchedObjectId") or d.get("PositionID")),
            company=" / ".join(x for x in (d.get("OrganizationName"), d.get("DepartmentName")) if x) or "US federal government",
            title=(d.get("PositionTitle") or "").strip(), url=d.get("PositionURI") or "",
            location=d.get("PositionLocationDisplay") or "", remote=bool(det.get("RemoteIndicator")) or None, us=True,
            posted=(d.get("PublicationStartDate") or "")[:10] or None, salary_min=lo, salary_max=hi,
            employment_type=sched, clearance=_clearance(det, text), description=text))
    return out
