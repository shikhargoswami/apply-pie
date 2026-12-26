"""New-feature emails: content, who gets them, never twice, admin-only sending."""
from conftest import signup
from jobagent import announcements

A = {"id": "t-1", "subject": "New: careers links", "title": "Careers links", "what": "Each company links to its page.",
     "how": ["Open Companies", "Tap the arrow"], "why": "Saves you a search.", "cta_label": "Open Companies",
     "cta_path": "/companies?ref=announcement"}


def _user(db, email, **settings):
    from jobagent.auth import hash_password
    uid = db.create_user(email, hash_password("secret123"), "")
    db.save_user_settings(uid, {"roles": ["PM"], "onboarded": True, **settings})
    return db.get_user(uid)


def test_every_announcement_in_the_file_is_complete():
    items = announcements.load()
    assert items and len({a["id"] for a in items}) == len(items)
    for a in items:
        assert {"id", "subject", "title", "what"} <= a.keys() and a.get("cta_path", "/").startswith("/")


def test_email_explains_what_how_and_why():
    from jobagent.emails import announcement
    html, text = announcement(A)
    for part in ("Careers links", "How to use it", "Tap the arrow", "Why it helps", "Saves you a search",
                 "/companies?ref=announcement", "/settings?ref=email#updates"):
        assert part in html, part
    assert "1. Open Companies" in text and "Turn off new-feature emails" in text


def test_sent_once_only_to_people_who_want_it(db, monkeypatch):
    on, off = _user(db, "on@example.com"), _user(db, "off@example.com", product_updates=False)
    flaky = _user(db, "flaky@example.com", email_to="inbox@example.com")
    sent, down = [], {"inbox@example.com"}

    def fake_send(to, subject, html, attachment, text=""):
        if to in down:
            raise OSError("mail server down")
        sent.append(to)

    monkeypatch.setattr(announcements, "send_report", fake_send)
    assert announcements.send(A) == {"status": "done", "sent": 1, "failed": 1}
    assert sent == ["on@example.com"]                                   # off is skipped; flaky failed
    down.clear()
    assert announcements.send(A)["sent"] == 1 and sent[-1] == "inbox@example.com"  # only the one that failed
    assert announcements.send(A)["sent"] == 0                           # nobody gets it twice
    assert db.announcement_recipients("t-1") == {on["id"], flaky["id"]} and off["id"] not in db.announcement_recipients("t-1")


def test_admin_previews_and_sends_others_cannot(client, db, monkeypatch):
    sent = []
    monkeypatch.setattr(announcements, "send_report", lambda to, subject, *a, **k: sent.append((to, subject)))
    monkeypatch.setattr(announcements, "load", lambda: [A])
    signup(client)                                                      # first account = admin
    assert "Send to 1 users" in client.get("/admin").text
    client.post("/admin/announcements/t-1/preview")
    assert sent == [("a@example.com", "[Preview] New: careers links")]
    assert not db.announcement_recipients("t-1")                       # a preview marks nobody
    assert client.post("/admin/announcements/nope/send").status_code == 404
    client.post("/logout")
    signup(client, email="b@example.com")
    assert client.post("/admin/announcements/t-1/send").status_code == 403


def test_settings_switch_turns_feature_emails_off(client, db):
    signup(client)
    client.post("/settings", data={"roles": "PM", "years_experience": "3", "message_template": "Hi {role}"})
    assert db.user_settings(db.get_user_by_email("a@example.com"))["product_updates"] is False
    assert 'id="updates"' in client.get("/settings").text


def test_companies_tab_shows_its_announcement_on_top(client, monkeypatch):
    other = {**A, "id": "t-2", "title": "Jobs tab news", "cta_path": "/jobs"}
    monkeypatch.setattr(announcements, "load", lambda: [A, other])
    signup(client)
    page = client.get("/companies").text
    assert "What's new" in page and "Careers links" in page and "Tap the arrow" in page
    assert page.index("Careers links") < page.index("Add a company")          # on top
    assert "Jobs tab news" not in page                                        # only this tab's news


def test_admin_page_shows_announcements_first(client, monkeypatch):
    monkeypatch.setattr(announcements, "load", lambda: [A])
    signup(client)
    page = client.get("/admin").text
    assert page.index('id="announcements"') < page.index("What to watch") < page.index('id="users"')


def test_each_tab_shows_its_own_news_for_30_days(client, monkeypatch):
    from datetime import date, timedelta
    today = date.today()
    items = [{**A, "id": "jobs-new", "title": "Jobs news", "cta_path": "/jobs?ref=announcement", "date": str(today)},
             {**A, "id": "settings-new", "title": "Settings news", "cta_path": "/settings#roles", "date": today},
             {**A, "id": "jobs-old", "title": "Old jobs news", "cta_path": "/jobs", "date": str(today - timedelta(days=31))}]
    monkeypatch.setattr(announcements, "load", lambda: items)
    signup(client)
    jobs, settings = client.get("/jobs").text, client.get("/settings").text
    assert "Jobs news" in jobs and "Settings news" not in jobs and "Old jobs news" not in jobs
    assert "Settings news" in settings and "Jobs news" not in settings


def test_every_announcement_in_the_file_has_a_launch_date():
    from datetime import date
    for a in announcements.load():
        assert isinstance(a.get("date"), date) or date.fromisoformat(str(a["date"])), a["id"]


def test_several_announcements_slide_and_one_stays_a_plain_card(client, monkeypatch):
    items = [{**A, "id": f"n{i}", "title": f"News {i}", "cta_path": "/jobs"} for i in range(3)]
    monkeypatch.setattr(announcements, "load", lambda: items)
    signup(client)
    page = client.get("/jobs").text
    assert page.count('class="news-slide"') == 3 and "data-news-next" in page and page.count("data-news-dot=") == 3
    assert page.index("News 2") < page.index("News 0")                       # newest first
    monkeypatch.setattr(announcements, "load", lambda: items[:1])
    page = client.get("/jobs").text
    assert page.count('class="news-slide"') == 1 and "data-news-next" not in page


def test_a_launch_hides_its_coming_soon_card(monkeypatch):
    from datetime import date
    from jobagent import announcements
    today = date.today().isoformat()
    monkeypatch.setattr(announcements, "load", lambda: [
        {"id": "soon", "date": today, "cta_path": "/interview?ref=a"},
        {"id": "live", "date": today, "cta_path": "/interview?ref=a", "replaces": "soon"}])
    assert [a["id"] for a in announcements.whats_new("/interview")] == ["live"]
