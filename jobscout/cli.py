"""job-scout command line. Run `scripts/jobs -h`."""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import sys

from . import __version__, http
from .config import load_companies, load_credentials, load_search, save_companies, search_file, write_starters
from .leads import STATUSES, all_leads, find, upsert
from .model import Posting
from .paths import HOME, LOCAL, PRIVATE_JOBS, TOOL, TRACKED_JOBS, jobs_dir, leads_dir, rel, tracked
from .profile import load_profile
from .score import evaluate
from .search import approve, fetch, make_plan, run
from .sources import ALL


def cmd_init(a) -> int:
    prof = load_profile()
    titles, skills = [], []
    if not prof.empty and not a.blank:
        titles = prof.titles()[:4]
        skills = prof.skill_terms()[:20]
    made = write_starters(titles, skills, a.location or [])
    for f in made:
        print(f"created {rel(f)}")
    if not made:
        print(f"{rel(search_file())} already exists (nothing changed)")
    where = "tracked in jobs/" if tracked() else "private in local/jobs/ (git-ignored)"
    print(f"Settings and leads are {where}.")
    if titles:
        print(f"Started from your profile: {len(titles)} titles, {len(skills)} skills. Nothing from it is sent anywhere.")
    print("Next: edit search.yaml, add companies (`scripts/jobs company add \"Name\"`), then `scripts/jobs plan`.")
    return 0


def _print_plan(plan) -> None:
    by = {}
    for r, st in plan.requests:
        by.setdefault(r.source, []).append((r, st))
    print(f"Outgoing requests (settings: {rel(search_file())}):")
    for src, items in by.items():
        mod = ALL[src]
        what = "sends these keywords" if mod.KIND == "search" else "downloads each company's whole board (sends only its name)"
        print(f"\n  {src} → {mod.HOST}  ({what})")
        for r, st in items:
            mark = {"approved": "  ok ", "new": " NEW ", "blocked": "BLOCK", "no-credentials": " key?"}[st]
            label = ", ".join(f"{k}={v}" for k, v in r.outgoing.items())
            print(f"   [{mark}] {label}" + (f"   ({r.company})" if r.company and r.company.lower() != label.split('=')[-1] else ""))
        if getattr(mod, "KEY_NOTE", "") and any(st != "no-credentials" for _, st in items):
            print(f"          ({mod.KEY_NOTE})")
    for src, why in plan.skipped:
        print(f"\n  {src}: skipped ({why})")
    if plan.blocks:
        print("\nBLOCKED: these would send a private term from your profile or denylist:")
        for r, v, t in plan.blocks:
            print(f"   {r.source}: '{v}' contains '{t}'")
        print("   Change the keyword, or (if it's really fine to send) add the term under allow_terms in search.yaml.")
    for src in dict.fromkeys(r.source for r, st in plan.requests if st == "no-credentials"):
        print(f"\n{src}: {ALL[src].KEY_HELP} (or local/jobs/credentials.yaml); see docs/SOURCES.md. Skipped until then.")


def cmd_plan(a) -> int:
    plan = make_plan(a.source)
    if not plan.cfg["_exists"]:
        print("No search.yaml yet: run `scripts/jobs init` first.")
        return 1
    _print_plan(plan)
    new = [r.key for r, st in plan.requests if st == "new"]
    if a.approve and new:
        approve(new)
        print(f"\nApproved {len(new)} request(s). Run `scripts/jobs search`.")
    elif new:
        print(f"\n{len(new)} new request(s). Review them, then `scripts/jobs plan --approve`.")
    else:
        print("\nNothing new to approve.")
    return 0


