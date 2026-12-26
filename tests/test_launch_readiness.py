"""Terms and consent at sign-up, email verification, and the "Get Pro" / "Request referral" waitlists."""
import re

import pytest

import jobagent.pipeline as pipeline
import jobagent.web as web
from conftest import signup
from jobagent import auth, store


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(web, "mail_configured", lambda: True)
    monkeypatch.setattr(web, "send_report", lambda to, subject, body, path, text="": sent.append((to, subject, text)))
    monkeypatch.setattr(web, "run", lambda **k: None)  # verifying would start a live search
    auth.verify_limiter._hits.clear()
    return sent


def _verify_link(sent):
    return re.search(r"/verify\?token=[\w.\-]+", sent[-1][2]).group(0)


def test_terms_page_is_public_and_linked(client):
    page = client.get("/terms")
    assert page.status_code == 200 and "18 or older" in page.text and "Grievance officer" in page.text
    assert 'href="/terms"' in client.get("/signup").text


def test_signup_needs_consent_and_records_it(client, db):
    client.post("/signup", data={"email": "x@example.com", "password": "secret123"})
    assert db.get_user_by_email("x@example.com") is None
    signup(client, email="y@example.com")
    assert store.user_settings(db.get_user_by_email("y@example.com"))["terms_accepted_at"]


def test_new_accounts_confirm_their_email_before_daily_emails(client, db, outbox):
    signup(client, email="new@example.com")
    user = db.get_user_by_email("new@example.com")
    assert not store.user_settings(user)["email_verified"]
    assert outbox[-1][0] == "new@example.com" and outbox[-1][1] == "Confirm your email for Apply Pie"
    assert "Confirm your email to get your shortlist" in client.get("/jobs").text

    client.get(_verify_link(outbox))
    assert store.user_settings(db.get_user(user["id"]))["email_verified"]
    assert "Confirm your email to get your shortlist" not in client.get("/jobs").text


def test_verification_link_dies_when_the_email_changes(client, db, outbox):
    signup(client, email="old@example.com")
    link = _verify_link(outbox)
    client.post("/account", data={"name": "A", "email": "new@example.com", "password": "secret123"})
    client.get(link)
    user = db.get_user_by_email("new@example.com")
    assert not store.user_settings(user)["email_verified"]  # old link was for the old address
    client.get(_verify_link(outbox))  # the new one, sent on the change, works
    assert store.user_settings(db.get_user(user["id"]))["email_verified"]


def test_garbage_token_does_nothing(client, db, outbox):
    signup(client, email="z@example.com")
    client.get("/verify?token=nonsense")
    assert not store.user_settings(db.get_user_by_email("z@example.com"))["email_verified"]


def test_existing_accounts_count_as_verified(db):
    uid = db.create_user("old@example.com", "x", "")
    assert store.user_settings(db.get_user(uid))["email_verified"]


def test_unverified_users_get_no_daily_email_and_lose_no_jobs(db, monkeypatch):
    from jobagent.models import Job, SourceResult
    monkeypatch.setattr(pipeline, "mail_configured", lambda: True)
    sent = []
    monkeypatch.setattr(pipeline, "send_report", lambda *a, **k: sent.append(a))
    uid = db.create_user("u@example.com", "x", "")
    db.save_user_settings(uid, {"roles": ["Product Manager"], "onboarded": True, "email_verified": False,
                                "include_unknown_experience": True})
    results = [SourceResult("Acme", "greenhouse", [Job("Acme", "Product Manager", "https://acme/1", "Bengaluru")])]
    out = pipeline.deliver(db.get_user(uid), results, send_email=True, mark_seen=None)
    assert not sent and out["message"].startswith("Not emailed yet") and not db.seen_keys(uid)


