"""Test isolation: a throwaway data dir, no scheduler, and no email credentials.

These must be set before `jobagent` is imported, because config.py reads them at import time
and fills anything missing from the developer's .env (which holds real SMTP credentials).
"""
import os
import tempfile

os.environ["JOBAGENT_DATA_DIR"] = tempfile.mkdtemp(prefix="jobagent-test-")
os.environ["APP_ENV"] = "test"
os.environ["RUN_SCHEDULER"] = "0"
os.environ["SECRET_KEY"] = "test-secret"
os.environ["ALLOW_SIGNUP"] = "1"
os.environ["SEARCH_PROCESS"] = "0"  # search in-process, so tests can swap out fetching
for var in ("SMTP_USER", "SMTP_PASSWORD", "BREVO_API_KEY", "ANTHROPIC_API_KEY",
            "GOOGLE_TTS_API_KEY", "AZURE_SPEECH_KEY"):  # no real email, AI or voice calls
    os.environ[var] = ""

import pytest  # noqa: E402


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A fresh, seeded database per test."""
    from jobagent import store
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "jobagent.db")
    store.init_db()
    return store


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient
    from jobagent.web import app
    with TestClient(app) as c:
        yield c


TEST_ROLES = ["Product Manager", "Business Analyst"]


def signup(client, email="a@example.com", password="secret123", name="A", onboard=True):
    """Create an account; by default also finish onboarding directly in the database, because the
    real last onboarding step starts a live search of every company."""
    r = client.post("/signup", data={"name": name, "email": email, "password": password, "agree": "true"})
    if onboard:
        from jobagent import store
        user = store.get_user_by_email(email)
        if user:
            store.save_user_settings(user["id"], {"roles": TEST_ROLES, "onboarded": True})
    return r