def cmd_search(a) -> int:
    cfg = load_search()
    if not cfg["_exists"]:
        print("No search.yaml yet: run `scripts/jobs init` first.")
        return 1
    rep = run(a.source, a.refresh)
    total = sum(rep.fetched.values())
    print(f"fetched {total} postings: " + ", ".join(f"{k} {v}" for k, v in rep.fetched.items()) if total else "fetched 0 postings")
    for e in rep.errors:
        print(f"  ! {e}")
    if rep.unapproved:
        print(f"  {rep.unapproved} request(s) not approved yet: `scripts/jobs plan` to review them")
    if rep.dropped:
        print("filtered out: " + ", ".join(f"{k} {v}" for k, v in rep.dropped.most_common()))
    print(f"below min_score ({cfg['min_score']}): {rep.below}; duplicates across sources: {rep.dupes}")
    print(f"leads: {rep.written['new']} new, {rep.written['updated']} updated, {rep.written['kept']} unchanged → {rel(leads_dir())}")
    new = sorted((l for w, l in rep.leads if w == "new"), key=lambda l: -(l.meta.get("score") or 0))
    if new:
        print()
        _table(new[: a.top])
    return 0


def _table(leads) -> None:
    print(f"{'score':>5}  {'status':11} {'posted':10}  {'company':22} {'title':44} location")
    for l in leads:
        m = l.meta
        print(f"{m.get('score', 0):>5}  {str(m.get('status', 'new')):11} {str(m.get('posted') or ''):10}  "
              f"{str(m.get('company', ''))[:22]:22} {str(m.get('title', ''))[:44]:44} {str(m.get('location', ''))[:40]}")


def cmd_list(a) -> int:
    leads = all_leads()
    st = a.status or ([] if a.all else ["new", "shortlisted"])
    leads = [l for l in leads if (not st or l.meta.get("status") in st) and (l.meta.get("score") or 0) >= a.min_score]
    leads.sort(key=lambda l: (-(l.meta.get("score") or 0), str(l.meta.get("posted") or "")), reverse=False)
    if not leads:
        print(f"no leads{' with status ' + '/'.join(st) if st else ''} in {rel(leads_dir())}")
        return 0
    _table(leads[: a.limit] if a.limit else leads)
    print(f"\n{len(leads)} lead(s) in {rel(leads_dir())}" + ("" if a.all else "  (--all includes dismissed and applied)"))
    return 0


def cmd_show(a) -> int:
    print(find(a.lead).path.read_text())
    return 0


def _set_status(q: str, status: str, note: str | None = None) -> int:
    l = find(q)
    l.meta["status"] = status
    if note:
        l.meta.setdefault("notes", [])
        l.meta["notes"].append(f"{dt.date.today().isoformat()}: {note}")
    l.save()
    print(f"{l.path.stem}: {status}")
    return 0


def cmd_status_set(a) -> int:
    return _set_status(a.lead, {"shortlist": "shortlisted", "dismiss": "dismissed"}.get(a.cmd, a.cmd), getattr(a, "note", None))


def _candidates(name: str) -> list[str]:
    import re
    n = name.lower().strip()
    words = re.findall(r"[a-z0-9]+", n)
    c = ["".join(words), "-".join(words), words[0] if words else n, "".join(words) + "inc", "".join(words) + "hq"]
    return list(dict.fromkeys(x for x in c if x))


def _same_company(board_name: str, wanted: str) -> bool:
    import re
    w = lambda s: set(re.findall(r"[a-z0-9]+", s.lower())) - {"inc", "llc", "co", "corp", "the", "careers", "jobs", "hq"}
    a, b = w(board_name), w(wanted)
    return bool(a and b and (a <= b or b <= a))


def _probe(src: str, slug: str, name: str = "") -> bool:
    mod = ALL[src]
    try:
        url = mod.board_url(slug) if src != "lever" else mod.board_url(slug) + "&limit=1"
        data = http.get_json(url, cache=False)
    except (http.NotFound, http.FetchError):
        return False
    if src == "greenhouse":                      # boards report their company name: guesses must match it
        return isinstance(data, dict) and "name" in data and (not name or _same_company(str(data["name"]), name))
    if src == "lever":
        return isinstance(data, list)
    return isinstance(data, dict) and "jobs" in data


