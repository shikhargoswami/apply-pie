"""The daily run: fetch -> filter -> dedupe -> prioritise -> Excel -> email, per user.

Companies are fetched once for the union of everyone's roles; each user then gets
their own filtering, history (never resent), report and email.

Scheduled emails go out exactly on the hour each user picked: the search for an hour's users
starts config.PREFETCH_MINUTES earlier (prefetch_ahead) and the results are delivered at :00
(deliver_scheduled). If nothing was prefetched (e.g. the server restarted in between), or a
user's choices changed after the search, delivery falls back to searching right then.

A full search that finished less than REUSE_MINUTES ago, and covers the users' roles, is reused
instead of crawling every careers site again (next hour's users, "Search now", new sign-ups)."""
from __future__ import annotations

import logging
import multiprocessing
import os
import threading
from concurrent.futures import ThreadPoolExecutor
import time
from datetime import datetime, timedelta, timezone

from . import analytics, emails, store
from .config import PREFETCH_MINUTES, REPORTS_DIR
from .http import OUT_OF_TIME, Http
from .mailer import send_report, mail_configured
from .matching import build_title_matcher, experience_matches, format_experience, parse_experience
from .models import Job, SourceResult
from .report import IST, referral_message, report_name, write_excel
from .sources import ADAPTERS, Ctx, apply_region, ctx_for

log = logging.getLogger(__name__)
_run_lock = threading.Lock()

# Delivery hour (IST, "YYYY-MM-DD HH") -> prefetched search, and a flag set once it is ready.
_prefetched: dict[str, dict] = {}
_prefetch_ready: dict[str, threading.Event] = {}
# The latest full search. Reusing it spares the careers sites (and the 1 GB server) a crawl every hour;
# the cost is that a job posted in the meantime arrives in the next day's email.
REUSE_MINUTES = 120
# The scheduled search stops this long before the email hour, leaving time to finish the companies in progress
# and send every email on the hour. Companies it didn't reach are searched again for the next email.
CUTOFF_MARGIN = 5 * 60  # seconds
_last: dict | None = None
# Users who asked for a search ("Search now", finishing sign-up) that is queued or running.
# Only they see "searching"; everyone else can keep using the site normally.
_running_for: set[int] = set()


def _time_left(ctx) -> float:
    deadline = getattr(getattr(ctx, "http", None), "deadline", None)
    return float("inf") if deadline is None else deadline - time.time()


def fetch_company(c: dict, ctx: Ctx) -> SourceResult:
    res = SourceResult(c["name"], c["ats"])
    if _time_left(ctx) <= 0:  # the email cut-off: not searched today, so the next search includes its jobs
        res.error = f"Blocked: {OUT_OF_TIME}"
        return res
    try:
        res.jobs = apply_region(c, ADAPTERS[c["ats"]](c, ctx_for(c, ctx)))
    except Exception as e:  # one broken site must never kill the whole run
        log.warning("%s (%s) failed: %s", c["name"], c["ats"], e)
        res.error = f"{type(e).__name__}: {e}"[:300]
    log.info("%-16s %-15s %3d matches %s", c["name"], c["ats"], len(res.jobs), res.error)
    return res


# A search parses thousands of postings and drives Chromium. In the web process it would hold Python's
# GIL and stall every page for its 5-30 minutes, so it runs in its own process at lower CPU priority.
SEARCH_IN_CHILD = os.environ.get("SEARCH_PROCESS", "1") == "1"


def _child_init() -> None:
    os.nice(10)  # the website goes first; Chromium started from here inherits this too
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [search] %(message)s")


def _fetch_here(companies: list[dict], roles: list[str], max_age: int,
                deadline: float | None = None) -> list[SourceResult]:
    ctx = Ctx(roles=roles, title_ok=build_title_matcher(roles, []), http=Http(), max_age_days=max_age,
              details=store.JobDetails())
    ctx.http.deadline = deadline
    return fetch_all(companies, ctx)


# A search that runs longer than this is stuck (the slowest real ones took ~2.5 h on Workday's bad days).
# The child is killed so later hours can run, instead of every email waiting on it until a restart.
SEARCH_TIMEOUT = 3 * 3600


