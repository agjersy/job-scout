"""The search run: build requests, check privacy and approval, fetch, normalize, filter, score, dedupe, write leads."""
from __future__ import annotations

import datetime as dt
from collections import Counter
from dataclasses import dataclass, field

import yaml

from . import http
from .config import load_companies, load_credentials, load_search
from .leads import all_leads, upsert
from .paths import approved_file
from .privacy import blocked, private_terms
from .profile import load_profile
from .score import evaluate
from .sources import ALL


@dataclass
class Plan:
    cfg: dict
    requests: list = field(default_factory=list)        # (Request, status) status: approved | new | blocked | no-credentials
    blocks: list = field(default_factory=list)
    skipped: list = field(default_factory=list)          # (source, why)
    profile: object = None


def approved() -> set[str]:
    f = approved_file()
    return set((yaml.safe_load(f.read_text()) or {}).get("approved") or []) if f.exists() else set()


def approve(keys) -> None:
    a = approved() | set(keys)
    f = approved_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# Outgoing requests you approved (`scripts/jobs plan --approve`). Kept next to your search settings.\n"
                        + yaml.safe_dump({"approved": sorted(a)}, allow_unicode=True))


def make_plan(only: str | None = None) -> Plan:
    cfg = load_search()
    prof = load_profile()
    plan = Plan(cfg, profile=prof)
    terms = private_terms(prof)
    ok = approved()
    companies, creds = load_companies(), load_credentials()
    for name, src in ALL.items():
        if only and name != only:
            continue
        if not (cfg["sources"].get(name) or {}).get("enabled", True):
            plan.skipped.append((name, "disabled in search.yaml"))
            continue
        reqs = list(src.requests(cfg, companies, creds))
        if not reqs:
            plan.skipped.append((name, "no keywords or titles in search.yaml" if src.KIND == "search"
                                 else "no companies with a board here in companies.yaml"))
            continue
        for r in reqs:
            hits = blocked(list(r.outgoing.values()), terms, cfg.get("allow_terms") or [])
            if hits:
                plan.blocks += [(r, v, t) for v, t in hits]
                plan.requests.append((r, "blocked"))
            elif getattr(src, "NEEDS_KEY", False) and not (r.headers or r.secret_params):
                plan.requests.append((r, "no-credentials"))
            else:
                plan.requests.append((r, "approved" if r.key in ok else "new"))
    return plan


def fetch(r, refresh: bool = False, cache: bool = True) -> list:
    """Fetch and parse one request. A source may define fetch(req, get) for multi-step APIs."""
    mod = ALL[r.source]
    get = lambda url, **kw: http.get_json(url, kw.get("headers", r.headers), refresh=refresh, cache=cache,
                                          secret_params=kw.get("secret_params", r.secret_params))
    if hasattr(mod, "fetch"):
        return mod.fetch(r, get)
    return mod.parse(r, get(r.url))


@dataclass
class Report:
    fetched: Counter = field(default_factory=Counter)
    errors: list = field(default_factory=list)
    dropped: Counter = field(default_factory=Counter)
    below: int = 0
    dupes: int = 0
    written: Counter = field(default_factory=Counter)
    leads: list = field(default_factory=list)
    unapproved: int = 0


def today_date() -> dt.date:
    """JOBSCOUT_TODAY=YYYY-MM-DD pins "today" (tests and the offline demo, whose fixtures have fixed dates)."""
    import os
    t = os.environ.get("JOBSCOUT_TODAY")
    return dt.date.fromisoformat(t) if t else dt.date.today()


def run(only: str | None = None, refresh: bool = False, today: dt.date | None = None) -> Report:
    today = today or today_date()
    plan = make_plan(only)
    cfg, prof = plan.cfg, plan.profile
    rep = Report()
    use_prof = cfg["use_profile"] and not prof.empty
    extra = prof.skill_terms() if use_prof else []
    facts = prof.approved_facts() if use_prof else []
    if use_prof and not cfg["titles"]:
        cfg["titles"] = prof.titles()
    existing = all_leads()
    by_id = {l.id: l for l in existing}
    by_key = {_key_of(l): l for l in existing}
    seen_keys = {}
    tday = today.isoformat()
    for r, status in plan.requests:
        if status != "approved":
            rep.unapproved += status == "new"
            continue
        try:
            postings = fetch(r, refresh)
        except http.NotFound:
            rep.errors.append(f"{r.source} {r.outgoing}: not found")
            continue
        except http.FetchError as e:
            rep.errors.append(f"{r.source} {r.outgoing}: {e}")
            continue
        rep.fetched[r.source] += len(postings)
        for p in postings:
            res = evaluate(p, cfg, extra, facts, today)
            if not res.keep:
                rep.dropped[res.reason.split("'")[0].strip()] += 1
                continue
            if res.score < int(cfg["min_score"]):
                rep.below += 1
                continue
            k = p.dedupe_key
            if k in seen_keys and seen_keys[k] >= res.score:
                rep.dupes += 1
                continue
            seen_keys[k] = res.score
            what, lead = upsert(p, res, by_id, by_key, tday)
            rep.written[what] += 1
            rep.leads.append((what, lead))
    return rep


def _key_of(lead) -> str:
    from .model import Posting
    return Posting(lead.meta.get("source", ""), "", lead.meta.get("company", ""), lead.meta.get("title", ""), "",
                   lead.meta.get("location") or "").dedupe_key
