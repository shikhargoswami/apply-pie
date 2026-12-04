from datetime import datetime, timedelta, timezone

from conftest import signup
from jobagent import analytics, housekeeping
from jobagent.models import Job

BROWSER = {"user-agent": "Mozilla/5.0 (Macintosh) Chrome/130 Safari/537.36"}
PHONE = {"user-agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0) Mobile/15E148 Safari"}


def _events(db, kind=None):
    analytics.flush()
    with db.connect() as con:
        sql = "SELECT * FROM events" + (" WHERE kind=?" if kind else "")
        return [dict(r) for r in con.execute(sql, (kind,) if kind else ())]


def test_admin_dashboard_is_admin_only(client, db):
    signup(client)                                   # first account = admin
    page = client.get("/admin", headers=BROWSER)
    assert page.status_code == 200
    for section in ("Admin dashboard", "Growth", "Sign-up funnel", "Acquisition", "Value delivered", "Scale &amp; health",
                    "What to watch", 'id="chart-data"'):
        assert section in page.text
    assert 'href="/admin"' in page.text              # nav tab for admins
    client.post("/logout")
    signup(client, email="b@example.com")
    assert client.get("/admin").status_code == 403
    assert 'href="/admin"' not in client.get("/jobs").text


def test_page_views_are_tracked_without_raw_ips(client, db):
    signup(client)
    client.get("/jobs", headers={**BROWSER, "x-forwarded-for": "203.0.113.9"})
    client.get("/static/app.css", headers=BROWSER)    # assets aren't page views
    client.get("/jobs", headers={"user-agent": "Googlebot/2.1"})  # bots are ignored
    views = _events(db, "view")
    jobs = [v for v in views if v["path"] == "/jobs"]
    assert len(jobs) == 1 and jobs[0]["user_id"] == 1 and jobs[0]["device"] == "desktop" and jobs[0]["ms"] is not None
    assert all("203.0.113.9" not in str(v) for v in _events(db))
    assert not [v for v in views if v["path"].startswith("/static")]


def test_paths_are_grouped_and_sources_detected(client):
    assert analytics.normalize_path("/companies/12/toggle") == "/companies/{id}/toggle"
    assert analytics.normalize_path("/reports/applypie_2026-11-01_1900.xlsx") == "/reports/{name}"
    client.get("/?ref=LinkedIn", headers=BROWSER)
    client.get("/", headers={**BROWSER, "referer": "https://www.google.com/search?q=apply+pie"})
    analytics.flush()
    m = analytics.metrics(7)
    assert {s["name"] for s in m["sources"]} >= {"linkedin", "google.com"}
    assert m["devices"][0]["name"] == "desktop"


def test_product_events_and_beacon(client, db):
    signup(client)
    client.post("/logout")
    client.post("/login", data={"email": "a@example.com", "password": "wrong-pass"})
    client.post("/login", data={"email": "a@example.com", "password": "secret123"})
    origin = {"origin": "http://testserver"}
    client.post("/e", data={"kind": "copy_referral", "meta": "Agoda"}, headers=origin)
    client.post("/e", data={"kind": "delete_everything"}, headers=origin)                       # not a known event
    client.post("/e", data={"kind": "copy_referral"}, headers={"origin": "https://evil.example"})  # other site
    kinds = [e["kind"] for e in _events(db) if e["kind"] not in ("view", "req")]
    assert kinds.count("signup") == 1 and kinds.count("login") == 1 and kinds.count("login_failed") == 1
    assert kinds.count("copy_referral") == 1 and "delete_everything" not in kinds
    client.post("/logout")
    client.post("/e", data={"kind": "copy_referral"}, headers=origin)                            # logged out
    assert [e["kind"] for e in _events(db)].count("copy_referral") == 1


def test_metrics_numbers(client, db):
    signup(client, email="a@example.com")
    client.post("/logout")
    for ua in (BROWSER, PHONE):
        client.get("/", headers=ua)
        client.get("/signup", headers=ua)
    signup(client, email="b@example.com")
    b = db.get_user_by_email("b@example.com")
    now = datetime.now(timezone.utc)
    db.mark_sent(b["id"], [Job("Agoda", "PM", "u1", "Bangkok", now, ext_id="1", priority="P1 - Posted < 24h",
                               relocation=True),
                           Job("Adobe", "PM", "u2", "Pune", now, ext_id="2", priority="P3 - Older")], emailed=True)
    job = db.user_jobs(b["id"])[0]
    db.set_applied(b["id"], job["id"], True)
    analytics.record("onboarding_done", user_id=b["id"])
    analytics.record("first_email", user_id=b["id"])
    m = analytics.metrics(30)
    assert m["kpis"]["signups"] == 2 and m["kpis"]["visitors"] >= 2
    assert m["kpis"]["delivered"] == 2 and m["kpis"]["applied"] == 1 and m["kpis"]["apply_rate"] == 50.0
    funnel = {f["name"]: f["value"] for f in m["funnel"]}
    assert funnel["Created an account"] == 2 and funnel["Finished onboarding"] == 1
    assert funnel["Received their first job email"] == 1 and funnel["Marked a job applied"] == 1
    assert m["activation"]["onboarded_pct"] == 50.0 and m["activation"]["hours_to_first_email"] is not None
    assert m["delivery"]["fresh_share"] == 50.0 and m["delivery"]["abroad_share"] == 50.0
    assert m["series"]["users_total"][-1] == 2 and len(m["series"]["days"]) == 30
    assert {u["email"] for u in m["users"]} == {"a@example.com", "b@example.com"}
    assert m["signals"]