def test_waitlists(client, db):
    signup(client)
    uid = db.get_user_by_email("a@example.com")["id"]
    page = client.get("/jobs").text
    assert "Get Pro" in page
    client.post("/waitlist", data={"feature": "pro"})
    client.post("/waitlist", data={"feature": "pro"})  # twice counts once
    client.post("/waitlist", data={"feature": "referral", "company": "Stripe"})
    assert client.post("/waitlist", data={"feature": "referral"}).status_code == 400  # needs a company
    assert client.post("/waitlist", data={"feature": "anything"}).status_code == 400
    assert db.user_waitlist(uid) == {("pro", ""), ("referral", "Stripe")}
    assert "on the waitlist" in client.get("/jobs").text
    summary = db.waitlist_summary()
    assert summary["pro"] == 1 and summary["companies"] == [{"name": "Stripe", "value": 1}]
    db.delete_user(uid)
    assert db.waitlist_summary()["pro"] == 0


def test_search_now_and_email_waits_for_a_confirmed_email(client, db, outbox, monkeypatch):
    started = []
    from types import SimpleNamespace
    fake_thread = lambda target, kwargs, daemon: SimpleNamespace(start=lambda: started.append(kwargs["send_email"]))
    monkeypatch.setattr(web, "threading", SimpleNamespace(Thread=fake_thread))  # only web.py's reference
    signup(client, email="new@example.com")
    page = client.post("/run", data={"email": "true"}).text
    assert not started and "Confirm your email first" in page
    client.post("/run", data={"email": "false"})                  # Preview still works
    assert started == [False]
    client.get(_verify_link(outbox))
    client.post("/run", data={"email": "true"})
    assert started[-1] is True


def test_calls_to_action_are_pop_ups(client, db, outbox):
    signup(client, email="new@example.com")
    first = client.get("/jobs").text
    assert '<dialog class="modal" data-auto-open' in first and 'action="/verify/resend"' in first
    assert '<dialog class="modal" data-auto-open' not in client.get("/jobs").text      # once per sign-in
    after_search = client.post("/run", data={"email": "true"}).text
    assert "data-auto-open" in after_search and "Confirm your email first" in after_search
    page = client.get("/jobs").text                                                     # waitlists ask in a pop-up
    assert 'data-dialog="pro-dialog"' in page and 'id="pro-dialog"' in page and 'id="referral-dialog"' in page


def test_practice_interviews_fake_door(client, db):
    """Phase 0 (docs/ai-mock-interview.md): the tab, "Practice" on each job and the Applied pop-up all feed one waitlist."""
    signup(client)
    uid = db.get_user_by_email("a@example.com")["id"]
    assert 'href="/interview"' in client.get("/jobs").text                        # a main tab
    page = client.get("/interview").text
    assert "coming soon" in page and "Get early access" in page
    client.post("/waitlist", data={"feature": "interview", "next": "/interview"})  # no company needed
    assert "on the waitlist" in client.get("/interview").text

    # Moving an application to Interviewing asks once, in a pop-up that joins the waitlist for that company.
    client.post("/applied/add", data={"company": "Stripe", "title": "PM", "status": "Applied"})
    job_id = db.user_jobs(uid, applied=True)[0]["id"]
    with db.connect() as con:                                                      # forget the "any company" sign-up
        con.execute("DELETE FROM waitlist WHERE user_id=?", (uid,))
    page = client.post(f"/applied/{job_id}", data={"status": "Interviewing"}).text
    assert "Interview coming up at Stripe?" in page and 'name="company" value="Stripe"' in page
    assert "Interview coming up" not in client.post(f"/applied/{job_id}", data={"status": "Interviewing"}).text
    client.post("/waitlist", data={"feature": "interview", "company": "Stripe", "next": "/applied"})
    assert db.user_waitlist(uid) == {("interview", "Stripe")}
    client.post(f"/applied/{job_id}", data={"status": "Applied"})
    assert "Interview coming up" not in client.post(f"/applied/{job_id}", data={"status": "Interviewing"}).text

    summary = db.waitlist_summary()
    assert summary["interview"] == 1 and summary["interview_companies"] == [{"name": "Stripe", "value": 1}]
    assert 'id="interview-dialog"' in client.get("/jobs").text
