from conftest import signup


def test_health_reports_env_and_version(client):
    body = client.get("/healthz").json()
    assert body["ok"] and body["env"] == "test" and body["version"]


def test_first_visit_goes_to_signup_and_first_user_is_admin(client, db):
    assert client.get("/login", follow_redirects=False).headers["location"] == "/signup"
    signup(client)
    assert db.get_user_by_email("a@example.com")["is_admin"]


def test_logged_out_page_offers_create_account(client):
    signup(client)
    client.post("/logout")
    page = client.get("/login")
    assert page.status_code == 200
    assert 'href="/signup"' in page.text and "Create an account" in page.text


def test_second_signup_is_open_and_not_admin(client, db):
    signup(client)
    client.post("/logout")
    signup(client, email="b@example.com")
    assert not db.get_user_by_email("b@example.com")["is_admin"]


def test_signup_can_be_closed(client, monkeypatch):
    signup(client)
    client.post("/logout")
    monkeypatch.setenv("ALLOW_SIGNUP", "0")
    assert client.get("/signup").url.path == "/login"
    assert 'href="/signup"' not in client.get("/login").text


def test_signup_validation(client, db):
    signup(client)
    client.post("/logout")
    client.post("/signup", data={"email": "a@example.com", "password": "secret123", "confirm": "secret123", "agree": "true"})
    client.post("/signup", data={"email": "b@example.com", "password": "secret123", "confirm": "secret123"})  # no consent
    client.post("/signup", data={"email": "d@example.com", "password": "secret123", "agree": "true", "name": "  "})  # no name
    client.post("/signup", data={"email": "c@example.com", "password": "short", "confirm": "short"})
    assert db.user_count() == 1


def test_login_logout_and_protected_pages(client):
    signup(client)
    client.post("/logout")
    assert client.get("/jobs").url.path == "/login"
    assert client.post("/login", data={"email": "a@example.com", "password": "nope1234"}).url.path == "/login"
    assert client.post("/login", data={"email": "a@example.com", "password": "secret123"}).url.path == "/jobs"


def test_users_cannot_see_each_others_applications(client, db):
    signup(client)
    a = db.get_user_by_email("a@example.com")
    db.add_manual_application(a["id"], "Acme", "Secret PM Role", "https://x", None, "Applied", "")
    client.post("/logout")
    signup(client, email="b@example.com")
    assert "Secret PM Role" not in client.get("/applied").text


def test_dismiss_never_redirects_off_site(client):
    signup(client)
    r = client.post("/notifications/dismiss", headers={"referer": "https://evil.example/x"}, follow_redirects=False)
    assert r.status_code == 403                       # cross-site posts are blocked outright
    r = client.post("/notifications/dismiss", headers={"referer": "http://testserver/companies"}, follow_redirects=False)
    assert r.headers["location"].endswith("/companies")


def test_non_prod_badge(client):
    signup(client)
    assert "TEST" in client.get("/jobs").text


def test_branding(client):
    signup(client)
    page = client.get("/jobs").text
    assert "<title>TEST · Apply Pie</title>" in page and "Job Agent" not in page   # non-prod sites say so in the tab


def test_landing_page_for_visitors(client):
    signup(client)
    client.post("/logout")
    page = client.get("/")
    assert page.status_code == 200 and "easy as pie" in page.text and 'href="/signup"' in page.text


def test_home_sends_logged_in_users_to_jobs(client):
    signup(client)
    assert client.get("/", follow_redirects=False).headers["location"] == "/jobs"


def test_static_assets_served(client):
    assert client.get("/static/app.css").status_code == 200
    assert client.get("/static/logo.svg").status_code == 200


def test_jobs_page_offers_referral_copy(client, db):
    from jobagent.models import Job
    signup(client)
    a = db.get_user_by_email("a@example.com")
    db.save_user_settings(a["id"], {"candidate_name": "Asha"})
    db.mark_sent(a["id"], [Job("Acme", "Product Manager", "https://acme.test/jobs/77", "Pune", ext_id="77",
                               priority="P1 - Posted < 24h", exp_text="2-4 yrs")], emailed=True)
    page = client.get("/jobs").text
    assert "Product Manager" in page and "Referral msg" in page
    assert "Acme (https://acme.test/jobs/77)" in page   # default template filled in
    assert 'data-group="P1"' in page


