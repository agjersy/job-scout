"""One posting, normalized from any source."""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Request:
    """One outgoing HTTP request. `outgoing` is exactly what it reveals (shown by `plan`, checked against private terms)."""
    source: str
    url: str
    outgoing: dict[str, str]
    company: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    secret_params: dict[str, str] = field(default_factory=dict)   # keys sent in the query string; never cached or shown

    @property
    def key(self) -> str:
        return f"{self.source} " + " ".join(f"{k}={v}" for k, v in sorted(self.outgoing.items()))


@dataclass
class Posting:
    source: str
    source_id: str
    company: str
    title: str
    url: str
    location: str = ""
    remote: bool | None = None
    us: bool | None = None
    posted: str | None = None             # YYYY-MM-DD
    salary_min: int | None = None         # yearly USD
    salary_max: int | None = None
    employment_type: str = ""
    clearance: str = "none"               # the highest level the posting mentions
    description: str = ""                 # plain text

    @property
    def id(self) -> str:
        return f"{self.source}-{re.sub(r'[^A-Za-z0-9]+', '-', str(self.source_id)).strip('-')}"

    @property
    def dedupe_key(self) -> str:
        t = lambda s: re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()
        return f"{t(self.company)}|{t(self.title)}|{t(self.location.split('|')[0])}"

    def salary_text(self) -> str:
        if not self.salary_min and not self.salary_max:
            return ""
        k = lambda v: f"${v / 1000:.0f}K" if v else "?"
        return f"{k(self.salary_min)}–{k(self.salary_max)}" if self.salary_max and self.salary_max != self.salary_min \
            else k(self.salary_min or self.salary_max)
