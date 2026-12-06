"""search.yaml and companies.yaml: load with defaults, validate, and write starter files."""
from __future__ import annotations

from pathlib import Path

import yaml

from .paths import CREDENTIALS, jobs_dir

DEFAULTS = {
    "titles": [], "keywords": [], "skills": [], "must_have": [], "nice_to_have": [], "dealbreakers": [], "aliases": {},
    "locations": [], "remote": "allow", "us_only": True, "min_salary": 0, "clearance": "none", "max_age_days": 30,
    "min_score": 40, "use_profile": True, "exclude_titles": [],
    "sources": {"usajobs": {"enabled": True}, "greenhouse": {"enabled": True}, "lever": {"enabled": True},
                "ashby": {"enabled": True}, "adzuna": {"enabled": True}, "hn": {"enabled": False},
                "remotive": {"enabled": False}},
}

SEARCH_TEMPLATE = """\
# job-scout search settings. Everything here stays on your machine EXCEPT `keywords` (sent to keyword-search sources such
# as USAJOBS) and the board names in companies.yaml. `scripts/jobs plan` shows exactly what will be sent before anything is.

titles:            # job titles you want; the strongest signal in the score
{titles}
keywords: []       # sent to keyword-search sources; empty = use your titles
skills:            # terms to look for in postings; a number weights a term (default 1)
{skills}
must_have: []      # postings missing any of these lose points
nice_to_have: []   # small bonus each
dealbreakers: []   # a posting with any of these is skipped
exclude_titles: [] # skip titles containing any of these (e.g. "intern", "director")
aliases: {{}}        # term: [synonyms], e.g.  rf: ["radio frequency"]

locations:         # where you'd work: "City, ST", a state ("MA" or "Massachusetts"), or "remote" (remote in the US)
{locations}
remote: allow      # allow | only | exclude
us_only: true
min_salary: 0      # yearly USD; postings that don't state a salary are kept
clearance: none    # the clearance you hold: none | public_trust | secret | top_secret | ts_sci
max_age_days: 30
min_score: 40      # leads scoring below this (0-100) aren't saved
use_profile: true  # read a resume-builder profile (profile/, local/profile/) when there is one; it is never sent anywhere

sources:
  usajobs: {{enabled: true}}      # US federal jobs; needs a free API key (see docs/SOURCES.md)
  greenhouse: {{enabled: true}}   # company boards listed in companies.yaml
  lever: {{enabled: true}}
  ashby: {{enabled: true}}
  adzuna: {{enabled: true}}       # US job aggregator, keyword search; needs a free app id and key (see docs/SOURCES.md)
  hn: {{enabled: false}}          # Hacker News "Who is hiring?" monthly thread (tech, startups)
  remotive: {{enabled: false}}    # remote jobs from Remotive
"""

COMPANIES_TEMPLATE = """\
# Companies whose public job boards to read. Add one with `scripts/jobs company add "Name"`, which finds its board.
# Fetching a board sends only the board name; filtering and scoring happen on your machine.
companies: []
#  - name: Example Co
#    greenhouse: exampleco     # boards.greenhouse.io/<this>
#    lever: exampleco          # jobs.lever.co/<this>
#    ashby: exampleco          # jobs.ashbyhq.com/<this>
"""


def _yaml_list(items, indent="  ") -> str:
    import json
    return "\n".join(f"{indent}- {json.dumps(i, ensure_ascii=False)}" for i in items) or f"{indent}[]"


def search_file() -> Path:
    return jobs_dir() / "search.yaml"


def companies_file() -> Path:
    return jobs_dir() / "companies.yaml"


def load_search() -> dict:
    f = search_file()
    raw = (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}
    cfg = {**DEFAULTS, **{k: v for k, v in raw.items() if v is not None}}
    cfg["sources"] = {**DEFAULTS["sources"], **(raw.get("sources") or {})}
    if cfg["remote"] not in {"allow", "only", "exclude"}:
        raise SystemExit(f"{f}: remote must be allow, only, or exclude")
    skills = []
    for s in cfg["skills"] or []:
        if isinstance(s, dict):
            for k, v in s.items():
                skills.append((str(k), float(v or 1)))
        else:
            skills.append((str(s), 1.0))
    cfg["skills"] = skills
    cfg["keywords"] = [str(k) for k in (cfg["keywords"] or cfg["titles"] or [])]
    cfg["_exists"] = f.exists()
    return cfg


def load_companies() -> list[dict]:
    f = companies_file()
    return list(((yaml.safe_load(f.read_text()) or {}).get("companies") or [])) if f.exists() else []


def save_companies(companies: list[dict]) -> None:
    f = companies_file()
    head = COMPANIES_TEMPLATE.split("companies:")[0]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(head + yaml.safe_dump({"companies": companies}, sort_keys=False, allow_unicode=True))


def load_credentials() -> dict:
    import os
    creds = {}
    if CREDENTIALS.exists():
        creds.update(yaml.safe_load(CREDENTIALS.read_text()) or {})
    for k in ("usajobs_key", "usajobs_email", "adzuna_app_id", "adzuna_app_key"):
        v = os.environ.get(f"JOBSCOUT_{k.upper()}")
        if v:
            creds[k] = v
    return creds


def write_starters(titles=(), skills=(), locations=()) -> list[Path]:
    made = []
    sf, cf = search_file(), companies_file()
    sf.parent.mkdir(parents=True, exist_ok=True)
    if not sf.exists():
        sf.write_text(SEARCH_TEMPLATE.format(titles=_yaml_list(titles), skills=_yaml_list(skills),
                                             locations=_yaml_list(locations)))
        made.append(sf)
    if not cf.exists():
        cf.write_text(COMPANIES_TEMPLATE)
        made.append(cf)
    return made
