"""Figure out how to pull jobs for a newly added company, and prove that it works.

Given a name and (optionally) a careers URL we build candidate configs, in order:
  1. the URL itself is an ATS board (myworkdayjobs, greenhouse, lever, ...)
  2. ATS links embedded in the careers page (most custom pages link to one)
  3. slug guesses from the name on Greenhouse / Lever / Ashby / SmartRecruiters
  4. the careers page itself, scraped with headless Chromium
The first candidate that returns at least one real job wins.
"""
from __future__ import annotations

import ipaddress
import logging
import re
import socket
from dataclasses import dataclass, field
from urllib.parse import urlparse, urlsplit

from . import browser
from .http import Http
from .matching import build_title_matcher
from .sources import ADAPTERS, Ctx, apply_region, ctx_for

log = logging.getLogger(__name__)

# Job detail URLs almost always carry an id or a long slug.
GENERIC_JOB_LINK = (r"(?i)(job|position|opening|role|vacanc|requisition|career|opportunit)[^?#]*"
                    r"(\d{3,}|[a-z0-9]+-[a-z0-9]+-[a-z0-9]+-[a-z0-9]+)")

_LOCALE = r"(?:[a-z]{2}-[A-Z]{2}/)?"
PATTERNS = [
    ("workday_site", re.compile(r"https?://(wd\d+\.myworkdaysite\.com)/" + _LOCALE + r"recruiting/([\w-]+)/([\w-]+)")),
    ("workday", re.compile(r"https?://([\w-]+\.wd\d+\.myworkdayjobs\.com)/" + _LOCALE + r"([\w-]+)")),
    ("greenhouse", re.compile(r"boards-api\.greenhouse\.io/v1/boards/([\w-]+)")),
    ("greenhouse", re.compile(r"(?:job-)?boards(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?([\w-]+)")),
    ("lever", re.compile(r"jobs\.lever\.co/([\w.-]+)")),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([\w.%-]+)")),
    ("smartrecruiters", re.compile(r"(?:jobs|careers)\.smartrecruiters\.com/([\w-]+)")),
    ("oracle", re.compile(r"https?://([\w.-]+\.oraclecloud\.com)/hcmUI/CandidateExperience/[a-z]{2}/sites/([\w-]+)")),
]
_BAD_SLUGS = {"embed", "js", "job_board", "jobs", "en", "v1", "api", "search", "careers"}


@dataclass
class VerifyResult:
    ok: bool
    config: dict | None = None
    message: str = ""
    samples: list[str] = field(default_factory=list)
    matching: int | None = None
    tried: list[str] = field(default_factory=list)
    # Name-only guesses can hit a different company with the same slug, so the user
    # must pick one of these before the company goes live.
    options: list[dict] = field(default_factory=list)

    @property
    def needs_confirmation(self) -> bool:
        return bool(self.options)


def _from_match(kind: str, m: re.Match, name: str) -> dict | None:
    if kind == "workday_site":
        host, tenant, site = m.groups()
        return {"name": name, "ats": "workday", "host": host, "tenant": tenant, "site": site,
                "origin": f"https://{host}/recruiting/{tenant}/{site}"}
    if kind == "workday":
        host, site = m.groups()
        return {"name": name, "ats": "workday", "host": host, "tenant": host.split(".")[0], "site": site}
    if kind == "oracle":
        host, site = m.groups()
        return {"name": name, "ats": "oracle", "host": host, "site_number": site}
    slug = m.group(1)
    if slug.lower() in _BAD_SLUGS:
        return None
    return {"name": name, "ats": kind, "slug": slug}


def configs_in_text(text: str, name: str) -> list[dict]:
    out = []
    for kind, rx in PATTERNS:
        for m in rx.finditer(text or ""):
            cfg = _from_match(kind, m, name)
            if cfg and cfg not in out:
                out.append(cfg)
    return out


def slug_guesses(name: str) -> list[dict]:
    compact = re.sub(r"[^a-z0-9]", "", name.lower())
    dashed = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    slugs = list(dict.fromkeys([compact, dashed]))
    sr = list(dict.fromkeys([re.sub(r"[^A-Za-z0-9]", "", name), compact]))
    return ([{"name": name, "ats": "greenhouse", "slug": s} for s in slugs]
            + [{"name": name, "ats": "lever", "slug": s} for s in slugs]
            + [{"name": name, "ats": "ashby", "slug": s} for s in slugs]
            + [{"name": name, "ats": "smartrecruiters", "slug": s} for s in sr])


def is_public_url(url: str) -> bool:
    """True only for a real website: never this server, the other containers or the cloud metadata service.
    shortcut: redirects after the first hop aren't re-checked; the plain fetch only looks for job-board
    links in the reply, and the headless browser (which shows page text) is limited to admins."""
    try:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            return False
        infos = socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80))
    except (OSError, ValueError):
        return False
    return bool(infos) and all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos)


def _page_text(http: Http, url: str, allow_browser: bool) -> str:
    """Raw HTML via plain HTTP, plus the rendered DOM's links (JS-built pages, admins only)."""
    text = ""
    try:
        r = http.request("GET", url, headers={"Accept": "text/html,*/*"})
        text = r.text
    except Exception as e:
        log.info("plain fetch of %s failed: %s", url, e)
    if allow_browser and not configs_in_text(text, ""):
        try:
            text += "\n" + browser.render_links(url)
        except Exception as e:
            log.info("browser render of %s failed: %s", url, e)
    return text


