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

def private_mode() -> bool:
    """Private beta: visitors need an access code (or an account) to see anything but the gate."""
    return os.environ.get("PRIVATE_MODE", "0") == "1"


def access_codes() -> list[str]:
    return [c.strip() for c in os.environ.get("ACCESS_CODE", "").split(",") if c.strip()]


# Public address, used in emails, the sitemap and social previews.
SITE_URL = os.environ.get("SITE_URL", "https://applypie.in").rstrip("/")

# local = your machine, dev = hosted test site, prod = the real site. Non-prod is labelled in the UI and emails.
APP_ENV = os.environ.get("APP_ENV", "local")
# Written into the image by deploy.sh (git describe); "dev" when running from a checkout.
APP_VERSION = os.environ.get("APP_VERSION") or (
    (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else "dev")

# {as_title} and {summary} are filled only when the user gave a title / one-line summary, so the
# default reads naturally either way. {current_title} and {experience_summary} still work in custom templates.
DEFAULT_MESSAGE = (
    "Hi {referrer}, I hope you're doing well. I came across the {role} opening at {company} "
    "({link}) and would love to be considered. I have {years} years of experience{as_title}{summary}. "
    "Would you be open to referring me? Happy to share my resume. Thank you!"
)

# Scheduled searches start this many minutes before each user's email hour, so the email goes out
# exactly on the hour. A full search takes 15 min to 2 h on the production VM, depending on how hard
# Workday rate-limits it; the admin dashboard warns when it gets close to this. Whole hours only.
PREFETCH_MINUTES = 120

# Shown as quick picks in onboarding and on the landing page; any role can be typed.
def _role_suggestions() -> list[str]:
    path = ROOT / "config" / "roles.txt"
    lines = [line.strip() for line in path.read_text().splitlines()] if path.exists() else []
    return list(dict.fromkeys(line for line in lines if line and not line.startswith("#")))


ROLE_SUGGESTIONS = _role_suggestions()  # the Settings "Job roles" autocomplete (config/roles.txt)

POPULAR_ROLES = ["Software Engineer", "Product Manager", "Data Analyst", "Data Scientist", "Business Analyst",
                 "Product Designer", "DevOps Engineer", "Marketing Manager", "Program Manager", "Sales"]

DEFAULTS = {
    "roles": [],  # chosen in onboarding
    "years_experience": 3.0,
    "tolerance_months": 6,
    "include_unknown_experience": False,
    "max_age_days": 30,
    "exclude_title_keywords": ["intern", "internship", "trainee"],
    "email_to": "",
    "candidate_name": "",
    "current_title": "",
    "experience_summary": "",
    "message_template": DEFAULT_MESSAGE,
    "run_hour": 19,
    "daily_email": True,
    "product_updates": True,  # new-feature emails (config/announcements.yaml)
    "include_abroad": True,  # jobs outside India from international companies, only when relocation is offered
    "onboarded": True,  # new accounts start False (store.create_user); older accounts count as onboarded
    "email_verified": True,  # new accounts start False until they click the link (web.signup); older ones count as verified
    "terms_accepted_at": "",  # when they ticked "18+ and I agree to the Terms and Privacy Policy" at sign-up
}


def load_seed_companies() -> list[dict]:
    data = yaml.safe_load(COMPANIES_FILE.read_text())
    return [c for c in data["companies"] if c.get("enabled", True)]