def test_admin_can_manage_admins_but_not_lock_themselves_out(client, db):
    signup(client)
    client.post("/logout")
    signup(client, email="b@example.com")
    client.post("/logout")
    client.post("/login", data={"email": "a@example.com", "password": "secret123"})
    b = db.get_user_by_email("b@example.com")
    client.post(f"/admin/users/{b['id']}/admin", data={"make_admin": "true"})
    assert db.get_user(b["id"])["is_admin"]
    r = client.post("/admin/users/1/admin", data={"make_admin": "false"})
    assert db.get_user(1)["is_admin"] and "remove your own admin access" in r.text


def test_cli_grants_admin(db, capsys, monkeypatch):
    import sys

    from jobagent.__main__ import main
    from jobagent.auth import hash_password
    db.create_user("first@example.com", hash_password("secret123"), "F")
    db.create_user("ops@example.com", hash_password("secret123"), "O")
    monkeypatch.setattr(sys, "argv", ["jobagent", "admin", "ops@example.com"])
    main()
    assert db.get_user_by_email("ops@example.com")["is_admin"]


def test_scanners_and_gate_only_visits_are_not_counted_as_visitors(client, db, monkeypatch):
    monkeypatch.setenv("PRIVATE_MODE", "1")
    monkeypatch.setenv("ACCESS_CODE", "letmein")
    scanner = {**BROWSER, "x-forwarded-for": "198.51.100.7"}
    for path in ("/", "/.env", "/wp-login.php", "/.git/config"):    # browser-like UA, but probing for secrets
        client.get(path, headers=scanner)
    client.get("/", headers={**PHONE, "x-forwarded-for": "198.51.100.8"})    # lands on the gate, leaves
    guest = {**BROWSER, "x-forwarded-for": "198.51.100.9"}                    # invited: enters the code
    client.get("/", headers=guest)
    client.post("/gate", data={"code": "letmein", "next": "/"}, headers=guest)
    client.get("/", headers=guest)
    kinds = {e["kind"] for e in _events(db)}
    assert {"probe", "gate_view", "view"} <= kinds
    m = analytics.metrics(7)
    assert m["kpis"]["visitors"] == 1 and m["kpis"]["scanners"] == 1 and m["kpis"]["gate_only"] == 1
    assert {p["name"] for p in m["pages"]} == {"/"}
    assert not {f["name"] for f in m["feature_use"]} & analytics.LOG_KINDS


def test_probe_paths():
    for path in ("/.env", "/.env.production", "/.git/config", "/.aws/credentials", "/wp-admin/", "/xmlrpc.php",
                 "/config.js", "/settings.json", "/backup.sql", "/cgi-bin/luci", "/phpmyadmin/"):
        assert analytics.is_probe(path), path
    for path in ("/", "/gate", "/settings", "/jobs", "/reports/{name}", "/static/app.js", "/.well-known/acme"):
        assert not analytics.is_probe(path), path


def test_old_request_logs_are_pruned_first(db):
    old = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat(timespec="seconds")
    with db.connect() as con:
        con.execute("INSERT INTO events (ts, kind, path) VALUES (?, 'req', '/run')", (old,))
        con.execute("INSERT INTO events (ts, kind, path) VALUES (?, 'view', '/')", (old,))
        con.execute("INSERT INTO events (ts, kind, path) VALUES (?, 'probe', '/.env')", (old,))
        con.execute("INSERT INTO events (ts, kind, path) VALUES (?, 'gate_view', '/gate')", (old,))
    assert housekeeping.cleanup()["events_deleted"] == 3
    assert [e["kind"] for e in _events(db)] == ["view"]


def test_users_table_shows_email_time_and_search_status(client, db, monkeypatch):
    from jobagent import pipeline
    signup(client)
    uid = db.get_user_by_email("a@example.com")["id"]
    db.save_user_settings(uid, {"run_hour": 8})
    page = client.get("/admin", headers=BROWSER).text
    assert "Email time" in page and "08:00 IST" in page and ">Never<" in page
    run_id = db.start_run(uid)
    db.finish_run(run_id, "ok", 4, None, [], "Emailed to a@example.com")
    assert "4 new" in client.get("/admin", headers=BROWSER).text
    monkeypatch.setattr(pipeline, "_running_for", {uid})
    assert "Searching now" in client.get("/admin", headers=BROWSER).text
