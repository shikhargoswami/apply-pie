"""Role / location / experience matching."""
from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone

from dateutil import parser as dateparser

INDIA_RE = re.compile(
    r"\b(india|bengaluru|bangalore|mumbai|pune|hyderabad|chennai|gurgaon|gurugram|noida|"
    r"delhi|new delhi|kolkata|ahmedabad|jaipur|kochi|trivandrum|thiruvananthapuram|"
    r"coimbatore|chandigarh|indore|mohali|vadodara|mysore|mysuru|navi mumbai|thane|nagpur|nashik|surat|"
    r"bhubaneswar|visakhapatnam|vizag|lucknow|bhopal|mangalore|mangaluru|madurai|vellore|guwahati|"
    r"kanpur|patna|ranchi|raipur|dehradun|gandhinagar|gift city|trichy|tiruchirappalli|"
    r"karnataka|maharashtra|tamil nadu|telangana|haryana|uttar pradesh|gujarat|west bengal|kerala|odisha|"
    r"rajasthan|andhra pradesh|madhya pradesh)\b",
    re.I,
)

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def html_to_text(s: str | None) -> str:
    if not s:
        return ""
    s = html.unescape(s)  # Greenhouse double-escapes its HTML
    s = re.sub(r"<(br|/p|/li|/div|/h\d)[^>]*>", "\n", s, flags=re.I)
    s = html.unescape(_TAG_RE.sub(" ", s))
    return _WS_RE.sub(" ", s).strip()


def is_india(*locations: str | None) -> bool:
    return any(loc and INDIA_RE.search(loc) for loc in locations)


# ---------------------------------------------------------------- relocation (jobs outside India)

# The company has to offer help; "must be willing to relocate" (at your own cost) does not count.
_RELOC_RE = re.compile(
    r"\brelocation\s+(?:support|assistance|package|bonus|allowance|benefits?|budget|help|programm?e?|stipend)"
    r"|\brelocation\s+(?:is\s+|will\s+be\s+|can\s+be\s+)?(?:provided|offered|available|covered|supported|paid)"
    r"|\b(?:support|assist|help)\w*\s+(?:you\s+)?(?:with\s+)?(?:your\s+|the\s+)?relocat\w*"
    r"|\bvisa\s+(?:sponsorship|support|assistance)|\bsponsor\w*\s+(?:your\s+|a\s+|the\s+)?(?:work\s+)?visas?\b",
    re.I)
# A sentence that rules it out, e.g. "relocation is not provided", "we are unable to sponsor visas",
# "you must already have the right to work in the UK".
_RELOC_NEG_RE = re.compile(
    r"\b(?:no|not|unable|cannot|can't|can not|don't|do not|won't|will not|isn't|is not|without)\b[^.;:]{0,60}"
    r"\b(?:relocat\w*|sponsor\w*|visa\w*)|"
    r"\b(?:relocat\w*|sponsor\w*|visa\w*)\b[^.;:]{0,60}\b(?:not\s+(?:be\s+)?(?:provided|available|offered|possible|"
    r"supported|considered)|unavailable)|"
    r"\b(?:must|should|need to)\s+(?:already\s+)?(?:have|hold|possess)\b[^.;:]{0,40}"
    r"\b(?:right|authori[sz]ation|eligib\w*)\s+to\s+work",
    re.I)
_SENTENCE_RE = re.compile(r"(?<=[.!?;])\s+|\n+")


def offers_relocation(text: str | None) -> bool:
    """True when a posting says it supports relocation / visa sponsorship and nothing in it rules that out."""
    if not text:
        return False
    sentences = _SENTENCE_RE.split(text)
    if any(_RELOC_NEG_RE.search(s) for s in sentences):
        return False
    return any(_RELOC_RE.search(s) for s in sentences)


# ---------------------------------------------------------------- titles

def build_title_matcher(roles: list[str], exclude: list[str]):
    """Return a predicate that is True when a job title matches one of the roles (any field).

    Words must appear in order, with seniority and suffixes allowed around them:
    "Software Engineer" matches "Senior Software Engineer II" and "Software Engineers";
    "Product Manager" also matches "Product Management Lead"; "Data Analyst" matches "Data Analysts".
    """
    patterns = []
    for role in roles:
        words = [re.escape(w) for w in role.lower().split() if w]
        if not words:
            continue
        if words[-1] == "manager":
            words[-1] = r"manage(?:r|rs|ment)"
        elif not words[-1].endswith("s"):
            words[-1] += "s?"  # plural listings ("Analysts", "Engineers")
        patterns.append(r"\b" + r"[\s\-/,]+".join(words) + r"\b")
    role_re = re.compile("|".join(patterns), re.I) if patterns else None
    excl_re = re.compile(r"\b(" + "|".join(re.escape(x) for x in exclude) + r")\b", re.I) if exclude else None

    def ok(title: str) -> bool:
        if not role_re or not role_re.search(title):
            return False
        return not (excl_re and excl_re.search(title))

    return ok


