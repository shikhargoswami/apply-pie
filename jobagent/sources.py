"""One adapter per careers platform. Each returns India jobs whose title matches a role.

Companies marked `region: international` are searched worldwide (Ctx.abroad); their jobs outside
India are then kept only when the posting offers relocation or visa sponsorship (see apply_region).

Experience/date filtering happens later in the pipeline so all sources behave the same.
When a company is being verified, Ctx.india_only is False and Ctx.limit caps the
sample, so the check proves jobs can be pulled without doing a full crawl.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Callable
from urllib.parse import quote

from . import browser
from .http import Http
from .matching import (find_posted_date_in_text, html_to_text, is_india, offers_relocation, parse_date,
                       parse_relative_posted)
from .models import Job

log = logging.getLogger(__name__)


@dataclass
class Ctx:
    roles: list[str]
    title_ok: Callable[[str], bool]
    http: Http
    max_age_days: int
    india_only: bool = True
    limit: int | None = None  # stop after this many jobs (verification)
    abroad: bool = False  # also accept jobs outside India (international companies)
    details: object | None = None  # remembers job detail pages between searches (store.JobDetails)

    @property
    def cutoff(self) -> datetime:
        return datetime.now(timezone.utc) - timedelta(days=self.max_age_days)

    def too_old(self, dt: datetime | None) -> bool:
        return self.india_only and dt is not None and dt < self.cutoff

    def region_ok(self, *locations) -> bool:
        return not self.india_only or self.abroad or is_india(*locations)

    @property
    def india_filter(self) -> bool:
        """Whether to ask the platform itself for India-only results."""
        return self.india_only and not self.abroad

    def full(self, jobs: list) -> bool:
        return self.limit is not None and len(jobs) >= self.limit


# ------------------------------------------------------------------ Greenhouse

def greenhouse(c: dict, ctx: Ctx) -> list[Job]:
    data = ctx.http.get_json(f"https://boards-api.greenhouse.io/v1/boards/{c['slug']}/jobs",
                             params={"content": "true"})
    jobs = []
    for j in data.get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        offices = " ".join(o.get("name", "") for o in j.get("offices") or [])
        if not ctx.title_ok(j["title"]) or not ctx.region_ok(loc, offices):
            continue
        posted = parse_date(j.get("first_published") or j.get("updated_at"))
        jobs.append(Job(c["name"], j["title"], j["absolute_url"], loc, posted,
                        html_to_text(j.get("content")), "greenhouse", str(j["id"])))
        if ctx.full(jobs):
            break
    return jobs


# ------------------------------------------------------------------ Lever

def lever(c: dict, ctx: Ctx) -> list[Job]:
    data = ctx.http.get_json(f"https://api.lever.co/v0/postings/{c['slug']}", params={"mode": "json"})
    if isinstance(data, dict):  # unknown slug -> {"ok": false, "error": "..."}
        raise ValueError(data.get("error") or "Lever board not found")
    jobs = []
    for j in data:
        cats = j.get("categories") or {}
        locs = [cats.get("location", "")] + list(cats.get("allLocations") or [])
        if not ctx.title_ok(j["text"]) or not (j.get("country") == "IN" or ctx.region_ok(*locs)):
            continue
        desc = " ".join([j.get("descriptionPlain", "")]
                        + [f"{lst.get('text', '')}: {html_to_text(lst.get('content'))}" for lst in j.get("lists") or []]
                        + [j.get("additionalPlain", "")])
        jobs.append(Job(c["name"], j["text"], j["hostedUrl"], cats.get("location", ""),
                        parse_date(j.get("createdAt")), desc, "lever", j["id"]))
        if ctx.full(jobs):
            break
    return jobs


# ------------------------------------------------------------------ Ashby

def ashby(c: dict, ctx: Ctx) -> list[Job]:
    data = ctx.http.get_json(f"https://api.ashbyhq.com/posting-api/job-board/{c['slug']}",
                             params={"includeCompensation": "false"})
    jobs = []
    for j in data.get("jobs", []):
        country = (((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry")) or ""
        locs = [j.get("location", ""), country] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
        if not ctx.title_ok(j.get("title", "")) or not ctx.region_ok(*locs):
            continue
        jobs.append(Job(c["name"], j["title"].strip(), j["jobUrl"], j.get("location", ""),
                        parse_date(j.get("publishedAt")), j.get("descriptionPlain", ""), "ashby", j["id"]))
        if ctx.full(jobs):
            break
    return jobs


# ------------------------------------------------------------------ SmartRecruiters

def smartrecruiters(c: dict, ctx: Ctx) -> list[Job]:
    base = f"https://api.smartrecruiters.com/v1/companies/{c['slug']}/postings"
    seen, jobs = set(), []
    for role in ctx.roles:
        for offset in range(0, 300, 100):
            params = {"q": role, "limit": 100, "offset": offset}
            if ctx.india_filter:
                params["country"] = "in"
            content = ctx.http.get_json(base, params=params).get("content", [])
            for p in content:
                if p["id"] in seen or not ctx.title_ok(p["name"]):
                    continue
                seen.add(p["id"])
                posted = parse_date(p.get("releasedDate"))
                if ctx.too_old(posted):
                    continue
                d = ctx.http.get_json(f"{base}/{p['id']}")
                sections = (d.get("jobAd") or {}).get("sections") or {}
                desc = " ".join(html_to_text(s.get("text")) for s in sections.values() if isinstance(s, dict))
                jobs.append(Job(c["name"], p["name"], d.get("postingUrl") or f"https://jobs.smartrecruiters.com/{c['slug']}/{p['id']}",
                                (p.get("location") or {}).get("fullLocation", ""), posted, desc,
                                "smartrecruiters", p["id"]))
                if ctx.full(jobs):
                    return jobs
            if len(content) < 100:
                break
    return jobs


# ------------------------------------------------------------------ Workday

def _india_facets(facets: list) -> dict:
    """Workday's own India filter for these results: a country filter's "India" value, else every location in
    India (the filter with the most of them). {} means the results include no India location at all."""
    country, places = {}, {}

    def walk(items, param=None):
        for f in items or []:
            p = f.get("facetParameter") or param
            for v in f.get("values") or []:
                name = (v.get("descriptor") or "").strip()
                if p and v.get("id"):
                    if name.lower() == "india":
                        country.setdefault(p, [v["id"]])
                    elif is_india(name):
                        places.setdefault(p, []).append(v["id"])
                if v.get("values"):
                    walk([v], p)

    walk(facets)
    if country:
        return dict([next(iter(country.items()))])
    return dict([max(places.items(), key=lambda kv: len(kv[1]))]) if places else {}


# Reading a company's whole India list once costs ceil(jobs / 20) requests, whatever the number of roles; a
# keyword search costs 1+ request per role. The whole list is read when it is at most this many pages per role.
# shortcut: a fixed ratio, not measured per company; tune it if the admin page shows slow Workday searches.
WORKDAY_PAGES_PER_ROLE = 3


def workday(c: dict, ctx: Ctx) -> list[Job]:
    """For India searches, Workday itself filters to India (country or India locations), so every India job is
    read, with no caps and no detail pages for jobs elsewhere. A company with a short India list is read once for
    all roles (titles matched here); a long one is searched role by role."""
    host, tenant, site = c["host"], c["tenant"], c["site"]
    api = f"https://{host}/wday/cxs/{tenant}/{site}"
    origin = c.get("origin") or f"https://{host}/{site}"

    def post(body):
        return ctx.http.post_json(f"{api}/jobs", body, browser_origin=origin)

    seen, jobs = set(), []
    # shortcut: without Workday filters (verification, abroad searches) stop at 200 results per role;
    # raise it if an international Workday company is added.
    queries, india, last, listing = ctx.roles, {}, c.get("max_results", 200), None
    if ctx.india_filter:
        everything = post({"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""})
        if everything.get("facets"):
            india = _india_facets(everything["facets"])
            if not india:
                return []  # no job in India at all
            last = 5000  # India-only results: read them all
            listing = post({"appliedFacets": india, "limit": 20, "offset": 0, "searchText": ""})
            total = listing.get("total")
            if total is not None and -(-total // 20) <= WORKDAY_PAGES_PER_ROLE * len(ctx.roles):
                queries = [""]  # one pass over the India list serves every role
    for query in queries:
        body = {"appliedFacets": india, "limit": 20, "offset": 0, "searchText": query}
        page = listing if query == "" and listing is not None else post(body)
        while True:
            postings = page.get("jobPostings") or []
            for p in postings:
                path = p.get("externalPath")
                if not path or path in seen or not ctx.title_ok(p.get("title", "")):
                    continue
                if ctx.too_old(parse_relative_posted(p.get("postedOn", ""))):
                    continue
                seen.add(path)
                info = ctx.details.get(f"{api}{path}") if ctx.details else None
                if info is None:  # only jobs not seen in an earlier search cost a request
                    info = ctx.http.get_json(f"{api}{path}", browser_origin=origin).get("jobPostingInfo", {})
                    if ctx.details:
                        ctx.details.put(f"{api}{path}", info)
                countries = [(info.get("country") or {}).get("descriptor", ""),
                             ((info.get("jobRequisitionLocation") or {}).get("country") or {}).get("descriptor", "")]
                if not ctx.region_ok(*countries, info.get("location", ""), *(info.get("additionalLocations") or [])):
                    continue
                posted = parse_date(info.get("startDate")) or parse_relative_posted(p.get("postedOn", ""))
                jobs.append(Job(c["name"], info.get("title", p["title"]),
                                info.get("externalUrl") or f"{origin}{path}",
                                info.get("location", p.get("locationsText", "")), posted,
                                html_to_text(info.get("jobDescription")), "workday",
                                info.get("jobReqId") or path))
                if ctx.full(jobs):
                    return jobs
            body["offset"] += 20
            if len(postings) < 20 or body["offset"] >= last:
                break
            page = ctx.http.post_json(f"{api}/jobs", body, browser_origin=origin)
    return jobs


# ------------------------------------------------------------------ Oracle Recruiting Cloud

def oracle(c: dict, ctx: Ctx) -> list[Job]:
    host, site = c["host"], c["site_number"]
    api = f"https://{host}/hcmRestApi/resources/latest"
    seen, jobs = set(), []
    for role in ctx.roles:
        for offset in range(0, 5000, 50):  # every page, newest first, until the jobs get too old
            finder = (f"findReqs;siteNumber={site},limit=50,offset={offset},sortBy=POSTING_DATES_DESC"
                      + (f",keyword=\"{role}\"" if role else "")
                      + (f",locationId={c['location_id']}" if c.get("location_id") and ctx.india_filter else ""))
            data = ctx.http.get_json(f"{api}/recruitingCEJobRequisitions",
                                     params={"onlyData": "true", "expand": "requisitionList", "finder": finder})
            page = [r for item in data.get("items", []) for r in item.get("requisitionList", [])]
            for r in page:
                if r["Id"] in seen or not ctx.title_ok(r["Title"]):
                    continue
                seen.add(r["Id"])
                if not (r.get("PrimaryLocationCountry") == "IN" or ctx.region_ok(r.get("PrimaryLocation"))):
                    continue
                posted = parse_date(r.get("PostedDate"))
                if ctx.too_old(posted):
                    continue
                det = ctx.http.get_json(f"{api}/recruitingCEJobRequisitionDetails", params={
                    "expand": "all", "onlyData": "true",
                    "finder": f"ById;Id=\"{r['Id']}\",siteNumber={site}"}).get("items") or [{}]
                d = det[0]
                desc = " ".join(html_to_text(d.get(k)) for k in
                                ("ExternalDescriptionStr", "ExternalQualificationsStr", "ExternalResponsibilitiesStr"))
                jobs.append(Job(c["name"], r["Title"],
                                f"https://{host}/hcmUI/CandidateExperience/en/sites/{site}/job/{r['Id']}",
                                r.get("PrimaryLocation", ""), parse_date(d.get("ExternalPostedStartDate")) or posted,
                                desc, "oracle", r["Id"]))
                if ctx.full(jobs):
                    return jobs
            if len(page) < 50 or ctx.too_old(parse_date(page[-1].get("PostedDate"))):
                break
    return jobs


# ------------------------------------------------------------------ Amazon

def amazon(c: dict, ctx: Ctx) -> list[Job]:
    seen, jobs = set(), []
    for role in ctx.roles:
        for offset in range(0, 300, 100):
            data = ctx.http.get_json("https://www.amazon.jobs/en/search.json", params={
                "base_query": role, "normalized_country_code[]": "IND", "result_limit": 100,
                "offset": offset, "sort": "recent"}, browser_origin="https://www.amazon.jobs/en/")
            hits = data.get("jobs", [])
            for j in hits:
                if j["id"] in seen or not ctx.title_ok(j["title"]):
                    continue
                seen.add(j["id"])
                posted = parse_date(j.get("posted_date"))
                desc = " ".join(html_to_text(j.get(k)) for k in
                                ("description", "basic_qualifications", "preferred_qualifications"))
                jobs.append(Job(c["name"], j["title"], "https://www.amazon.jobs" + j["job_path"],
                                j.get("normalized_location", ""), posted, desc, "amazon", str(j.get("id_icims") or j["id"])))
                if ctx.full(jobs):
                    return jobs
            if len(hits) < 100 or (hits and ctx.too_old(parse_date(hits[-1].get("posted_date")))):
                break
    return jobs


# ------------------------------------------------------------------ Atlassian

def atlassian(c: dict, ctx: Ctx) -> list[Job]:
    data = ctx.http.get_json("https://www.atlassian.com/endpoint/careers/listings",
                             browser_origin="https://www.atlassian.com/company/careers/all-jobs")
    jobs = []
    for j in data:
        locs = j.get("locations") or []
        if not ctx.title_ok(j.get("title", "")) or not ctx.region_ok(*locs):
            continue
        post = j.get("portalJobPost") or {}
        desc = " ".join(html_to_text(j.get(k)) for k in ("overview", "responsibilities", "qualifications"))
        jobs.append(Job(c["name"], j["title"], post.get("portalUrl") or j.get("applyUrl", ""),
                        "; ".join(locs), parse_date(post.get("updatedDate")), desc, "atlassian", str(j["id"])))
        if ctx.full(jobs):
            break
    return jobs


# ------------------------------------------------------------------ Generic JS careers page

def browser_page(c: dict, ctx: Ctx) -> list[Job]:
    jobs, seen = [], set()
    # Sites that ignore the query (e.g. Uber lists newest-first) are scanned once, page by page.
    queries = ctx.roles if "{query}" in c["url"] else [""]
    max_jobs = min(c.get("max_jobs", 15), ctx.limit or 10**6)
    for role in queries:
        urls = [c["url"].format(query=quote(role), page=p) for p in range(1, c.get("pages", 1) + 1)]
        for item in browser.scrape_listing(urls, ctx.title_ok, c.get("link_pattern"), max_jobs,
                                           c.get("india_in_listing", False) and ctx.india_only):
            if item["url"] in seen:
                continue
            seen.add(item["url"])
            text = item["text"]
            # Search URLs are already India-scoped; still drop pages that clearly aren't India.
            if text and not ctx.region_ok(text[:6000]):
                continue
            jobs.append(Job(c["name"], item["title"], item["url"], "India" if ctx.india_filter else "",
                            find_posted_date_in_text(text), text, "browser", item["url"]))
        if ctx.full(jobs):
            break
    return jobs


def is_international(c: dict) -> bool:
    return c.get("region") == "international"


def ctx_for(c: dict, ctx: Ctx) -> Ctx:
    return replace(ctx, abroad=True) if is_international(c) and ctx.india_only else ctx


def apply_region(c: dict, jobs: list[Job]) -> list[Job]:
    """International companies: keep India jobs, plus jobs abroad whose posting offers relocation."""
    if not is_international(c):
        return jobs
    kept = []
    for j in jobs:
        if is_india(j.location):
            kept.append(j)
        elif offers_relocation(j.description):
            j.relocation = True
            kept.append(j)
    return kept


ADAPTERS = {
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "smartrecruiters": smartrecruiters,
    "workday": workday,
    "oracle": oracle,
    "amazon": amazon,
    "atlassian": atlassian,
    "browser": browser_page,
}