def cmd_company_add(a) -> int:
    comps = load_companies()
    entry = next((c for c in comps if c.get("name", "").lower() == a.name.lower()), None) or {"name": a.name}
    given = {s: getattr(a, s) for s in ("greenhouse", "lever", "ashby") if getattr(a, s)}
    found = dict(given)
    if not given:
        print(f"looking for {a.name}'s job board (this sends the name guesses to Greenhouse, Lever, and Ashby)...")
        for src in ("greenhouse", "lever", "ashby"):
            for slug in _candidates(a.name):
                if _probe(src, slug, a.name):
                    found[src] = slug
                    break
    if not found:
        print(f"no Greenhouse, Lever, or Ashby board found for '{a.name}'. If you know it, pass --greenhouse/--lever/--ashby SLUG "
              "(the last part of the company's jobs page address).")
        return 1
    entry.update(found)
    if entry not in comps:
        comps.append(entry)
    save_companies(comps)
    approve([f"{s} board={v}" for s, v in found.items()])     # you asked for this company: its board requests are approved
    print(f"{a.name}: " + ", ".join(f"{s}={v}" for s, v in found.items()) + f" → {rel(jobs_dir() / 'companies.yaml')}")
    return 0


def cmd_company_list(a) -> int:
    comps = load_companies()
    for c in comps:
        print(f"{c.get('name', '?'):30} " + ", ".join(f"{s}={c[s]}" for s in ("greenhouse", "lever", "ashby") if c.get(s)))
    if not comps:
        print("no companies yet: `scripts/jobs company add \"Name\"`")
    return 0


def cmd_add(a) -> int:
    text = open(a.file).read() if a.file else ""
    p = Posting("manual", a.url, a.company, a.title, a.url, location=a.location or "", us=None, description=text,
                posted=dt.date.today().isoformat())
    from .text import detect_clearance, salary_from_text
    p.clearance = detect_clearance(text)
    p.salary_min, p.salary_max = salary_from_text(text)
    cfg = load_search()
    prof = load_profile()
    use = cfg["use_profile"] and not prof.empty
    cfg = {**cfg, "us_only": False, "locations": [], "max_age_days": 0, "dealbreakers": []}
    if use and not cfg["titles"]:
        cfg["titles"] = prof.titles()
    r = evaluate(p, cfg, prof.skill_terms() if use else [], prof.approved_facts() if use else [])
    leads = all_leads()
    what, lead = upsert(p, r, {l.id: l for l in leads}, {}, None)
    print(f"{what}: {rel(lead.path)} (score {r.score})")
    return 0


def cmd_doctor(a) -> int:
    print(f"job-scout {__version__}\n  tool:      {TOOL}\n  workspace: {HOME}\n  settings:  {rel(jobs_dir())} "
          f"({'tracked' if tracked() else 'private'})\n  leads:     {len(all_leads())}")
    prof = load_profile()
    print(f"  profile:   {'none' if prof.empty else f'{len(prof.approved_facts())} approved facts, {len(prof.skill_terms())} skills'}")
    creds = load_credentials()
    print(f"  USAJOBS:   {'key and email set' if creds.get('usajobs_key') and creds.get('usajobs_email') else 'no key (optional)'}")
    print(f"  Adzuna:    {'app id and key set' if creds.get('adzuna_app_id') and creds.get('adzuna_app_key') else 'no key (optional)'}")
    plan = make_plan(None)
    tried = set()
    for r, st in plan.requests:
        if r.source in tried or st in ("blocked", "no-credentials"):
            continue
        tried.add(r.source)
        try:
            n = len(fetch(r, refresh=a.live, cache=not a.live))
            print(f"  {r.source:10} ok: {n} postings from {', '.join(f'{k}={v}' for k, v in r.outgoing.items())}")
        except (http.NotFound, http.FetchError) as e:
            print(f"  {r.source:10} FAILED: {e}")
    return 0


def _since(v: str | None) -> dt.date:
    from .search import today_date
    today = today_date()
    if not v:
        return today - dt.timedelta(days=7)
    if v.endswith("d") and v[:-1].isdigit():
        return today - dt.timedelta(days=int(v[:-1]))
    return dt.date.fromisoformat(v)


