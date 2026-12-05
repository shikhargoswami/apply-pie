"""The Workday and SmartRecruiters adapters, against canned replies (no network)."""
from datetime import datetime, timedelta, timezone

import pytest

from jobagent.config import DEFAULTS
from jobagent.detect import _page_text, is_public_url
from jobagent.matching import build_title_matcher
from jobagent.models import Job
from jobagent.report import referral_message
from jobagent.sources import Ctx, smartrecruiters, workday

RECENT = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()


class FakeHttp:
    def __init__(self, post=None, get=None):
        self.post, self.get, self.calls = post, get, []

    def post_json(self, url, body, **kw):
        self.calls.append(("POST", url, body))
        return self.post(url, body)

    def get_json(self, url, **kw):
        self.calls.append(("GET", url, kw.get("params")))
        return self.get(url, kw.get("params") or {})


def _ctx(http, roles):
    return Ctx(roles=roles, title_ok=build_title_matcher(roles, []), http=http, max_age_days=30)


def test_smartrecruiters_asks_for_india_and_reads_details():
    def get(url, params):
        if url.endswith("/postings"):
            assert params["country"] == "in" and params["q"] == "Product Manager"
            return {"content": [
                {"id": "1", "name": "Product Manager", "releasedDate": RECENT, "location": {"fullLocation": "Pune, India"}},
                {"id": "2", "name": "Chef", "releasedDate": RECENT, "location": {"fullLocation": "Pune, India"}},
                {"id": "3", "name": "Product Manager II", "releasedDate": "2020-01-01T00:00:00Z",
                 "location": {"fullLocation": "Pune, India"}}]}
        return {"postingUrl": "https://jobs.example/1", "jobAd": {"sections": {"a": {"text": "<b>4 years</b>"}}}}

    http = FakeHttp(get=get)
    jobs = smartrecruiters({"name": "Acme", "ats": "smartrecruiters", "slug": "Acme"}, _ctx(http, ["Product Manager"]))
    assert [(j.title, j.url, j.description) for j in jobs] == [("Product Manager", "https://jobs.example/1", "4 years")]
    assert sum(1 for c in http.calls if c[1].endswith("/postings/1")) == 1  # the old and off-role ones aren't opened


def test_broken_referral_template_does_not_crash():
    job = Job("Acme", "PM", "https://x")
    for template in ("Hi {referrer, I saw {role}", "Hi {}"):
        assert referral_message(job, {**DEFAULTS, "message_template": template}) == template


def test_company_links_must_be_public_websites():
    for url in ("http://169.254.169.254/opc/v1/instance/", "http://localhost:8000/admin", "http://10.0.0.5/",
                "http://app-dev:8000/", "file:///etc/passwd", "ftp://example.com/"):
        assert not is_public_url(url), url


def test_only_admins_get_the_headless_browser(monkeypatch):
    from jobagent import browser
    opened = []
    monkeypatch.setattr(browser, "render_links", lambda url: opened.append(url) or "")

    class Down:
        def request(self, *a, **kw):
            raise OSError("no network in tests")

    _page_text(Down(), "https://careers.example.com", allow_browser=False)
    assert not opened
    _page_text(Down(), "https://careers.example.com", allow_browser=True)
    assert opened == ["https://careers.example.com"]


def test_rate_limits_back_off_instead_of_opening_a_browser(monkeypatch):
    import httpx
    import pytest
    from jobagent import browser, http
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    opened = []
    monkeypatch.setattr(browser, "fetch_via_browser", lambda *a, **k: opened.append(a) or {"ok": True})
    client = http.Http(retries=1)
    for status, expect_browser in ((429, False), (403, True)):
        client.client = httpx.Client(transport=httpx.MockTransport(lambda req, s=status: httpx.Response(s)))
        opened.clear()
        if expect_browser:
            assert client.get_json("https://x.example/jobs", browser_origin="https://x.example") == {"ok": True}
        else:
            with pytest.raises(http.Blocked):
                client.get_json("https://x.example/jobs", browser_origin="https://x.example")
        assert bool(opened) is expect_browser, status


def test_all_workday_sites_share_one_pace():
    from jobagent import http
    client = http.Http()
    client._throttle("https://nvidia.wd5.myworkdayjobs.com/wday/cxs/x/jobs")
    client._throttle("https://adobe.wd3.myworkdayjobs.com/wday/cxs/y/jobs")
    client._throttle("https://boards-api.greenhouse.io/v1/boards/z/jobs")
    assert set(client._last_hit) == {"myworkdayjobs.com", "boards-api.greenhouse.io"}


