from datetime import datetime, timedelta, timezone

from jobagent import emails
from jobagent.config import DEFAULTS, SITE_URL
from jobagent.models import Job

S = {**DEFAULTS, "roles": ["Software Engineer"], "years_experience": 3, "run_hour": 19}


def _jobs(n=3):
    now = datetime.now(timezone.utc)
    out = [Job("Agoda", "Senior Software Engineer", "https://agoda.example/1", "Bangkok", now - timedelta(hours=3),
               ext_id="1", exp_text="3+ yrs", priority="P1 - Posted < 24h", relocation=True),
           Job("Razorpay", "Software Engineer II", "https://rzp.example/2", "Bengaluru", now - timedelta(hours=30),
               ext_id="2", exp_text="2-4 yrs", priority="P2 - Posted 24-48h"),
           Job("Adobe", "Software Engineer", "https://adobe.example/3", "Noida", None, ext_id="3",
               exp_text="Not stated", priority="P4 - Date unknown")]
    return (out * 5)[:n]


def test_daily_subject_preheader_and_cards():
    subject, html, text = emails.daily(_jobs(), S)
    assert subject == "3 new Software Engineer jobs · 1 posted today"
    assert "Senior Software Engineer at Agoda, Software Engineer II at Razorpay and more" in html   # inbox preview
    for piece in ("Posted &lt; 24h", "Posted 24–48h", "✈ Relocation", "3+ yrs", "posted 3h ago", "Open your shortlist",
                  f"{SITE_URL}/jobs?ref=email", f"{SITE_URL}/static/logo-email.png", "Ask for a referral"):
        assert piece in html, piece
    assert "Not stated" not in html                          # no noise tags
    assert "Senior Software Engineer | Agoda, Bangkok | relocation offered | 3+ yrs" in text
    assert "19:00 IST" in html                               # why you're getting this


def test_long_lists_are_capped_with_a_link_to_the_rest():
    _, html, text = emails.daily(_jobs(14), S)
    assert html.count("View →") == emails.SHOWN and "+ 4 more in" in html and "+ 4 more in" in text


def test_first_email_with_no_matches_sets_expectations():
    subject, html, text = emails.daily([], S)
    assert subject.startswith("You're set up")
    assert "only when there's something new" in html and "Adjust what you get" in html
    assert "Senior Software Engineer" in html                # suggests a related role


def test_external_job_titles_cannot_inject_html():
    bad = Job("Evil<b>Co</b>", "<script>alert(1)</script> Engineer", "https://x/1", "<img src=x>", ext_id="1",
              priority="P1 - Posted < 24h")
    _, html, _ = emails.daily([bad], {**S, "roles": ["<i>role</i>"]})
    assert "<script>" not in html and "<img src=x>" not in html and "<i>role</i>" not in html
    assert "&lt;script&gt;" in html


def test_notice_email():
    html, text = emails.notice("Zomato is now in your daily search", "We found 12 jobs.", eyebrow="Companies",
                               cta_label="Open Companies", cta_path="/companies?ref=email")
    assert "Zomato is now in your daily search" in html and f"{SITE_URL}/companies?ref=email" in html
    assert text.startswith("Zomato is now in your daily search") and "Open Companies:" in text