def _fetch(companies: list[dict], roles: list[str], max_age: int, deadline: float | None = None) -> list[SourceResult]:
    if not SEARCH_IN_CHILD:
        return _fetch_here(companies, roles, max_age, deadline)
    pool = multiprocessing.get_context("spawn").Pool(1, initializer=_child_init)
    try:
        return pool.apply_async(_fetch_here, (companies, roles, max_age, deadline)).get(timeout=SEARCH_TIMEOUT)
    finally:
        pool.terminate()  # the result is in hand, or the child is stuck: either way it goes


RATE_LIMIT_PAUSE = 120  # seconds


def fetch_all(companies: list[dict], ctx: Ctx) -> list[SourceResult]:
    api = [c for c in companies if c["ats"] != "browser"]
    browser = [c for c in companies if c["ats"] == "browser"]
    # Browser-only sites start at once, beside the API companies, instead of after them: the search ends
    # ~8 minutes sooner. Still one Chromium at a time (browser._slots), so the rescue below waits its turn.
    with ThreadPoolExecutor(max_workers=1) as browser_pool:
        browser_results = browser_pool.submit(lambda: [fetch_company(c, ctx) for c in browser])
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda c: fetch_company(c, ctx), api))
        # Companies whose site said "too many requests" get one more try at the end, after a pause, instead of
        # dropping out of today's search.
        limited = [i for i, r in enumerate(results) if "429" in (r.error or "")]
        if limited:
            log.info("retrying %d rate-limited companies after %ds", len(limited), RATE_LIMIT_PAUSE)
            time.sleep(max(0.0, min(RATE_LIMIT_PAUSE, _time_left(ctx))))
            for i in limited:
                results[i] = fetch_company(api[i], ctx)
            still = [i for i in limited if "429" in (results[i].error or "")]
            if still:  # last resort, so no company drops out of the day: the browser, one company at a time
                log.info("%d companies still rate-limited; retrying through the browser", len(still))
                ctx.http.browser_on_rate_limit = True
                try:
                    for i in still:
                        results[i] = fetch_company(api[i], ctx)
                finally:
                    ctx.http.close_browser()
        results += browser_results.result()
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
        first = not analytics.user_did(user["id"], "first_email")
        if send_email:
            if not mail_configured():
                msg = "Email skipped: email is not configured on the server."
            elif not s["email_verified"]:
                # Jobs stay unseen, so the first email after they verify includes them.
                msg = "Not emailed yet: confirm your email address first (link in your inbox)."  # not a server fault
            elif not jobs and not first:
                # An empty email every day teaches people to ignore us; only the first one says "nothing yet".
                msg = "No new jobs, so no email was sent."
            else:
                subject, body_html, body_text = emails.daily(jobs, s)
                send_report(to, subject, body_html, path if jobs else None, body_text)
                emailed, msg = True, f"Emailed to {to}"

        if emailed and first:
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


def _search(users: list[dict], only: list[str] | None = None, deadline: float | None = None) -> dict:
    """Fetch every company once for the union of these users' roles. Past the deadline (epoch seconds), companies
    not yet read are skipped, so the email still goes out on time; the next search includes them."""
    all_settings = [store.user_settings(u) for u in users]
    roles = sorted({r for s in all_settings for r in s["roles"]})
    max_age = max(int(s["max_age_days"]) for s in all_settings)
    companies = store.pipeline_companies()
    if only:
        wanted = {o.lower() for o in only}
        companies = [c for c in companies if c["name"].lower() in wanted]
    started = time.monotonic()
    results = _fetch(companies, roles, max_age, deadline)
    seconds = time.monotonic() - started
    if not only:
        store.record_source_health(
            [{"company": r.company, "found": len(r.jobs), "error": r.error} for r in results])
        analytics.record("fetch", ms=int(seconds * 1000), meta=f"{len(companies)} companies")
    log.info("searched %d companies for %d user(s) in %.0fs", len(companies), len(users), seconds)
    return {"results": results, "roles": set(roles), "max_age": max_age, "at": time.monotonic()}


def _covers(search: dict | None, users: list[dict]) -> bool:
    """The search looked for every role these users want, as far back as they want."""
    return bool(search) and all(set(s["roles"]) <= search["roles"] and int(s["max_age_days"]) <= search["max_age"]
                                for s in map(store.user_settings, users))


def _search_or_reuse(users: list[dict], only: list[str] | None = None, deadline: float | None = None) -> dict:
    """Call with _run_lock held."""
    global _last
    if not only and _last and time.monotonic() - _last["at"] < REUSE_MINUTES * 60 and _covers(_last, users):
        log.info("reusing the search from %.0f min ago", (time.monotonic() - _last["at"]) / 60)
        return _last
    found = _search(users, only, deadline)
    if not only:
        _last = found
    return found