def test_rate_limited_companies_get_a_second_try(monkeypatch):
    from jobagent import pipeline
    from jobagent.models import SourceResult
    tries = {}

    def fake(c, ctx):
        tries[c["name"]] = tries.get(c["name"], 0) + 1
        limited = c["name"] == "Busy" and tries["Busy"] == 1
        return SourceResult(c["name"], c["ats"], [], "Blocked: HTTP 429" if limited else "")

    monkeypatch.setattr(pipeline, "fetch_company", fake)
    monkeypatch.setattr(pipeline.time, "sleep", lambda s: None)
    results = pipeline.fetch_all([{"name": "Busy", "ats": "workday"}, {"name": "Calm", "ats": "greenhouse"}], None)
    assert tries == {"Busy": 2, "Calm": 1} and not any(r.error for r in results)


def _workday_site(facets, india_jobs, other_jobs=()):
    """A fake Workday site: unfiltered results carry the facets; filtered results are the India jobs whose title
    contains the search text, 20 a page."""
    def post(url, body):
        if not body["appliedFacets"]:
            return {"facets": facets, "jobPostings": [{"title": t, "externalPath": f"/job/x{i}", "postedOn": "Posted Today"}
                                                      for i, t in enumerate(other_jobs)]}
        hits = [(i, t) for i, t in enumerate(india_jobs) if body["searchText"].lower() in t.lower()]
        page = hits[body["offset"]:body["offset"] + 20]
        return {"total": len(hits),
                "jobPostings": [{"title": t, "externalPath": f"/job/in{i}", "postedOn": "Posted Today"} for i, t in page]}

    def get(url, params):
        return {"jobPostingInfo": {"title": "Data Analyst", "location": "Bengaluru, India",
                                   "country": {"descriptor": "India"}, "jobReqId": url.rsplit("/", 1)[1]}}
    return FakeHttp(post, get)


WD = {"name": "Acme", "ats": "workday", "host": "acme.wd1.myworkdayjobs.com", "tenant": "acme", "site": "Ext"}


def test_workday_reads_every_india_job_through_its_country_filter():
    facets = [{"facetParameter": "Location_Country", "values": [{"descriptor": "United States", "id": "us"},
                                                                {"descriptor": "India", "id": "in"}]},
              {"facetParameter": "locations", "values": [{"descriptor": "Bengaluru, India", "id": "blr"}]}]
    http = _workday_site(facets, ["Data Analyst"] * 45, other_jobs=["Data Analyst"] * 20)
    jobs = workday(WD, _ctx(http, ["Data Analyst"]))
    assert len(jobs) == 45                                               # no cap: all three pages read
    applied = [c[2]["appliedFacets"] for c in http.calls if c[0] == "POST" and c[2]["appliedFacets"]]
    assert applied and all(a == {"Location_Country": ["in"]} for a in applied)  # the country filter wins
    assert not [c for c in http.calls if c[0] == "GET" and "/x" in c[1]]       # no detail pages for other countries


def test_workday_uses_india_locations_when_there_is_no_country_filter():
    facets = [{"facetParameter": "locations", "values": [
        {"descriptor": "Austin, TX", "id": "aus"}, {"descriptor": "Bangalore, Karnataka", "id": "blr"},
        {"descriptor": "Bhubaneswar, Odisha", "id": "bbsr"}, {"descriptor": "Jakarta, Indonesia", "id": "jkt"}]}]
    http = _workday_site(facets, ["Data Analyst"] * 3)
    assert len(workday(WD, _ctx(http, ["Data Analyst"]))) == 3
    applied = [c[2]["appliedFacets"] for c in http.calls if c[0] == "POST" and c[2]["appliedFacets"]]
    assert applied[0] == {"locations": ["blr", "bbsr"]}                  # Indian cities only, not Indonesia


def test_workday_skips_a_company_with_no_india_location():
    facets = [{"facetParameter": "Location_Country", "values": [{"descriptor": "Germany", "id": "de"}]}]
    http = _workday_site(facets, [], other_jobs=["Data Analyst"] * 5)
    assert workday(WD, _ctx(http, ["Data Analyst"])) == []
    assert [c[0] for c in http.calls] == ["POST"]                        # one look, nothing else


def test_workday_reads_a_short_india_list_once_for_every_role():
    facets = [{"facetParameter": "Location_Country", "values": [{"descriptor": "India", "id": "in"}]}]
    http = _workday_site(facets, ["Data Analyst", "Product Manager", "Chef"] * 10)   # 30 India jobs, 2 pages
    roles = ["Data Analyst", "Product Manager", "Business Analyst", "Data Scientist"]
    jobs = workday(WD, _ctx(http, roles))
    assert sorted({j.title for j in jobs}) == ["Data Analyst"]           # the fake's details all say Data Analyst
    assert len(jobs) == 20                                               # 10 analysts + 10 PMs, no chefs
    posts = [c[2] for c in http.calls if c[0] == "POST"]
    assert len(posts) == 3 and all(b["searchText"] == "" for b in posts)  # look, then 2 pages: not 4 role searches