def _line(l) -> str:
    m = l.meta
    bits = [str(m.get("location") or ""), str(m.get("salary") or ""), "remote" if m.get("remote") else ""]
    facts = ", ".join(m.get("matched_facts") or [])
    tri = m.get("triage") or {}
    return (f"- **{m.get('score', 0)}** [{m.get('title')}]({m.get('url')}), {m.get('company')}"
            + (f" ({' · '.join(b for b in bits if b)})" if any(bits) else "")
            + (f"  \n  matches: {', '.join(m.get('matched_terms') or [])[:160]}" if m.get("matched_terms") else "")
            + (f"  \n  facts: {facts}" if facts else "")
            + (f"  \n  missing: {', '.join(m['missing_must'])}" if m.get("missing_must") else "")
            + (f"  \n  triage ({tri.get('fit')}): {tri.get('note')}" if tri else "")
            + f"  \n  `{l.path.stem}`")


def cmd_digest(a) -> int:
    since = _since(a.since)
    leads = all_leads()
    d = lambda l, k: str(l.meta.get(k) or "")
    new = sorted((l for l in leads if l.meta.get("status") == "new" and d(l, "first_seen") >= since.isoformat()
                  and (l.meta.get("score") or 0) >= a.min_score), key=lambda l: -(l.meta.get("score") or 0))
    short = sorted((l for l in leads if l.meta.get("status") == "shortlisted"), key=lambda l: -(l.meta.get("score") or 0))
    applied = [l for l in leads if l.meta.get("status") == "applied" and d(l, "applied_on") >= since.isoformat()]
    from .search import today_date
    out = [f"# Job leads since {since.isoformat()}", "",
           f"{len(new)} new · {len(short)} shortlisted · {len(applied)} applied since then · {len(leads)} leads in total", ""]
    for title, group in (("New", new[: a.top]), ("Shortlisted", short), ("Applied", applied)):
        if group:
            out += [f"## {title}", ""] + [_line(l) for l in group] + [""]
    if len(new) > a.top:
        out += [f"_{len(new) - a.top} more new leads: `scripts/jobs list`_", ""]
    text = "\n".join(out)
    if a.save:
        f = jobs_dir() / "digests" / f"{today_date().isoformat()}.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text + "\n")
        print(f"saved {rel(f)}")
    else:
        print(text)
    return 0


def cmd_triage(a) -> int:
    l = find(a.lead)
    l.meta["triage"] = {"fit": a.fit, "note": a.note, "gaps": a.gap or [], "facts": a.fact or [],
                        "by": a.by, "date": dt.date.today().isoformat()}
    l.save()
    print(f"{l.path.stem}: triage {a.fit}")
    return 0


def _move(src_dir, dst_dir) -> int:
    if not src_dir.exists():
        print(f"nothing to move: {rel(src_dir)} doesn't exist")
        return 1
    dst_dir.mkdir(parents=True, exist_ok=True)
    moved = 0
    for name in ("search.yaml", "companies.yaml", "approved.yaml", "leads", "digests"):
        s, d = src_dir / name, dst_dir / name
        if s.exists():
            if d.exists():
                raise SystemExit(f"{rel(d)} already exists; merge by hand")
            shutil.move(str(s), str(d))
            moved += 1
    print(f"moved {moved} item(s): {rel(src_dir)} → {rel(dst_dir)}")
    return 0


def cmd_track(a) -> int:
    if HOME == TOOL:
        raise SystemExit("tracking is for a private workspace repo (job-scout used as a submodule); a plain clone keeps leads private")
    r = _move(PRIVATE_JOBS, TRACKED_JOBS)
    print("Leads are now tracked in jobs/. Commit them only to a PRIVATE repository. (`scripts/jobs untrack` reverses this.)")
    return r


