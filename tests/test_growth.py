"""Landing page, sign-up → onboarding flow, anonymous landing analytics and activation tracking."""
from datetime import datetime, timezone

import pytest

import jobagent.pipeline as pipeline
from conftest import signup
from jobagent import analytics
from jobagent.config import DEFAULTS, SITE_URL
from jobagent.matching import build_title_matcher
from jobagent.models import Job, SourceResult
from jobagent.report import referral_message

BROWSER = {"user-agent": "Mozilla/5.0 (Macintosh) Chrome/130 Safari/537.36"}
SAME_SITE = {**BROWSER, "origin": "http://testserver"}


def _events(db, kind):
    analytics.flush()
    with db.connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM events WHERE kind=?", (kind,))]


# ------------------------------------------------------------------ landing page

def test_landing_page_content_and_seo(client, db):
    signup(client)
    client.post("/logout")
    page = client.get("/", headers=BROWSER).text
    for text in ("Fresh jobs.", "Before the crowd.", 'action="/signup"', 'name="role"', 'data-section="faq"',
                 'data-cta="hero"', "companies", 'property="og:image"', "Free during beta"):
        assert text in page, text
    n = sum(1 for c in db.list_companies() if c["status"] == "active" and c["enabled"])
    assert f"{n} companies" in page
    assert 'name="robots" content="noindex, nofollow"' in page          # non-production sites stay out of search engines


def test_robots_and_sitemap(client):
    robots = client.get("/robots.txt").text
    assert "Disallow: /admin" in robots and f"Sitemap: {SITE_URL}/sitemap.xml" in robots
    assert f"<loc>{SITE_URL}/</loc>" in client.get("/sitemap.xml").text


# ------------------------------------------------------------------ sign-up → onboarding → first search

def test_signup_carries_role_and_needs_no_confirm(client, db):
    page = client.get("/signup?role=Data%20Scientist").text
    assert "Let's find you Data Scientist jobs" in page and 'value="Data Scientist"' in page
    r = client.post("/signup", data={"email": "new@example.com", "password": "secret123", "role": "Data Scientist",
                                     "agree": "true", "name": "Asha"},
                    follow_redirects=False)
    assert r.headers["location"] == "/welcome"
    user = db.get_user_by_email("new@example.com")
    s = db.user_settings(user)
    assert s["roles"] == ["Data Scientist"] and s["onboarded"] is False
    assert _events(db, "signup")[0]["meta"] == "Data Scientist"


def test_onboarding_gate_and_first_search(client, db, monkeypatch):
    started = []
    monkeypatch.setattr("jobagent.web.run", lambda **kw: started.append(kw))
    monkeypatch.setattr("jobagent.web.threading.Thread",
                        lambda target, kwargs, daemon: type("T", (), {"start": lambda self: target(**kwargs)})())
    signup(client, email="o@example.com", onboard=False)
    assert client.get("/jobs", follow_redirects=False).headers["location"] == "/welcome"
    client.post("/welcome", data={"roles": "", "years_experience": "2"})
    assert client.get("/welcome/2", follow_redirects=False).headers["location"] == "/welcome"   # roles required
    client.post("/welcome", data={"roles": "Software Engineer, software engineer, DevOps Engineer", "years_experience": "2.5"})
    r = client.post("/welcome/2", data={"run_hour": "8", "include_abroad": "true", "name": "Om",
                                        "current_title": "SDE at Infosys", "experience_summary": "built payment APIs"},
                    follow_redirects=False)
    assert r.headers["location"] == "/jobs?welcome=1"
    s = db.user_settings(db.get_user_by_email("o@example.com"))
    assert s["roles"] == ["Software Engineer", "DevOps Engineer"] and s["years_experience"] == 2.5
    assert s["onboarded"] and s["run_hour"] == 8 and s["current_title"] == "SDE at Infosys"
    assert started == [{"user_ids": [db.get_user_by_email("o@example.com")["id"]], "send_email": True, "wait": True}]
    jobs = client.get("/jobs?welcome=1").text
    assert "Your first batch is baking" in jobs and "Get started with" in jobs
    kinds = {e["kind"] for e in _events(db, "onboarding_done") + _events(db, "first_search_started")}
    assert kinds == {"onboarding_done", "first_search_started"}


def test_users_still_onboarding_are_skipped_by_searches(db, monkeypatch):
    from jobagent.auth import hash_password
    db.create_user("first@example.com", hash_password("secret123"), "F")
    db.create_user("new@example.com", hash_password("secret123"), "N")   # no roles yet
    fetched = []
    monkeypatch.setattr(pipeline, "fetch_all", lambda companies, ctx: fetched.append(ctx.roles) or [])
    out = pipeline.run(send_email=False)
    assert fetched == [] and out["status"] == "skipped"


