"""Filter and score a posting against search.yaml (and the profile's skills and facts). Deterministic: no AI, no network.

Score (0-100) = title fit 40 + skills 35 + must-haves 15 + nice-to-haves 5 + location 5, scaled to the parts you set,
plus 5 when you hold a clearance the posting asks for. Every score keeps its evidence.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field

from .model import Posting
from .text import STATES, clearance_rank, has_term, norm, states_in

STOP = {"and", "or", "of", "the", "a", "an", "to", "for", "in", "with", "i", "ii", "iii", "iv", "sr", "senior", "jr", "junior",
        "lead", "staff", "principal", "level", "mid", "&", "-", "/"}


@dataclass
class Result:
    keep: bool
    reason: str = ""
    score: int = 0
    titles: list = field(default_factory=list)
    terms: list = field(default_factory=list)
    missing_must: list = field(default_factory=list)
    facts: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    where: str = ""


def _tokens(s: str) -> set[str]:
    return {w for w in re.split(r"[\s,/()\-]+", norm(s)) if w and w not in STOP}


def title_fit(posting_title: str, wanted: list[str]) -> tuple[float, list[str]]:
    pt, pn = _tokens(posting_title), norm(posting_title)
    best, hits = 0.0, []
    for w in wanted:
        if has_term(pn, w):
            f = 1.0
        else:
            wt = _tokens(w)
            f = len(wt & pt) / len(wt) if wt else 0.0
            f *= 0.85
        if f >= 0.5:
            hits.append(w)
        best = max(best, f)
    return best, hits


def location_fit(p: Posting, cfg) -> tuple[bool, str]:
    locs = [str(l) for l in cfg["locations"] or []]
    pref = cfg["remote"]
    wants_remote = any(l.strip().lower() == "remote" for l in locs)
    for l in locs:
        l0 = l.strip()
        if l0.lower() == "remote":
            continue
        code = next((k for k, v in STATES.items() if l0.upper() == k or l0.lower() == v.lower()), None)
        if code:
            if code in states_in(p.location):
                return True, l0
            continue
        city, _, st = (x.strip() for x in l0.partition(","))
        if city and city.lower() in p.location.lower():
            if not st or st.upper() in states_in(p.location) or not states_in(p.location):
                return True, l0
    if p.remote and pref != "exclude" and (wants_remote or pref == "only" or not locs):
        return True, "remote"
    if pref == "only":
        return False, "not remote"
    if not locs:
        return True, p.location
    return False, "location"


def evaluate(p: Posting, cfg, extra_terms=(), facts=(), today: dt.date | None = None) -> Result:
    today = today or dt.date.today()
    text = norm(f"{p.title}\n{p.description}")
    al = cfg["aliases"] or {}
    if cfg["us_only"] and p.us is False:
        return Result(False, "outside the US")
    tn = norm(p.title)
    for x in cfg["exclude_titles"] or []:
        if has_term(tn, x):
            return Result(False, f"title has '{x}'")
    ok, where = location_fit(p, cfg)
    if not ok:
        return Result(False, where)
    if p.posted and cfg["max_age_days"]:
        try:
            if (today - dt.date.fromisoformat(p.posted)).days > int(cfg["max_age_days"]):
                return Result(False, "too old")
        except ValueError:
            pass
    if cfg["min_salary"] and p.salary_max and p.salary_max < int(cfg["min_salary"]):
        return Result(False, "salary below minimum")
    if clearance_rank(p.clearance) > clearance_rank(cfg["clearance"]):
        return Result(False, f"needs {p.clearance.replace('_', ' ')} clearance")
    for d in cfg["dealbreakers"] or []:
        if has_term(text, d, al):
            return Result(False, f"dealbreaker '{d}'")

    wanted_titles = list(cfg["titles"] or [])
    tf, thits = title_fit(p.title, wanted_titles) if wanted_titles else (0.0, [])

    skills = list(cfg["skills"]) + [(t, 0.5) for t in extra_terms if t.lower() not in {s.lower() for s, _ in cfg["skills"]}]
    matched = [(s, w) for s, w in skills if has_term(text, s, al)]
    total_w = sum(w for _, w in skills)
    sf = min(1.0, sum(w for _, w in matched) / min(total_w, 8.0)) if total_w else 0.0

    must = cfg["must_have"] or []
    missing = [m for m in must if not has_term(text, m, al)]
    mf = (len(must) - len(missing)) / len(must) if must else None
    nice = cfg["nice_to_have"] or []
    nf = sum(1 for n in nice if has_term(text, n, al)) / len(nice) if nice else None
    lf = 1.0 if where and where != p.location else 0.6

    parts = [(40, tf if wanted_titles else None), (35, sf if total_w else None), (15, mf), (5, nf), (5, lf)]
    got = sum(w * v for w, v in parts if v is not None)
    room = sum(w for w, v in parts if v is not None)
    score = 100 * got / room if room else 0
    flags = []
    if cfg["clearance"] != "none" and p.clearance != "none":
        score += 5
        flags.append(f"clearance: {p.clearance.replace('_', ' ')}")
    if p.remote:
        flags.append("remote")
    if p.salary_min or p.salary_max:
        flags.append(p.salary_text())

    fact_hits = []
    for f in facts:
        tags = [str(t).replace("-", " ") for t in f.get("tags") or []]
        n = sum(1 for t in tags if has_term(text, t, al))
        if n:
            fact_hits.append((n, f["id"]))
    fact_hits.sort(key=lambda x: (-x[0], x[1]))

    return Result(True, "", int(round(min(score, 100))), thits, [s for s, _ in matched], missing,
                  [i for _, i in fact_hits[:8]], flags, where)
