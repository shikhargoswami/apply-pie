"""The Workday and SmartRecruiters adapters, against canned replies (no network)."""
from datetime import datetime, timedelta, timezone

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


def test_workday_gives_every_role_its_share_and_keeps_india_only():
    # 40 Business Analyst postings abroad come first; the one India Software Engineer job must still be found.
    def post(url, body):
        if body["searchText"] == "Business Analyst":
            posts = [{"title": "Business Analyst", "externalPath": f"/job/ba{i}", "postedOn": "Posted Today"}
                     for i in range(body["offset"], body["offset"] + 20)]
        else:
            posts = [{"title": "Software Engineer", "externalPath": "/job/se1", "postedOn": "Posted 2 Days Ago"}]
        return {"jobPostings": posts}

    def get(url, params):
        india = url.endswith("/job/se1")
        return {"jobPostingInfo": {"title": "Software Engineer" if india else "Business Analyst",
                                   "location": "Bengaluru, India" if india else "Austin, TX",
                                   "country": {"descriptor": "India" if india else "United States of America"},
                                   "jobDescription": "<p>3+ years</p>", "jobReqId": url[-4:]}}

    http = FakeHttp(post, get)
    cfg = {"name": "Acme", "ats": "workday", "host": "acme.wd1.myworkdayjobs.com", "tenant": "acme", "site": "Ext"}
    jobs = workday(cfg, _ctx(http, ["Business Analyst", "Software Engineer"]))
    assert [j.title for j in jobs] == ["Software Engineer"] and jobs[0].location == "Bengaluru, India"
    ba_details = [c for c in http.calls if c[0] == "GET" and "/ba" in c[1]]
    assert len(ba_details) == 30                                     # 60 // 2 roles, not all 60
    ba_pages = [c for c in http.calls if c[0] == "POST" and c[2]["searchText"] == "Business Analyst"]
    assert len(ba_pages) == 2                                        # stops paging once the share is used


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


def test_workday_skips_details_for_jobs_clearly_abroad():
    places = {"/job/a": "Austin, TX", "/job/b": "Bengaluru, India", "/job/c": "3 Locations", "/job/d": "Remote"}

    def post(url, body):
        return {"jobPostings": [{"title": "Data Analyst", "externalPath": p, "postedOn": "Posted Today",
                                 "locationsText": loc} for p, loc in places.items()]}

    http = FakeHttp(post, lambda url, params: {"jobPostingInfo": {"title": "Data Analyst", "location": "Pune, India"}})
    cfg = {"name": "Acme", "ats": "workday", "host": "acme.wd1.myworkdayjobs.com", "tenant": "acme", "site": "Ext"}
    workday(cfg, _ctx(http, ["Data Analyst"]))
    opened = sorted(c[1].rsplit("/", 1)[1] for c in http.calls if c[0] == "GET")
    assert opened == ["b", "c", "d"]                                     # Austin is never opened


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