def test_production_title_has_no_environment_label(client, monkeypatch):
    import jobagent.web as web
    monkeypatch.setattr(web, "APP_ENV", "prod")
    signup(client)
    client.post("/logout")
    title = client.get("/login").text.split("<title>")[1].split("</title>")[0]
    assert title == "Apply Pie"


def test_settings_are_cleaned_like_onboarding(client, db):
    signup(client)
    roles = ", ".join(f"Role {i}" for i in range(20)) + ", role 1"
    client.post("/settings", data={"roles": roles, "years_experience": "-3", "message_template": "Hi {role",
                                   "max_age_days": "-5", "tolerance_months": "99"})
    s = db.user_settings(db.get_user_by_email("a@example.com"))
    assert s["roles"] == [f"Role {i}" for i in range(8)]               # capped, de-duplicated
    assert (s["years_experience"], s["max_age_days"], s["tolerance_months"]) == (0, 1, 24)
    assert client.get("/jobs").status_code == 200                       # the broken template doesn't break the page
    client.post("/settings", data={"roles": " , ", "years_experience": "2", "message_template": "x"})
    assert db.user_settings(db.get_user_by_email("a@example.com"))["roles"] == s["roles"]  # empty roles refused


def test_changing_login_email_needs_the_password(client, db):
    signup(client)
    client.post("/account", data={"name": "A", "email": "thief@example.com"})
    assert db.get_user_by_email("thief@example.com") is None
    client.post("/account", data={"name": "Renamed", "email": "a@example.com"})          # name only: no password needed
    assert db.get_user_by_email("a@example.com")["name"] == "Renamed"
    client.post("/account", data={"name": "A", "email": "new@example.com", "password": "secret123"})
    assert db.get_user_by_email("new@example.com")


def test_only_the_person_searching_sees_the_search_running(client, db, monkeypatch):
    import time
    from jobagent import pipeline
    signup(client, email="a@example.com")
    a = db.get_user_by_email("a@example.com")["id"]
    client.post("/logout")
    signup(client, email="b@example.com")
    b = db.get_user_by_email("b@example.com")["id"]
    monkeypatch.setattr(pipeline, "_running_for", {a})                 # A's search is running
    page = client.get("/jobs").text
    assert "A search is running" not in page and 'http-equiv="refresh"' not in page and "Searching" not in page

    fetched = []
    monkeypatch.setattr(pipeline, "fetch_all", lambda companies, ctx: fetched.append(ctx.roles) or [])
    with pipeline._run_lock:                                           # B clicks "Search now" meanwhile
        r = client.post("/run", data={"email": "false"}, follow_redirects=False)
        assert r.status_code == 303 and pipeline.is_running_for(b)    # queued, not refused
        assert "A search is running" in client.get("/jobs").text
    for _ in range(100):                                               # runs once A's search frees the lock
        if not pipeline.is_running_for(b):
            break
        time.sleep(0.05)
    assert fetched and not pipeline.is_running_for(b)


def test_companies_tab_links_to_each_careers_page(client, db):
    from jobagent.detect import careers_url
    signup(client)
    page = client.get("/companies").text
    live = [c for c in db.list_companies() if c["status"] == "active"]
    assert live and all(careers_url(c["config"]) for c in live)          # every built-in company has a link
    assert 'href="https://job-boards.greenhouse.io/stripe"' in page and 'target="_blank" rel="noopener"' in page
    assert careers_url({"ats": "workday", "host": "acme.wd5.myworkdayjobs.com", "site": "Ext"}) == \
        "https://acme.wd5.myworkdayjobs.com/Ext"
    assert careers_url({"ats": "browser", "url": "https://jobs.example.com/search?q={query}&p={page}"}) == \
        "https://jobs.example.com/search"
    assert careers_url({"ats": "ashby", "slug": "cursor", "careers": "https://cursor.com/careers"}) == \
        "https://cursor.com/careers"


def test_settings_roles_box_suggests_job_roles(client, db):
    from jobagent.config import ROLE_SUGGESTIONS
    assert len(ROLE_SUGGESTIONS) > 300 and "Product Manager" in ROLE_SUGGESTIONS
    assert len(set(map(str.lower, ROLE_SUGGESTIONS))) == len(ROLE_SUGGESTIONS)  # no duplicates
    signup(client)
    page = client.get("/settings").text
    assert 'data-role-picker="role-options"' in page and '<option value="Data Scientist">' in page