def test_workday_searches_a_long_india_list_role_by_role():
    facets = [{"facetParameter": "Location_Country", "values": [{"descriptor": "India", "id": "in"}]}]
    http = _workday_site(facets, ["Data Analyst"] * 5 + ["Chef"] * 200)  # 11 pages > 3 per role
    assert len(workday(WD, _ctx(http, ["Data Analyst"]))) == 5
    texts = [c[2]["searchText"] for c in http.calls if c[0] == "POST"]
    assert texts == ["", "", "Data Analyst"]                             # look, count, then the role search


def test_still_rate_limited_companies_fall_back_to_the_browser(monkeypatch):
    from types import SimpleNamespace
    from jobagent import pipeline
    from jobagent.models import SourceResult
    closed = []
    ctx = SimpleNamespace(http=SimpleNamespace(browser_on_rate_limit=False, close_browser=lambda: closed.append(1)))
    seen = []

    def fake(c, ctx_):
        seen.append(ctx_.http.browser_on_rate_limit)
        ok = ctx_.http.browser_on_rate_limit
        return SourceResult(c["name"], c["ats"], [], "" if ok else "Blocked: HTTP 429")

    monkeypatch.setattr(pipeline, "fetch_company", fake)
    monkeypatch.setattr(pipeline.time, "sleep", lambda s: None)
    results = pipeline.fetch_all([{"name": "Busy", "ats": "workday"}], ctx)
    assert seen == [False, False, True] and not results[0].error         # paced retry, then the browser
    assert closed == [1]                                                 # the browser is closed afterwards



def test_oracle_reads_past_the_first_50_until_jobs_get_too_old():
    from jobagent.sources import oracle
    old = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()

    def get(url, params):
        if url.endswith("Details"):
            return {"items": [{"ExternalDescriptionStr": "3 years"}]}
        offset = int(params["finder"].split("offset=")[1].split(",")[0])
        if offset >= 150:
            raise AssertionError("kept paging after reaching old jobs")
        rows = [{"Id": f"{offset + i}", "Title": "Business Analyst", "PrimaryLocationCountry": "IN",
                 "PrimaryLocation": "Mumbai", "PostedDate": RECENT if offset + i < 120 else old} for i in range(50)]
        return {"items": [{"requisitionList": rows}]}

    jobs = oracle({"name": "Bank", "ats": "oracle", "host": "x.oraclecloud.com", "site_number": "CX"},
                  _ctx(FakeHttp(get=get), ["Business Analyst"]))
    assert len(jobs) == 120                                              # 3 pages read, stopped at old jobs


def test_last_resort_reuses_one_browser_page_per_company(monkeypatch):
    import httpx
    from jobagent import browser, http
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    opened, fetched, closed = [], [], []

    class FakeSession:
        def __init__(self, origin):
            opened.append(origin)

        def fetch(self, method, url, body=None, params=None):
            fetched.append(url)
            return {"ok": url}

        def close(self):
            closed.append(1)

    monkeypatch.setattr(browser, "Session", FakeSession)
    sent = []
    client = http.Http(retries=3)
    client.client = httpx.Client(transport=httpx.MockTransport(lambda req: sent.append(1) or httpx.Response(429)))
    client.browser_on_rate_limit = True
    for n in range(3):
        assert client.get_json(f"https://a.example/job/{n}", browser_origin="https://a.example") == {"ok": f"https://a.example/job/{n}"}
    assert opened == ["https://a.example"] and len(fetched) == 3        # one page, three requests through it
    assert len(sent) == 1                                                # after the first 429, straight to the page
    client.get_json("https://b.example/x", browser_origin="https://b.example")
    assert opened == ["https://a.example", "https://b.example"] and closed == [1]  # one Chromium at a time
    client.close_browser()
    assert closed == [1, 1]


def test_workday_detail_pages_are_read_once_across_searches():
    facets = [{"facetParameter": "Location_Country", "values": [{"descriptor": "India", "id": "in"}]}]
    saved = {}

    class Details:
        get = saved.get

        def put(self, url, data):
            saved[url] = data

    for run in range(2):
        http = _workday_site(facets, ["Data Analyst"] * 5)
        ctx = _ctx(http, ["Data Analyst"])
        ctx.details = Details()
        assert len(workday(WD, ctx)) == 5                                # same jobs both times
        gets = [c for c in http.calls if c[0] == "GET"]
        assert len(gets) == (5 if run == 0 else 0)                       # second search asks Workday for no details



