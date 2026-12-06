"""Text helpers: HTML to text, term matching, US locations, salaries, clearances."""
from __future__ import annotations

import html
import re

_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"</?(p|div|br|li|ul|ol|h[1-6]|tr|section)[^>]*>", re.I)


def html_to_text(s: str | None) -> str:
    if not s:
        return ""
    s = html.unescape(s)                       # Greenhouse double-escapes its HTML
    s = re.sub(r"<li[^>]*>", "\n- ", s, flags=re.I)
    s = _BLOCK.sub("\n", s)
    s = html.unescape(_TAG.sub("", s))
    s = re.sub(r"[ \t ]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n\n", s).strip()


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#/&.\- ]", " ", s.lower())).strip()


def term_pattern(term: str) -> re.Pattern:
    """Whole-word match; spaces and hyphens in the term match each other ('phased array' ~ 'phased-array')."""
    words = [w for w in re.split(r"[\s\-]+", norm(term)) if w]
    t = r"[\s\-/]*".join(re.escape(w) for w in words) if len(words) > 1 and any(len(w) <= 2 for w in words) \
        else r"[\s\-/]+".join(re.escape(w) for w in words)
    return re.compile(rf"(?<![a-z0-9]){t}(?![a-z0-9])")


def has_term(text_norm: str, term: str, aliases: dict | None = None) -> bool:
    for t in [term, *((aliases or {}).get(term) or [])]:
        if t and term_pattern(t).search(text_norm):
            return True
    return False


# ----------------------------------------------------------------------------- US locations
STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine",
    "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri",
    "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia", "PR": "Puerto Rico", "GU": "Guam",
}
_US_WORDS = re.compile(r"\b(united states|united states of america|u\.s\.a?\.?|usa|us|nationwide|anywhere in the us)\b", re.I)
_ABBR = re.compile(r"(?:,|\s-|\()\s*(" + "|".join(STATES) + r")\b(?!\.?[a-z])")
_NAMES = re.compile(r"\b(" + "|".join(re.escape(n) for n in STATES.values()) + r")\b", re.I)
_FOREIGN = re.compile(r"\b(canada|mexico|united kingdom|uk|england|london|ireland|dublin|germany|berlin|munich|france|paris|"
                      r"netherlands|amsterdam|spain|portugal|poland|india|bangalore|bengaluru|hyderabad|singapore|japan|tokyo|"
                      r"korea|seoul|china|australia|sydney|brazil|israel|tel aviv|switzerland|zurich|sweden|denmark|"
                      r"emea|apac|latam|europe|toronto|vancouver|montreal|ottawa|calgary|italy|milan|rome|z(?:u|ü)rich|geneva|belgium|brussels|"
                      r"austria|vienna|czech|prague|romania|bucharest|ukraine|kyiv|argentina|buenos aires|colombia|bogota|"
                      r"chile|santiago|philippines|manila|vietnam|indonesia|jakarta|taiwan|taipei|hong kong|new zealand|"
                      r"auckland|south africa|cape town|nigeria|lagos|kenya|nairobi|uae|dubai|abu dhabi|saudi|riyadh|qatar|"
                      r"egypt|cairo|turkey|istanbul|finland|helsinki|norway|oslo|stockholm|copenhagen|lisbon|madrid|"
                      r"barcelona|warsaw|krakow|budapest|athens|greece|melbourne|singapore|bangkok|thailand|malaysia|"
                      r"kuala lumpur|pakistan|karachi|lahore|sri lanka|estonia|tallinn|lithuania|vilnius|latvia|riga|"
                      r"serbia|belgrade|croatia|zagreb|bulgaria|sofia|edinburgh|manchester|cambridge, uk|scotland|wales)\b", re.I)


def is_us_location(loc: str | None) -> bool | None:
    """True / False when the text says so; None when it can't tell (e.g. 'Remote', 'North America')."""
    if not loc:
        return None
    us = bool(_US_WORDS.search(loc) or _ABBR.search(loc) or _NAMES.search(loc))
    foreign = bool(_FOREIGN.search(loc))
    if us:
        return True
    if foreign:
        return False
    return None


def states_in(loc: str) -> set[str]:
    out = {m.group(1) for m in _ABBR.finditer(loc)}
    names = {v.lower(): k for k, v in STATES.items()}
    out |= {names[m.group(1).lower()] for m in _NAMES.finditer(loc)}
    if re.search(r"washington,?\s*d\.?c\.?", loc, re.I) and not re.search(r"washington state|, wa\b", loc, re.I):
        out.discard("WA")
    return out


# ----------------------------------------------------------------------------- salary
_MONEY = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?([kK])?")
_RANGE = re.compile(_MONEY.pattern + r"\s*(?:-|–|—|to)\s*" + _MONEY.pattern)


def _amount(num: str, k: str | None) -> float:
    v = float(num.replace(",", ""))
    return v * 1000 if k else v


def annualize(v: float | None, interval: str | None) -> int | None:
    if v is None:
        return None
    i = (interval or "").lower()
    if "hour" in i or i in {"ph", "hourly"}:
        v *= 2080
    elif "month" in i or i in {"pm"}:
        v *= 12
    elif "week" in i or i in {"pw"}:
        v *= 52
    return int(round(v))


def salary_from_text(text: str) -> tuple[int | None, int | None]:
    """The first plausible yearly range, e.g. '$150,000 - $190,000' or '$150K–$190K'. Hourly ranges are annualized."""
    for m in _RANGE.finditer(text):
        lo, hi = _amount(m.group(1), m.group(2)), _amount(m.group(3), m.group(4))
        if hi < lo:
            continue
        tail = text[m.end():m.end() + 25].lower()
        if hi < 500 and ("hour" in tail or "/hr" in tail):
            return annualize(lo, "hour"), annualize(hi, "hour")
        if 20000 <= lo <= 2000000:
            return int(lo), int(hi)
    return None, None


# ----------------------------------------------------------------------------- clearance
CLEARANCE_LEVELS = ["none", "public_trust", "secret", "top_secret", "ts_sci"]
_CLEAR = [
    ("ts_sci", re.compile(r"\b(ts\s*/\s*sci|top secret\s*/\s*sci|top secret sci|ts-sci)\b", re.I)),
    ("top_secret", re.compile(r"\btop secret\b", re.I)),
    ("secret", re.compile(r"\b(secret clearance|active secret|dod secret|secret security clearance|clearance:\s*secret|"
                          r"secret level|obtain (?:and maintain )?(?:a |an )?secret)\b", re.I)),
    ("public_trust", re.compile(r"\bpublic trust\b", re.I)),
]


def detect_clearance(text: str) -> str:
    """The highest clearance a posting mentions ('none' if it mentions none)."""
    for level, rx in _CLEAR:
        if rx.search(text):
            return level
    return "none"


def clearance_rank(level: str | None) -> int:
    level = (level or "none").lower().replace(" ", "_").replace("/", "_")
    return CLEARANCE_LEVELS.index(level) if level in CLEARANCE_LEVELS else 0