# ------------------------------------------------------------------ anonymous landing analytics

def test_anonymous_landing_events_are_allowed_listed_capped_and_same_site(client, db, monkeypatch):
    client.post("/e", data={"kind": "landing_cta", "meta": "hero"}, headers=SAME_SITE)
    client.post("/e", data={"kind": "role_entered", "meta": "  Data Scientist "}, headers=SAME_SITE)
    client.post("/e", data={"kind": "copy_referral"}, headers=SAME_SITE)            # product event needs a login
    client.post("/e", data={"kind": "landing_cta"}, headers={**BROWSER, "origin": "https://evil.example"})
    client.post("/e", data={"kind": "landing_cta"}, headers={"user-agent": "python-requests", "origin": "http://testserver"})
    assert [e["meta"] for e in _events(db, "landing_cta")] == ["hero"]
    assert _events(db, "role_entered")[0]["meta"] == "data scientist"
    assert not _events(db, "copy_referral")
    monkeypatch.setattr(analytics, "ANON_DAILY_LIMIT", 3)
    analytics._anon_counts.clear()
    for _ in range(10):
        client.post("/e", data={"kind": "scroll_depth", "meta": "25"}, headers=SAME_SITE)
    assert len(_events(db, "scroll_depth")) == 3


def test_landing_metrics(client, db):
    client.get("/", headers=BROWSER)
    for kind, meta in [("landing_cta", "hero"), ("scroll_depth", "25"), ("scroll_depth", "50"), ("section_view", "how"),
                       ("faq_open", "free"), ("role_entered", "Data Scientist")]:
        client.post("/e", data={"kind": kind, "meta": meta}, headers=SAME_SITE)
    m = analytics.metrics(7)
    lp = m["landing"]
    assert lp["visitors"] == 1 and lp["ctr"] == 100.0 and lp["role_typed"] == 1
    assert [s["value"] for s in lp["scroll"]] == [1, 1, 0, 0]   # reached 25 / 50 / 75 / 100 %
    assert m["demand"] == [{"name": "data scientist", "value": 1}]
    assert lp["faq"] == [{"name": "free", "value": 1}]
    assert all(f["name"] != "scroll_depth" for f in m["feature_use"])  # landing events aren't product features


# ------------------------------------------------------------------ activation + email

def test_first_email_event_once_and_tracked_links(db, monkeypatch):
    from jobagent.auth import hash_password
    bodies = []
    monkeypatch.setattr(pipeline, "mail_configured", lambda: True)
    monkeypatch.setattr(pipeline, "send_report", lambda to, subj, body, path, text="": bodies.append(body))
    uid = db.create_user("e@example.com", hash_password("secret123"), "E")
    db.save_user_settings(uid, {"roles": ["Software Engineer"], "onboarded": True})
    user = db.get_user(uid)
    job = Job("Acme", "Software Engineer", "https://a/1", "Pune", datetime.now(timezone.utc),
              "2-4 years of experience", ext_id="1")
    pipeline.deliver(user, [SourceResult("Acme", "greenhouse", [job])], send_email=True, mark_seen=None)
    pipeline.deliver(user, [SourceResult("Acme", "greenhouse", [])], send_email=True, mark_seen=None)
    assert len(_events(db, "first_email")) == 1
    assert f"{SITE_URL}/jobs?ref=email" in bodies[0] and f"{SITE_URL}/settings?ref=email" in bodies[0]
    assert len(bodies) == 1                                 # no empty daily email after the first one
    assert db.recent_runs(uid)[0]["message"] == "No new jobs, so no email was sent."


# ------------------------------------------------------------------ role-agnostic matching and messages

@pytest.mark.parametrize("roles, title, ok", [
    (["Software Engineer"], "Senior Software Engineer II", True),
    (["Software Engineer"], "Software Engineers - Payments", True),
    (["Data Scientist"], "Lead Data Scientist", True),
    (["Data Scientist"], "Data Science Manager", False),
    (["Product Designer"], "Senior Product Designer", True),
    (["Sales"], "Enterprise Sales Lead", True),
    (["Engineering Manager"], "Engineering Managers", True),
])
def test_matching_works_for_any_role(roles, title, ok):
    assert build_title_matcher(roles, [])(title) is ok


def test_default_referral_message_reads_naturally_with_or_without_profile():
    job = Job("Acme", "Data Analyst", "https://acme/1", ext_id="1")
    bare = referral_message(job, {**DEFAULTS, "years_experience": 3})
    assert "3 years of experience. Would you" in bare and "as a" not in bare and "{" not in bare
    full = referral_message(job, {**DEFAULTS, "years_experience": 3, "current_title": "Analyst at Zomato",
                                  "experience_summary": "built SQL dashboards"})
    assert "3 years of experience as a Analyst at Zomato, where I built SQL dashboards." in full