def test_browser_session_retries_when_the_page_redirects_itself():
    from jobagent import browser

    class Page:
        calls = 0
        def evaluate(self, script, args):
            Page.calls += 1
            if Page.calls == 1:
                raise RuntimeError("Page.evaluate: Execution context was destroyed, most likely because of a navigation.")
            return '{"jobPostings": []}'
        def wait_for_load_state(self, *a, **k): pass
        def wait_for_timeout(self, *a): pass

    s = browser.Session.__new__(browser.Session)
    s.page = Page()
    assert s.fetch("POST", "https://x.wd1.myworkdayjobs.com/wday/cxs/x/y/jobs", {}) == {"jobPostings": []}
    assert Page.calls == 2


def test_browser_session_waits_and_retries_when_rate_limited():
    from jobagent import browser

    class Page:
        calls, waited = 0, []
        def evaluate(self, script, args):
            Page.calls += 1
            if Page.calls < 3:
                raise RuntimeError("Page.evaluate: Error: HTTP 429")
            return '{"ok": true}'
        def wait_for_load_state(self, *a, **k): pass
        def wait_for_timeout(self, ms): Page.waited.append(ms)

    s = browser.Session.__new__(browser.Session)
    s.page = Page()
    assert s.fetch("GET", "https://x.wd1.myworkdayjobs.com/wday/cxs/x/y/job/1") == {"ok": True}
    assert Page.waited == [20000, 40000]


def test_browser_sites_run_alongside_api_companies(monkeypatch):
    import threading
    from jobagent import pipeline
    from jobagent.models import SourceResult
    browser_started = threading.Event()

    def fake(c, ctx):
        if c["ats"] == "browser":
            browser_started.set()
        else:  # an API company that only finishes once a browser site has started: proves they overlap
            assert browser_started.wait(5), "browser sites waited for the API companies"
        return SourceResult(c["name"], c["ats"], [], "")

    monkeypatch.setattr(pipeline, "fetch_company", fake)
    companies = [{"name": "Api", "ats": "greenhouse"}, {"name": "Site", "ats": "browser"}, {"name": "Api2", "ats": "lever"}]
    assert [r.company for r in pipeline.fetch_all(companies, None)] == ["Api", "Api2", "Site"]


def test_a_403_during_the_rescue_frees_the_browser_slot_first(monkeypatch):
    """An open rescue page holds the only Chromium slot; a 403 from the next company must not wait on it."""
    import httpx
    from jobagent import browser, http
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    closed, slot_free_at_fallback = [], []

    class OpenPage:
        def close(self):
            closed.append(1)

    client = http.Http(retries=1)
    client.client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(403)))
    client.browser_on_rate_limit = True
    client._session = ("https://a.example", OpenPage())               # company A's rescue page is still open
    monkeypatch.setattr(browser, "fetch_via_browser",
                        lambda *a, **k: slot_free_at_fallback.append(client._session is None) or {"ok": 1})
    assert client.get_json("https://b.example/jobs", browser_origin="https://b.example") == {"ok": 1}
    assert closed == [1] and slot_free_at_fallback == [True]


def test_a_failed_chromium_start_gives_the_slot_back(monkeypatch):
    import sys
    import types

    import pytest
    from jobagent import browser

    def broken():
        raise RuntimeError("Chromium ran out of memory")
    monkeypatch.setitem(sys.modules, "playwright.sync_api", types.SimpleNamespace(sync_playwright=broken))
    with pytest.raises(RuntimeError):
        browser._Browser().__enter__()
    assert browser._slots.acquire(blocking=False)                      # still free for the next browser
    browser._slots.release()


def test_past_the_cutoff_companies_are_skipped_and_marked(monkeypatch):
    """The email goes out on the hour: companies not reached by the cut-off are skipped (and retried next time)."""
    import httpx
    from jobagent import pipeline
    from jobagent.http import OUT_OF_TIME, Blocked, Http
    client = Http()
    client.client = httpx.Client(transport=httpx.MockTransport(lambda req: (_ for _ in ()).throw(AssertionError("sent"))))
    client.deadline = 0                                                  # long past
    with pytest.raises(Blocked, match="out of time"):
        client.get_json("https://boards-api.greenhouse.io/v1/boards/x/jobs")
    ctx = _ctx(client, ["Data Analyst"])
    slept = []
    monkeypatch.setattr(pipeline.time, "sleep", slept.append)
    results = pipeline.fetch_all([{"name": "Acme", "ats": "greenhouse", "slug": "x"}], ctx)
    assert results[0].error == f"Blocked: {OUT_OF_TIME}" and not results[0].jobs and not slept
