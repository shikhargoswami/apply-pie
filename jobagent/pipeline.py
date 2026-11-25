"""The daily run: fetch -> filter -> dedupe -> prioritise -> Excel -> email, per user.

Companies are fetched once for the union of everyone's roles; each user then gets
their own filtering, history (never resent), report and email."""
from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from . import analytics, persist, store
from .config import REPORTS_DIR
from .http import Http
from .mailer import build_body, send_report, mail_configured
from .matching import build_title_matcher, experience_matches, format_experience, parse_experience
from .models import Job, SourceResult
from .config import APP_NAME
from .report import IST, referral_message, report_name, write_excel
from .sources import ADAPTERS, Ctx, apply_region, ctx_for

log = logging.getLogger(__name__)
_run_lock = threading.Lock()


def fetch_company(c: dict, ctx: Ctx) -> SourceResult:
    res = SourceResult(c["name"], c["ats"])
    try:
        res.jobs = apply_region(c, ADAPTERS[c["ats"]](c, ctx_for(c, ctx)))
    except Exception as e:  # one broken site must never kill the whole run
        log.warning("%s (%s) failed: %s", c["name"], c["ats"], e)
        res.error = f"{type(e).__name__}: {e}"[:300]
    log.info("%-16s %-15s %3d matches %s", c["name"], c["ats"], len(res.jobs), res.error)
    return res


def fetch_all(companies: list[dict], ctx: Ctx) -> list[SourceResult]:
    api = [c for c in companies if c["ats"] != "browser"]
    browser = [c for c in companies if c["ats"] == "browser"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda c: fetch_company(c, ctx), api))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results += list(pool.map(lambda c: fetch_company(c, ctx), browser))
    return results


def priority_of(job: Job, now: datetime) -> str:
    if not job.posted_at:
        return "P4 - Date unknown"
    hours = (now - job.posted_at).total_seconds() / 3600
    if hours <= 24:
        return "P1 - Posted < 24h"
    if hours <= 48:
        return "P2 - Posted 24-48h"
    return "P3 - Older"


def select_jobs(results: list[SourceResult], s: dict, seen: set[str]) -> list[Job]:
    now = datetime.now(timezone.utc)
    tol = float(s["tolerance_months"]) / 12
    years = float(s["years_experience"])
    title_ok = build_title_matcher(s["roles"], s["exclude_title_keywords"])
    picked: dict[str, Job] = {}
    for r in results:
        for src in r.jobs:
            if src.key in seen or src.key in picked or not title_ok(src.title):
                continue
            if src.relocation and not s.get("include_abroad", True):
                continue
            if src.posted_at and (now - src.posted_at).days > int(s["max_age_days"]):
                continue
            j = Job(**{**src.__dict__})  # per-user copy: priority/message differ between users
            j.exp_min, j.exp_max, _ = parse_experience(f"{j.title}. {j.description}")
            if j.exp_min is None:
                if not s["include_unknown_experience"]:
                    continue
            elif not experience_matches(years, j.exp_min, j.exp_max, tol):
                continue
            j.exp_text = format_experience(j.exp_min, j.exp_max)
            j.priority = priority_of(j, now)
            j.referral_message = referral_message(j, s)
            picked[j.key] = j
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    return sorted(picked.values(), key=lambda j: (j.priority, -(j.posted_at or epoch).timestamp()))


def deliver(user: dict, results: list[SourceResult], send_email: bool, mark_seen: bool | None) -> dict:
    s = store.user_settings(user)
    run_id = store.start_run(user["id"])
    try:
        jobs = select_jobs(results, s, store.seen_keys(user["id"]))
        path = write_excel(jobs, results, REPORTS_DIR / f"u{user['id']}" / report_name())
        sources = [{"company": r.company, "ats": r.ats, "found": len(r.jobs), "error": r.error} for r in results]

        emailed, msg = False, ""
        to = s["email_to"] or user["email"]  # a blank "Send report to" means the login email
        if send_email:
            if not mail_configured():
                msg = "Email skipped: email is not configured on the server."
            else:
                today = datetime.now(IST).strftime("%d %b %Y")
                p1 = sum(j.priority.startswith("P1") for j in jobs)
                subject = (f"[{APP_NAME}] {len(jobs)} new {'/'.join(s['roles'])} roles - {today}"
                           + (f" ({p1} fresh)" if p1 else ""))
                send_report(to, subject, build_body(jobs, results, s["roles"], s["years_experience"]), path)
                emailed, msg = True, f"Emailed to {to}"

        if emailed and not analytics.user_did(user["id"], "first_email"):
            analytics.record("first_email", user_id=user["id"], meta=str(len(jobs)))  # activation moment
        # Jobs count as "seen" only once emailed, so a failed email never loses them.
        if emailed or mark_seen:
            store.mark_sent(user["id"], jobs, emailed)
        report = path.name
        if emailed:  # the inbox keeps the copy; don't store it on the server too
            path.unlink(missing_ok=True)
            report = None
        status = "ok" if not any(r.error for r in results) else "partial"
        store.finish_run(run_id, status, len(jobs), report, sources, msg)
        log.info("user %s: %s, %d new jobs, %s", user["email"], status, len(jobs), msg)
        return {"user": user["email"], "status": status, "new_jobs": len(jobs),
                "report": str(path) if report else None, "message": msg}
    except Exception as e:
        log.exception("delivery failed for %s", user["email"])
        store.finish_run(run_id, "failed", 0, None, [], f"{type(e).__name__}: {e}")
        return {"user": user["email"], "status": "failed", "message": str(e)}


def run(user_ids: list[int] | None = None, send_email: bool = True, mark_seen: bool | None = None,
        only: list[str] | None = None, wait: bool = False) -> list[dict] | dict:
    if not _run_lock.acquire(blocking=wait):
        return {"status": "busy", "message": "A run is already in progress"}
    try:
        # Accounts without roles (still onboarding) have nothing to search for, so they're skipped.
        users = [u for u in store.all_users() if (user_ids is None or u["id"] in user_ids)
                 and store.user_settings(u)["roles"]]
        if not users:
            return {"status": "skipped", "message": "No users to run for (create an account first)"}
        all_settings = [store.user_settings(u) for u in users]
        roles = sorted({r for s in all_settings for r in s["roles"]})
        companies = store.pipeline_companies()
        if only:
            wanted = {o.lower() for o in only}
            companies = [c for c in companies if c["name"].lower() in wanted]
        ctx = Ctx(roles=roles, title_ok=build_title_matcher(roles, []), http=Http(),
                  max_age_days=max(int(s["max_age_days"]) for s in all_settings))

        results = fetch_all(companies, ctx)
        if not only:
            store.record_source_health(
                [{"company": r.company, "found": len(r.jobs), "error": r.error} for r in results])
        return [deliver(u, results, send_email, mark_seen) for u in users]
    finally:
        _run_lock.release()
        persist.safe_sync()  # don't wait for the periodic sync to save fresh history


def run_scheduled() -> None:
    """Called hourly; runs for every user whose daily hour (IST) is now."""
    hour = datetime.now(IST).hour
    due = [u["id"] for u in store.all_users()
           if store.user_settings(u).get("daily_email", True) and int(store.user_settings(u)["run_hour"]) == hour]
    if due:
        log.info("scheduled run for users %s", due)
        run(user_ids=due, wait=True)  # never skip the daily email because a manual run is busy


def is_running() -> bool:
    return _run_lock.locked()
