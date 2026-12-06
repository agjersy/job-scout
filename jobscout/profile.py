"""Read a resume-builder profile (profile/ merged with local/profile/), when there is one. It never leaves your machine.

Only a few fields are used (schema: resume-builder docs/PROFILE.md, schema 1):
  identity.yaml        name, email, phone, linkedin (private terms); headline.default (a target title)
  accomplishments.yaml contexts (titles, orgs), accomplishments (id, status, tags, cv/resume text), banned_terms
  skills.yaml          stack[].items (skill terms)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import yaml

from .paths import PROFILE_DIRS


@dataclass
class Profile:
    identity: dict = field(default_factory=dict)
    contexts: dict = field(default_factory=dict)
    facts: list = field(default_factory=list)
    skills: list = field(default_factory=list)
    banned: list = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not (self.identity or self.facts or self.skills)

    def titles(self) -> list[str]:
        out = []
        h = (self.identity.get("headline") or {})
        if isinstance(h, dict) and h.get("default"):
            out += [t.strip() for t in re.split(r"[|·/]", str(h["default"])) if t.strip()]
        out += [str(c.get("title")) for c in self.contexts.values() if isinstance(c, dict) and c.get("title")]
        return list(dict.fromkeys(out))

    def skill_terms(self) -> list[str]:
        out = []
        for layer in self.skills:
            for it in layer.get("items") or []:
                out.append(re.sub(r"\s*\([^)]*\)", "", str(it)).strip())
        return [t for t in dict.fromkeys(out) if t]

    def approved_facts(self) -> list[dict]:
        return [f for f in self.facts if str(f.get("status", "approved")) == "approved" and f.get("use") != "background"]


def _read(p):
    try:
        return yaml.safe_load(p.read_text()) or {} if p.exists() else {}
    except yaml.YAMLError:
        return {}


def load_profile() -> Profile:
    prof = Profile()
    facts = {}
    skills = {}
    for d in PROFILE_DIRS:
        if not d.exists():
            continue
        acc = _read(d / "accomplishments.yaml")
        prof.contexts.update(acc.get("contexts") or {})
        for f in acc.get("accomplishments") or []:
            if isinstance(f, dict) and f.get("id"):
                facts[f["id"]] = f
        prof.banned += [str(b) for b in acc.get("banned_terms") or []]
        prof.identity.update(_read(d / "identity.yaml"))
        for layer in _read(d / "skills.yaml").get("stack") or []:
            if isinstance(layer, dict):
                skills[layer.get("id") or len(skills)] = layer
    prof.facts, prof.skills = list(facts.values()), list(skills.values())
    return prof