def cmd_untrack(a) -> int:
    return _move(TRACKED_JOBS, PRIVATE_JOBS)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="jobs", description="job-scout: find US job postings that fit your profile, privately.")
    p.add_argument("--version", action="version", version=f"job-scout {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", help="create search.yaml and companies.yaml (from your profile when there is one)")
    s.add_argument("--blank", action="store_true", help="don't prefill from the profile")
    s.add_argument("--location", action="append", help="a place you'd work (repeatable)")
    s.set_defaults(fn=cmd_init)
    s = sub.add_parser("plan", help="show every outgoing request; --approve to allow the new ones")
    s.add_argument("--approve", action="store_true"); s.add_argument("--source", choices=list(ALL)); s.set_defaults(fn=cmd_plan)
    s = sub.add_parser("search", help="fetch, filter, score, and save leads")
    s.add_argument("--source", choices=list(ALL)); s.add_argument("--refresh", action="store_true", help="ignore the 24 h cache")
    s.add_argument("--top", type=int, default=15, help="show this many new leads"); s.set_defaults(fn=cmd_search)
    s = sub.add_parser("list", help="list leads (new and shortlisted by default)")
    s.add_argument("--status", action="append", choices=STATUSES); s.add_argument("--all", action="store_true")
    s.add_argument("--min-score", type=int, default=0); s.add_argument("--limit", type=int, default=0); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("show", help="print a lead"); s.add_argument("lead"); s.set_defaults(fn=cmd_show)
    for name in ("shortlist", "dismiss", "applied"):
        s = sub.add_parser(name, help={"shortlist": "mark a lead shortlisted", "dismiss": "mark a lead dismissed (never shown "
                           "again)", "applied": "mark a lead applied"}[name]); s.add_argument("lead"); s.add_argument("--note")
        s.set_defaults(fn=cmd_status_set)
    cp = sub.add_parser("company", help="manage companies.yaml").add_subparsers(dest="ccmd", required=True)
    s = cp.add_parser("add", help="add a company (finds its Greenhouse, Lever, or Ashby board)"); s.add_argument("name")
    for src in ("greenhouse", "lever", "ashby"):
        s.add_argument(f"--{src}", metavar="SLUG")
    s.set_defaults(fn=cmd_company_add)
    s = cp.add_parser("list", help="list companies"); s.set_defaults(fn=cmd_company_list)
    s = sub.add_parser("add", help="save a posting you found yourself as a lead")
    s.add_argument("--url", required=True); s.add_argument("--company", required=True); s.add_argument("--title", required=True)
    s.add_argument("--location"); s.add_argument("--file", help="the posting text"); s.set_defaults(fn=cmd_add)
    s = sub.add_parser("digest", help="a Markdown summary of new, shortlisted, and applied leads")
    s.add_argument("--since", help="7d (default), 30d, or YYYY-MM-DD"); s.add_argument("--top", type=int, default=20)
    s.add_argument("--min-score", type=int, default=0)
    s.add_argument("--save", action="store_true", help="write it to digests/<date>.md next to your leads")
    s.set_defaults(fn=cmd_digest)
    s = sub.add_parser("triage", help="record a fit assessment on a lead (kept across searches)")
    s.add_argument("lead"); s.add_argument("--fit", required=True, choices=["strong", "possible", "weak"])
    s.add_argument("--note", required=True, help="one or two sentences, citing the posting and profile fact ids")
    s.add_argument("--gap", action="append", help="a requirement the profile doesn't show (repeatable)")
    s.add_argument("--fact", action="append", help="a profile fact id that supports the fit (repeatable)")
    s.add_argument("--by", default="owner", help="who made the call: owner, or the AI harness (e.g. claude)")
    s.set_defaults(fn=cmd_triage)
    s = sub.add_parser("doctor", help="check settings, credentials, and each source")
    s.add_argument("--live", action="store_true", help="bypass the cache"); s.set_defaults(fn=cmd_doctor)
    s = sub.add_parser("track", help="move settings and leads to jobs/ (tracked; private workspace repos only)")
    s.set_defaults(fn=cmd_track)
    s = sub.add_parser("untrack", help="move settings and leads back to local/jobs/ (private)"); s.set_defaults(fn=cmd_untrack)
    a = p.parse_args(argv)
    return a.fn(a)
