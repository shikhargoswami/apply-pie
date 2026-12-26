"""New-feature emails: written in config/announcements.yaml, sent by an admin from the dashboard.

Each user gets each announcement at most once (store.announcement_sends), only if they kept
"Email me when a new feature launches" on, and at the address their daily email goes to."""
from __future__ import annotations

import logging
import threading
from datetime import date, timedelta

import yaml

from . import analytics, emails, store
from .config import ROOT
from .mailer import send_report

log = logging.getLogger(__name__)
FILE = ROOT / "config" / "announcements.yaml"
_sending = threading.Lock()  # one send at a time, so a double click can't email anyone twice


def load() -> list[dict]:
    return yaml.safe_load(FILE.read_text())["announcements"] if FILE.exists() else []


def whats_new(path: str, days: int = 30, limit: int = 5) -> list[dict]:
    """The newest announcements whose button opens this page, launched in the last `days` days (for the
    "What's new" card on top of that tab)."""
    since = date.today() - timedelta(days=days)
    every = load()
    replaced = {a["replaces"] for a in every if a.get("replaces")}  # a launch hides its "coming soon" card
    fresh = [a for a in every if (a.get("cta_path") or "").split("?")[0].split("#")[0] == path
             and a["id"] not in replaced and (not a.get("date") or _day(a["date"]) >= since)]
    return list(reversed(fresh))[:limit]


def _day(value) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def get(announcement_id: str) -> dict | None:
    return next((a for a in load() if a["id"] == announcement_id), None)


def address(user: dict) -> str:
    return store.user_settings(user).get("email_to") or user["email"]


def audience(announcement_id: str) -> tuple[list[dict], int]:
    """(users still to email, how many already got it)."""
    done = store.announcement_recipients(announcement_id)
    wanting = [u for u in store.all_users() if store.user_settings(u).get("product_updates", True)]
    return [u for u in wanting if u["id"] not in done], len(done)


def preview(a: dict, user: dict) -> None:
    """Send it to one person (the admin) without marking anyone as sent."""
    html, text = emails.announcement(a)
    send_report(address(user), f"[Preview] {a['subject']}", html, None, text)


def send(a: dict) -> dict:
    """Email everyone who wants it and hasn't had it. Marks each person right after their email goes out,
    so a crash or a second click never sends twice; failures are retried on the next send."""
    if not _sending.acquire(blocking=False):
        return {"status": "busy"}
    try:
        html, text = emails.announcement(a)
        sent = failed = 0
        for user in audience(a["id"])[0]:
            try:
                send_report(address(user), a["subject"], html, None, text)
            except Exception as e:
                failed += 1
                log.warning("announcement %s to user %s failed: %s", a["id"], user["id"], e)
                continue
            store.mark_announcement_sent(a["id"], user["id"])
            sent += 1
        analytics.record("announcement_sent", meta=f"{a['id']}: {sent} sent, {failed} failed")
        log.info("announcement %s: %d sent, %d failed", a["id"], sent, failed)
        return {"status": "done", "sent": sent, "failed": failed}
    finally:
        _sending.release()


def is_sending() -> bool:
    return _sending.locked()
