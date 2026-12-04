import re

import pytest

import jobagent.web as web
from conftest import signup
from jobagent import auth

BROWSER = {"user-agent": "Mozilla/5.0 (Macintosh) Chrome/130 Safari/537.36"}


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(web, "mail_configured", lambda: True)
    monkeypatch.setattr(web, "send_report", lambda to, subject, body, path, text="": sent.append((to, subject, body, text))
                        if not subject.startswith("Confirm your email") else None)  # the sign-up email isn't under test here
    auth.reset_limiter._hits.clear()
    auth.login_limiter._hits.clear()
    return sent


def _link(sent):
    return re.search(r"/reset\?token=[\w.\-]+", sent[-1][3]).group(0)


def test_login_page_links_to_forgot(client):
    signup(client)
    client.post("/logout")
    assert 'href="/forgot"' in client.get("/login").text


def test_same_answer_for_unknown_and_known_emails(client, outbox):
    signup(client)
    client.post("/logout")
    unknown = client.post("/forgot", data={"email": "nobody@example.com"}).text
    known = client.post("/forgot", data={"email": "A@Example.com "}).text
    assert "Check your inbox" in unknown and "Check your inbox" in known
    assert len(outbox) == 1 and outbox[0][0] == "a@example.com" and outbox[0][1] == "Reset your Apply Pie password"
    assert "Choose a new password" in outbox[0][2] and "/reset?token=" in outbox[0][2]


def test_reset_link_works_once_and_signs_out_everywhere(client, outbox, db):
    from fastapi.testclient import TestClient
    signup(client)
    other = TestClient(web.app)
    other.post("/login", data={"email": "a@example.com", "password": "secret123"})
    client.post("/logout")
    client.post("/forgot", data={"email": "a@example.com"})
    link = _link(outbox)
    page = client.get(link)
    assert "Choose a new password" in page.text and page.headers["referrer-policy"] == "no-referrer"
    token = link.split("token=")[1]
    r = client.post("/reset", data={"token": token, "password": "brandnew123"})
    assert r.url.path == "/jobs" and "Password updated" in r.text
    assert other.get("/jobs").url.path == "/login"                 # other devices signed out
    assert "This link has expired" in client.get(link).text         # single use
    assert "This link has expired" in client.post("/reset", data={"token": token, "password": "again12345"}).text
    client.post("/logout")
    assert client.post("/login", data={"email": "a@example.com", "password": "secret123"}).url.path == "/login"
    assert client.post("/login", data={"email": "a@example.com", "password": "brandnew123"}).url.path == "/jobs"


def test_tampered_short_and_expired_links_are_refused(client, outbox, monkeypatch):
    signup(client)
    client.post("/logout")
    client.post("/forgot", data={"email": "a@example.com"})
    token = _link(outbox).split("token=")[1]
    assert "expired" in client.get("/reset?token=" + token[:-3] + "abc").text
    assert "at least 8" in client.post("/reset", data={"token": token, "password": "short"}, follow_redirects=True).text
    monkeypatch.setattr(auth, "RESET_MAX_AGE", -1)
    assert "This link has expired" in client.get("/reset?token=" + token).text


def test_reset_requests_are_rate_limited(client, outbox):
    signup(client)
    client.post("/logout")
    for _ in range(5):
        client.post("/forgot", data={"email": "a@example.com"})
    r = client.post("/forgot", data={"email": "a@example.com"})
    assert "Too many requests" in r.text and len(outbox) == 5


def test_reset_works_in_private_beta(client, outbox, monkeypatch):
    signup(client)
    client.post("/logout")
    monkeypatch.setenv("PRIVATE_MODE", "1")
    monkeypatch.setenv("ACCESS_CODE", "secret-code")
    assert client.get("/forgot", follow_redirects=False).status_code == 200
    client.post("/forgot", data={"email": "a@example.com"})
    assert client.get(_link(outbox), follow_redirects=False).status_code == 200
