"""Lead files: one Markdown file per posting, YAML front matter + the posting text. The format is in docs/LEADS.md."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .model import Posting
from .paths import leads_dir

STATUSES = ("new", "shortlisted", "dismissed", "applied")


def slug(s: str, n: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")
    if len(s) > n:
        s = s[:n].rsplit("-", 1)[0] or s[:n]
    return s or "x"


@dataclass
class Lead:
    path: Path
    meta: dict
    body: str

    @property
    def id(self) -> str:
        return str(self.meta.get("id"))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fm = yaml.safe_dump(self.meta, sort_keys=False, allow_unicode=True, width=120)
        self.path.write_text(f"---\n{fm}---\n\n{self.body.strip()}\n")


def read(path: Path) -> Lead | None:
    t = path.read_text()
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", t, re.S)
    if not m:
        return None
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        return None
    return Lead(path, meta, m.group(2))


def all_leads(root: Path | None = None) -> list[Lead]:
    root = root or leads_dir()
    out = [read(p) for p in sorted(root.glob("*.md"))] if root.exists() else []
    return [l for l in out if l]


def body_for(p: Posting) -> str:
    facts = " · ".join(x for x in (p.location, "remote" if p.remote else "", p.salary_text(), p.employment_type) if x)
    return f"# {p.title} at {p.company}\n\n{facts}\n\n<{p.url}>\n\n## Posting\n\n{p.description.strip()}\n"


def upsert(p: Posting, r, by_id: dict, by_key: dict, today: str | None = None) -> tuple[str, Lead]:
    """Create or refresh the lead for a posting. Returns ('new'|'updated'|'kept', lead). Status and notes are never reset."""
    today = today or dt.date.today().isoformat()
    lead = by_id.get(p.id) or by_key.get(p.dedupe_key)
    meta = {
        "id": p.id, "source": p.source, "url": p.url, "company": p.company, "title": p.title, "location": p.location,
        "remote": bool(p.remote), "posted": p.posted, "salary": p.salary_text() or None,
        "clearance": p.clearance if p.clearance != "none" else None, "score": r.score,
        "matched_titles": r.titles, "matched_terms": r.terms, "missing_must": r.missing_must,
        "matched_facts": r.facts, "flags": r.flags,
    }
    if lead:
        if lead.meta.get("status") == "dismissed" or (lead.meta.get("id") != p.id and lead.meta.get("source") != p.source
                                                        and (lead.meta.get("score") or 0) >= r.score):
            lead.meta["last_seen"] = today
            lead.save()
            return "kept", lead
        keep = {k: lead.meta[k] for k in ("status", "first_seen", "notes", "also_at", "triage", "application", "applied_on")
                if k in lead.meta}
        if lead.meta.get("id") != p.id:
            keep["also_at"] = sorted(set((lead.meta.get("also_at") or []) + [lead.meta.get("url")]) - {None, p.url})
        lead.meta = {**meta, **keep, "last_seen": today}
        lead.meta.setdefault("status", "new")
        lead.body = body_for(p)
        lead.save()
        return "updated", lead
    root = leads_dir()
    base = f"{today}_{slug(p.company, 30)}_{slug(p.title)}"
    path, n = root / f"{base}.md", 2
    while path.exists():
        path, n = root / f"{base}-{n}.md", n + 1
    lead = Lead(path, {**meta, "status": "new", "first_seen": today, "last_seen": today}, body_for(p))
    lead.save()
    by_id[p.id] = by_key[p.dedupe_key] = lead
    return "new", lead


def find(q: str) -> Lead:
    leads = all_leads()
    p = Path(q)
    if p.exists():
        l = read(p.resolve())
        if l:
            return l
    exact = [l for l in leads if q in (l.id, l.path.name, l.path.stem)]
    if exact:
        return exact[0]
    ql = q.lower()
    hits = [l for l in leads if ql in l.path.stem.lower() or ql in str(l.meta.get("company", "")).lower()
            or ql in str(l.meta.get("title", "")).lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise SystemExit(f"no lead matches '{q}' (see `scripts/jobs list`)")
    raise SystemExit(f"'{q}' matches {len(hits)} leads; be more specific:\n" + "\n".join(f"  {h.path.stem}" for h in hits[:15]))