def _runnable(user_ids: list[int] | None) -> list[dict]:
    # Accounts without roles (still onboarding) have nothing to search for, so they're skipped.
    return [u for u in store.all_users() if (user_ids is None or u["id"] in user_ids)
            and store.user_settings(u)["roles"]]


def run(user_ids: list[int] | None = None, send_email: bool = True, mark_seen: bool | None = None,
        only: list[str] | None = None, wait: bool = False) -> list[dict] | dict:
    mine = set(user_ids or [])
    _running_for.update(mine)
    try:
        if not _run_lock.acquire(blocking=wait):
            return {"status": "busy", "message": "A run is already in progress"}
        try:
            users = _runnable(user_ids)
            if not users:
                return {"status": "skipped", "message": "No users to run for (create an account first)"}
            results = _search_or_reuse(users, only)["results"]
            return [deliver(u, results, send_email, mark_seen) for u in users]
        finally:
            _run_lock.release()
    finally:
        _running_for.difference_update(mine)


def _due(hour: int) -> list[int]:
    """Users whose daily email is on, confirmed and due at this IST hour. Unconfirmed accounts can't be emailed,
    so they don't widen the search; their first email after confirming still includes every job since."""
    return [u["id"] for u in _runnable(None)
            if (s := store.user_settings(u)).get("daily_email", True) and s.get("email_verified", True)
            and int(s["run_hour"]) == hour]


def _slot(at: datetime) -> str:
    return at.astimezone(IST).strftime("%Y-%m-%d %H")


def prefetch_ahead(now: datetime | None = None) -> None:
    """Runs every hour, config.PREFETCH_MINUTES before the hour it searches for (17:00 for 19:00 with 120):
    search for the users due then, so that deliver_scheduled can email them the moment that hour starts."""
    now = (now or datetime.now(IST)).astimezone(IST)
    target = (now + timedelta(minutes=PREFETCH_MINUTES)).replace(minute=0, second=0, microsecond=0)
    slot = _slot(target)
    due = _due(target.hour)
    if not due:
        return
    ready = _prefetch_ready.setdefault(slot, threading.Event())
    try:
        with _run_lock:  # waits for a manual run that is still going
            log.info("prefetching %s IST for users %s", slot, due)
            _running_for.update(due)  # their Jobs page and the admin page show "searching"
            _prefetched[slot] = _search_or_reuse(_runnable(due), deadline=target.timestamp() - CUTOFF_MARGIN)
    except Exception:
        log.exception("prefetch for %s failed; delivery will search again", slot)
    finally:
        _running_for.difference_update(due)
        ready.set()


def deliver_scheduled(now: datetime | None = None) -> None:
    """Runs on the hour: email every user due now, using the search prefetched for this hour."""
    now = (now or datetime.now(IST)).astimezone(IST)
    slot = _slot(now)
    # Drop leftovers of earlier hours (e.g. a missed delivery), but never one whose search is still running:
    # that hour's delivery may be waiting for it right now.
    for stale in [k for k in {*_prefetched, *_prefetch_ready} if k < slot]:
        if stale not in _prefetch_ready or _prefetch_ready[stale].is_set():
            _prefetched.pop(stale, None)
            _prefetch_ready.pop(stale, None)
    due = _due(now.hour)
    pending = _prefetch_ready.get(slot)
    if pending and not pending.is_set():
        log.warning("search for %s IST is still running; emails will go out when it finishes", slot)
        pending.wait(timeout=3600)
    _prefetch_ready.pop(slot, None)
    found = _prefetched.pop(slot, None)
    if not due:
        return
    covered = [u for u in _runnable(due) if _covers(found, [u])]
    if covered:
        log.info("delivering %s IST to users %s", slot, [u["id"] for u in covered])
        with _run_lock:
            for u in covered:
                deliver(u, found["results"], send_email=True, mark_seen=None)
    rest = [uid for uid in due if uid not in {u["id"] for u in covered}]
    if rest:  # nothing prefetched, or the user changed roles / joined after the search
        log.info("no prefetched search for users %s at %s IST; searching now", rest, slot)
        run(user_ids=rest, wait=True)  # never skip the daily email because a manual run is busy


def is_running_for(uid: int) -> bool:
    return uid in _running_for