# ---------------------------------------------------------------- experience

_NUM = r"(\d{1,2}(?:\.\d)?)"
_YRS = r"(?:\+\s*)?(?:years?|yrs?)"
_RANGE_RE = re.compile(_NUM + r"\s*(?:-|–|—|to)\s*" + _NUM + r"\s*\+?\s*" + _YRS, re.I)
_PLUS_RE = re.compile(_NUM + r"\s*\+\s*(?:years?|yrs?)", re.I)
_MIN_RE = re.compile(r"(?:minimum|min\.?|at\s+least|over|more\s+than)\s*(?:of\s*)?" + _NUM + r"\s*" + _YRS, re.I)
_PLAIN_RE = re.compile(_NUM + r"\s*" + _YRS + r"(?:\s+of)?(?:\s+\w+){0,4}?\s+experience", re.I)
_EXPERIENCE_WORD = re.compile(r"experience|exp\b|work|industry|relevant", re.I)


def parse_experience(text: str) -> tuple[float | None, float | None, str]:
    """Extract (min_years, max_years, snippet). max is None for open-ended '5+ years'."""
    if not text:
        return None, None, ""
    candidates: list[tuple[int, float, float | None, str]] = []

    def near_experience(m) -> bool:
        window = text[max(0, m.start() - 60): m.end() + 60]
        return bool(_EXPERIENCE_WORD.search(window))

    for m in _RANGE_RE.finditer(text):
        lo, hi = float(m.group(1)), float(m.group(2))
        if lo < hi <= 30 and near_experience(m):
            candidates.append((m.start(), lo, hi, m.group(0)))
    for rx in (_PLUS_RE, _MIN_RE, _PLAIN_RE):
        for m in rx.finditer(text):
            lo = float(m.group(1))
            if lo <= 30 and near_experience(m):
                candidates.append((m.start(), lo, None, m.group(0)))
    if not candidates:
        return None, None, ""
    # The first mention is almost always the headline requirement.
    _, lo, hi, snippet = min(candidates, key=lambda c: c[0])
    return lo, hi, _WS_RE.sub(" ", snippet).strip()


def experience_matches(user_years: float, lo: float | None, hi: float | None,
                       tolerance_years: float = 0.5) -> bool:
    """True when the user's experience is within ±tolerance of the job requirement.

    Range "2-4 yrs": user must be in [2-tol, 4+tol].
    Open-ended "3+ yrs" / "minimum 3 yrs": treated as targeting ~3 yrs -> [3-tol, 3+tol],
    which is the strict ±6-months reading of the requirement.
    """
    if lo is None:
        return False
    hi = lo if hi is None else hi
    return lo - tolerance_years <= user_years <= hi + tolerance_years


def format_experience(lo: float | None, hi: float | None) -> str:
    if lo is None:
        return "Not stated"
    fmt = lambda x: f"{x:g}"
    return f"{fmt(lo)}-{fmt(hi)} yrs" if hi is not None else f"{fmt(lo)}+ yrs"


# ---------------------------------------------------------------- dates

def parse_date(value) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            ts = value / 1000 if value > 1e11 else value
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        dt = dateparser.parse(str(value))
    except (ValueError, OverflowError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_REL_RE = re.compile(r"posted\s+(today|yesterday|(\d+)\+?\s+days?\s+ago)", re.I)


def parse_relative_posted(text: str, now: datetime | None = None) -> datetime | None:
    """Workday-style 'Posted Today' / 'Posted 3 Days Ago'."""
    now = now or datetime.now(timezone.utc)
    m = _REL_RE.search(text or "")
    if not m:
        return None
    word = m.group(1).lower()
    if word == "today":
        return now
    if word == "yesterday":
        return now - timedelta(days=1)
    return now - timedelta(days=int(m.group(2)))


_POSTED_ON_RE = re.compile(
    r"(?:posted|date posted|posting date|published)\s*(?:on)?\s*[:\-]?\s*"
    r"([A-Z][a-z]{2,8}\.? \d{1,2},? \d{4}|\d{1,2} [A-Z][a-z]{2,8},? \d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})",
    re.I,
)


def find_posted_date_in_text(text: str) -> datetime | None:
    m = _POSTED_ON_RE.search(text or "")
    return parse_date(m.group(1)) if m else parse_relative_posted(text)
