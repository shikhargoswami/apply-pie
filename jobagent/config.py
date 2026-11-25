"""Default per-user settings + the built-in company list (seeded into the database once)."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

DATA_DIR = Path(os.environ.get("JOBAGENT_DATA_DIR", ROOT / "data"))
REPORTS_DIR = DATA_DIR / "reports"
SETTINGS_FILE = DATA_DIR / "settings.json"  # pre-accounts settings, migrated into the first account
COMPANIES_FILE = Path(os.environ.get("JOBAGENT_COMPANIES", ROOT / "config" / "companies.yaml"))

APP_NAME = "Apply Pie"

# local = your machine, dev = hosted test site, prod = the real site. Non-prod is labelled in the UI and emails.
APP_ENV = os.environ.get("APP_ENV", "local")
# Written into the image by deploy.sh (git describe); "dev" when running from a checkout.
APP_VERSION = os.environ.get("APP_VERSION") or (
    (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else "dev")

DEFAULT_MESSAGE = (
    "Hi {referrer}, I hope you're doing well. I came across the {role} opening at {company} "
    "({link}) and would love to be considered. Quick overview: I have {years} years of experience "
    "as a {current_title} - {experience_summary}. Would you be open to referring me? "
    "Happy to share my resume. Thank you!"
)

DEFAULTS = {
    "roles": ["Product Manager", "Business Analyst"],
    "years_experience": 3.0,
    "tolerance_months": 6,
    "include_unknown_experience": False,
    "max_age_days": 30,
    "exclude_title_keywords": ["intern", "internship", "trainee"],
    "email_to": "",
    "candidate_name": "",
    "current_title": "Business Analyst",
    "experience_summary": "worked on requirement gathering, SQL/Excel analysis and stakeholder management",
    "message_template": DEFAULT_MESSAGE,
    "run_hour": 19,
    "timezone": "Asia/Kolkata",
    "daily_email": True,
    "include_abroad": True,  # jobs outside India from international companies, only when relocation is offered
}


def load_seed_companies() -> list[dict]:
    data = yaml.safe_load(COMPANIES_FILE.read_text())
    return [c for c in data["companies"] if c.get("enabled", True)]