def describe(cfg: dict) -> str:
    if cfg["ats"] == "workday":
        return f"Workday ({cfg['host']}/{cfg['site']})"
    if cfg["ats"] == "oracle":
        return f"Oracle ({cfg['host']})"
    if cfg["ats"] == "browser":
        return f"careers page via headless browser ({cfg['url']})"
    return f"{cfg['ats'].title()} ({cfg.get('slug', '')})"


BOARD_PAGES = {
    "greenhouse": "https://job-boards.greenhouse.io/{slug}",
    "lever": "https://jobs.lever.co/{slug}",
    "ashby": "https://jobs.ashbyhq.com/{slug}",
    "smartrecruiters": "https://jobs.smartrecruiters.com/{slug}",
    "oracle": "https://{host}/hcmUI/CandidateExperience/en/sites/{site_number}/jobs",
    "amazon": "https://www.amazon.jobs/en/",
    "atlassian": "https://www.atlassian.com/company/careers/all-jobs",
}


def careers_url(cfg: dict | None) -> str | None:
    """The public page that lists this company's jobs, for people to open. A `careers` link in the
    config wins, for boards whose hosted page is gone even though their job feed still works."""
    if cfg and cfg.get("careers"):
        return cfg["careers"]
    ats = (cfg or {}).get("ats")
    if ats in BOARD_PAGES:
        return BOARD_PAGES[ats].format(**cfg)
    if ats == "workday":
        return cfg.get("origin") or f"https://{cfg['host']}/{cfg['site']}"
    if ats == "browser":  # the search page without our role/page placeholders
        u = urlsplit(cfg["url"])
        return f"{u.scheme}://{u.netloc}{u.path}"
    return None



def verify_company(name: str, url: str | None, roles: list[str], exclude: list[str],
                   region: str = "india", allow_browser: bool = False) -> VerifyResult:
    """allow_browser: open the page in headless Chromium (runs unsandboxed in Docker), so admins only."""
    if url and not is_public_url(url):
        return VerifyResult(ok=False, message="That address isn't a public website. Paste the company's careers page link.")
    http = Http(retries=1)
    found: list[dict] = []  # from the URL / careers page: trustworthy, used directly
    if url:
        found += configs_in_text(url, name)
        if not found:
            found += configs_in_text(_page_text(http, url, allow_browser), name)
    fallback = ([{"name": name, "ats": "browser", "url": url, "link_pattern": GENERIC_JOB_LINK, "max_jobs": 15}]
                if url and allow_browser and not configs_in_text(url, name) else [])

    sample_ctx = Ctx(roles=[""], title_ok=lambda t: 3 <= len(t.strip()) <= 160, http=http,
                     max_age_days=3650, india_only=False, limit=5)
    result = VerifyResult(ok=False)

    def sample(cfg: dict) -> list[str] | None:
        label = describe(cfg)
        try:
            jobs = ADAPTERS[cfg["ats"]](cfg, sample_ctx)
        except Exception as e:
            result.tried.append(f"{label}: {type(e).__name__}")
            return None
        if not jobs:
            result.tried.append(f"{label}: reachable but returned no jobs")
            return None
        return [j.title for j in jobs[:5]]

    for cfg in found:
        if titles := sample(cfg):
            result.ok, result.config, result.samples = True, cfg, titles
            break
    if not result.ok:
        for cfg in slug_guesses(name):
            if titles := sample(cfg):
                result.options.append({"config": cfg, "label": describe(cfg), "samples": titles})
        if result.options:
            result.ok = True
            result.message = (f"Found {len(result.options)} possible job board(s) by name. "
                              "Check the sample jobs and confirm which one is really this company.")
            return result
    if not result.ok:
        for cfg in fallback:
            if titles := sample(cfg):
                result.ok, result.config, result.samples = True, cfg, titles

    if not result.ok:
        result.message = ("Could not pull any jobs for this company. Tried: " + "; ".join(result.tried[:8])
                          + ". Try pasting the URL of the page that lists the jobs (or a single job link)."
                          + ("" if allow_browser or not url else
                             " Careers pages that only work in a full browser can be added by an admin."))
        return result

    result.matching = count_matching({**result.config, "region": region}, roles, exclude, http)
    result.message = f"Verified via {describe(result.config)}. Sample jobs: " + "; ".join(result.samples)
    return result


def count_matching(cfg: dict, roles: list[str], exclude: list[str], http: Http | None = None) -> int | None:
    """How many current India jobs (or relocation jobs abroad, for international companies) match the roles.

    Capped at 20 so the check stays quick.
    """
    if cfg["ats"] == "browser":
        return None
    try:
        ctx = Ctx(roles=roles, title_ok=build_title_matcher(roles, exclude), http=http or Http(retries=1),
                  max_age_days=30, limit=20)
        return len(apply_region(cfg, ADAPTERS[cfg["ats"]](cfg, ctx_for(cfg, ctx))))
    except Exception as e:
        log.info("matching count failed: %s", e)
        return None
