"""Private beta gate, security headers, CSRF, brute-force limits, sessions, and privacy rights."""
import json

import pytest

from conftest import signup
from jobagent import auth

BROWSER = {"user-agent": "Mozilla/5.0 (Macintosh) Chrome/130 Safari/537.36"}


@pytest.fixture
def private(monkeypatch):
    monkeypatch.setenv("PRIVATE_MODE", "1")
    monkeypatch.setenv("ACCESS_CODE", "pie-7f3a-91c2, second-code")
    auth.gate_limiter._hits.clear()


@pytest.fixture(autouse=True)
def _fresh_limiters():
    auth.login_limiter._hits.clear()
    auth.gate_limiter._hits.clear()


# ------------------------------------------------------------------ private beta

def test_private_mode_hides_everything_behind_the_gate(client, private):
    for path in ("/", "/signup", "/jobs", "/admin", "/companies"):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"].startswith("/gate?next="), path
    gate = client.get("/gate").text
    assert "private beta" in gate
    for secret in ("Fresh jobs", "careers pages", "Agoda", "og:image", 'name="description"', "referral"):
        assert secret not in gate, secret                                   # nothing about the product leaks
    assert client.get("/static/landing.css").status_code == 404           # design files stay private too
    assert client.get("/static/og.png").status_code == 404
    assert client.get("/static/app.css").status_code == 200              # the gate itself needs styling
    assert client.get("/robots.txt").text == "User-agent: *\nAllow: /\n"           # crawlers must see the noindex
    assert "noindex" in client.get("/gate").headers["x-robots-tag"]
    assert client.get("/sitemap.xml", follow_redirects=False).status_code in (303, 404)
    assert client.get("/privacy").status_code == 200 and client.get("/login").status_code == 200
    assert client.post("/e", data={"kind": "landing_cta"}, headers={"origin": "http://testserver"}).status_code == 204


def test_access_code_unlocks_and_returns_to_the_page(client, private):
    r = client.post("/gate", data={"code": "wrong", "next": "/signup"}, follow_redirects=False)
    assert r.headers["location"].startswith("/gate")
    r = client.post("/gate", data={"code": " PIE-7F3A-91C2 ", "next": "/signup?role=SRE"}, follow_redirects=False)
    assert r.headers["location"] == "/signup?role=SRE"
    assert "Fresh jobs" in client.get("/", headers=BROWSER).text
    assert client.post("/gate", data={"code": "second-code", "next": "//evil.example"},
                       follow_redirects=False).headers["location"] == "/"   # never redirect off-site


def test_gate_is_rate_limited(client, private):
    for _ in range(10):
        client.post("/gate", data={"code": "nope"})
    r = client.post("/gate", data={"code": "pie-7f3a-91c2"}, follow_redirects=True)
    assert "Too many attempts" in r.text and "Fresh jobs" not in client.get("/").text


def test_existing_users_can_still_log_in_while_private(client, private, db):
    signup(client)            # signup is gated, so create the account directly
    client.post("/logout")
    from jobagent.auth import hash_password
    if not db.get_user_by_email("a@example.com"):
        db.create_user("a@example.com", hash_password("secret123"), "A")
        db.save_user_settings(1, {"roles": ["Product Manager"], "onboarded": True})
    r = client.post("/login", data={"email": "a@example.com", "password": "secret123"})
    assert r.url.path == "/jobs"


# ------------------------------------------------------------------ headers, CSRF, brute force, sessions

def test_security_headers(client):
    r = client.get("/login")
    csp = r.headers["content-security-policy"]
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp and "unsafe-inline" not in csp.split("style-src")[0]
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "noindex" in r.headers["x-robots-tag"]                      # test env is not production
    assert "<script>" not in r.text and "onsubmit=" not in r.text     # nothing inline for the CSP to block
    assert client.get("/docs").status_code in (303, 404) and client.get("/openapi.json").status_code in (303, 404)


def test_signed_in_pages_are_not_cached(client):
    signup(client)
    assert client.get("/jobs").headers.get("cache-control") == "no-store"


def test_cross_site_posts_are_blocked(client):
    signup(client)
    r = client.post("/settings", data={"roles": "Hacker", "years_experience": "1", "message_template": "x"},
                    headers={"origin": "https://evil.example"})
    assert r.status_code == 403


def test_login_is_rate_limited(client):
    signup(client)
    client.post("/logout")
    for _ in range(8):
        client.post("/login", data={"email": "a@example.com", "password": "wrong-pass"})
    r = client.post("/login", data={"email": "a@example.com", "password": "secret123"})
    assert r.url.path == "/login" and "Too many attempts" in r.text


def test_password_change_signs_out_other_sessions(client, db):
    from fastapi.testclient import TestClient

    from jobagent.web import app
    signup(client)
    other = TestClient(app)                               # a second device (app already running)
    other.post("/login", data={"email": "a@example.com", "password": "secret123"})
    assert other.get("/jobs").url.path == "/jobs"
    client.post("/account/password", data={"current": "secret123", "new": "brandnew123", "confirm": "brandnew123"})
    assert other.get("/jobs").url.path == "/login"                      # the other device is signed out
    assert client.get("/jobs").url.path == "/jobs"                      # this one stays signed in


# ------------------------------------------------------------------ privacy rights

def test_download_my_data(client, db):
    signup(client)
    r = client.get("/account/export")
    assert r.headers["content-disposition"].startswith("attachment")
    data = json.loads(r.text)
    assert data["account"]["email"] == "a@example.com" and "password_hash" not in data["account"]
    assert set(data) >= {"jobs_and_applications", "searches", "notifications", "activity", "companies_added"}


def test_delete_my_account(client, db):
    signup(client)                                    # admin (first account)
    client.post("/logout")
    signup(client, email="b@example.com")
    b = db.get_user_by_email("b@example.com")
    db.add_manual_application(b["id"], "Acme", "PM", "https://x", None, "Applied", "")
    assert "wrong" in client.post("/account/delete", data={"password": "nope-nope"}).text
    assert db.get_user_by_email("b@example.com")
    r = client.post("/account/delete", data={"password": "secret123"})
    assert r.url.path == "/login" and not db.get_user_by_email("b@example.com")
    with db.connect() as con:
        assert con.execute("SELECT COUNT(*) FROM user_jobs WHERE user_id=?", (b["id"],)).fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM events WHERE user_id=?", (b["id"],)).fetchone()[0] == 0


def test_last_admin_cannot_delete_themselves(client, db):
    signup(client)
    r = client.post("/account/delete", data={"password": "secret123"})
    assert "only admin" in r.text and db.get_user_by_email("a@example.com")
