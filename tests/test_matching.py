from datetime import datetime, timedelta, timezone

import pytest

from jobagent.matching import build_title_matcher, experience_matches, is_india, parse_experience
from jobagent.models import Job
from jobagent.pipeline import priority_of


@pytest.mark.parametrize("title, ok", [
    ("Senior Product Manager - Payments", True),
    ("Product Management Lead", True),
    ("Business Analyst II", True),
    ("Business Analysts (Risk)", True),
    ("Product Manager Intern", False),
    ("Software Engineer", False),
    ("Product Designer", False),
])
def test_title_matcher(title, ok):
    assert build_title_matcher(["Product Manager", "Business Analyst"], ["intern"])(title) is ok


@pytest.mark.parametrize("text, lo, hi", [
    ("We need 2-4 years of experience in analytics", 2, 4),
    ("3+ years of relevant experience", 3, None),
    ("Minimum 5 years of work experience", 5, None),
    ("Great team, free lunch", None, None),
])
def test_parse_experience(text, lo, hi):
    got_lo, got_hi, _ = parse_experience(text)
    assert (got_lo, got_hi) == (lo, hi)


@pytest.mark.parametrize("user, lo, hi, ok", [
    (3, 2, 4, True),       # inside the range
    (4.5, 2, 4, True),     # exactly +6 months
    (4.6, 2, 4, False),
    (3, 3, None, True),    # "3+ yrs" means ~3 yrs
    (3.6, 3, None, False),
    (2.5, 3, None, True),
    (3, None, None, False),
])
def test_experience_tolerance(user, lo, hi, ok):
    assert experience_matches(user, lo, hi, 0.5) is ok


def test_is_india():
    assert is_india("Bengaluru, Karnataka")
    assert is_india("Remote", "Gurugram, India")
    assert not is_india("London, UK")


def test_priority_buckets():
    now = datetime.now(timezone.utc)
    job = lambda h: Job("X", "PM", "u", posted_at=None if h is None else now - timedelta(hours=h))
    assert priority_of(job(5), now).startswith("P1")
    assert priority_of(job(30), now).startswith("P2")
    assert priority_of(job(100), now).startswith("P3")
    assert priority_of(job(None), now).startswith("P4")
