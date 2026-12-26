"""Website: accounts, jobs, applications, companies, settings. Also hosts the scheduler."""
from __future__ import annotations

import logging
import os
import re
import asyncio
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urlparse

import hmac
import json

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import analytics, announcements, emails, fmt, housekeeping, interview, store
from .auth import (gate_limiter, hash_password, login_limiter, password_stamp, read_reset_token, read_verify_token,
                   reset_limiter, reset_token, session_secret, signup_open, verify_limiter, verify_password,
                   verify_token)
from .config import (APP_ENV, APP_NAME, APP_VERSION, POPULAR_ROLES, PREFETCH_MINUTES, REPORTS_DIR, ROLE_SUGGESTIONS,
                     SITE_URL, access_codes, private_mode)
from .detect import careers_url, count_matching, describe, verify_company
from .housekeeping import REPORT_DAYS
from .mailer import send_report, mail_configured
from .models import Job
from .pipeline import deliver_scheduled, is_running_for, prefetch_ahead, run
from .report import referral_message

log = logging.getLogger(__name__)
HERE = Path(__file__).parent
templates = Jinja2Templates(directory=str(HERE / "templates"))
scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
SCHEDULE_DEPTH = 4  # hours that may queue behind a slow one; 4 searches + 4 deliveries + 2 others fit the 10 scheduler threads
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Grievance contact shown on the public Terms and Privacy pages (IT Rules 2021 / DPDP Act). Never falls back to
# the sending account, which may be someone's personal inbox; unset, the pages say "reply to any email".
GRIEVANCE_EMAIL = os.environ.get("GRIEVANCE_EMAIL", "").strip()


templates.env.filters["ago"] = fmt.ago
templates.env.filters["hue"] = fmt.hue


@asynccontextmanager
async def lifespan(_app):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    store.init_db()
    store.mark_stale_runs_failed()
    scheduler.add_job(analytics.safe_flush, "interval", seconds=10, id="analytics", coalesce=True, replace_existing=True)
    # Daily tidy-up at 03:30 IST (reports, old history, database compaction), plus once at startup.
    scheduler.add_job(housekeeping.safe_cleanup, CronTrigger(hour=3, minute=30), id="housekeeping",
                      replace_existing=True, misfire_grace_time=3600, coalesce=True)
    threading.Thread(target=housekeeping.safe_cleanup, daemon=True).start()
    if os.environ.get("RUN_SCHEDULER", "1") == "1":
        # Each user is emailed exactly at their chosen hour (IST): the search for that hour starts
        # PREFETCH_MINUTES early, and the emails go out on the hour. max_instances: while one hour's search runs
        # long, the next hours must still start (they queue on pipeline's run lock); with the default of 1 the
        # scheduler silently skipped them and those users got no email that day (2–3 Dec 2026).
        scheduler.add_job(prefetch_ahead, CronTrigger(minute=-PREFETCH_MINUTES % 60), id="prefetch",
                          replace_existing=True, misfire_grace_time=600, coalesce=True, max_instances=SCHEDULE_DEPTH)
        scheduler.add_job(deliver_scheduled, CronTrigger(minute=0), id="hourly", replace_existing=True,
                          misfire_grace_time=1800, coalesce=True, max_instances=SCHEDULE_DEPTH)
    if scheduler.get_jobs():
        if not scheduler.running:
            scheduler.start()
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)
    analytics.safe_flush()


app = FastAPI(title=APP_NAME, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

# ---------------------------------------------------------------- private beta gate
# Registered before SessionMiddleware so it runs inside it and can read the session.
GATE_OPEN = {"/gate", "/login", "/logout", "/forgot", "/reset", "/privacy", "/terms", "/verify", "/healthz",
             "/robots.txt", "/favicon.ico"}
GATE_STATIC = {"/static/app.css", "/static/app.js", "/static/theme.js", "/static/logo.svg",
               "/static/logo-email.png"}  # emails show the logo to people who aren't signed in


def _safe_next(path: str | None) -> str:
    return path if path and path.startswith("/") and not path.startswith("//") else "/"


@app.middleware("http")
async def private_gate(request: Request, call_next):
    """While PRIVATE_MODE=1, everything except the gate, log-in and privacy page needs an access code
    or an account. Logged-in users and visitors who entered a valid code pass through."""
    path = request.url.path
    if (not private_mode() or path in GATE_OPEN or path in GATE_STATIC
            or request.session.get("uid") or request.session.get("gate")):
        return await call_next(request)
    if path == "/e":
        return Response(status_code=204)
    if request.method == "GET" and not path.startswith("/static"):
        target = path + (f"?{request.url.query}" if request.url.query else "")
        return RedirectResponse(f"/gate?next={quote(target)}", status_code=303)
    return PlainTextResponse("Not found", status_code=404)


app.add_middleware(SessionMiddleware, secret_key=session_secret(), same_site="lax",
                   https_only=os.environ.get("HTTPS_ONLY", "0") == "1", max_age=30 * 24 * 3600)


@app.middleware("http")
async def track_requests(request: Request, call_next):
    """Page views + response times for the admin dashboard. Never blocks or breaks a request."""
    started = time.perf_counter()
    response = await call_next(request)
    path = request.url.path
    ua = request.headers.get("user-agent", "")
    if path.startswith("/static") or path in ("/healthz", "/e", "/favicon.ico") or analytics.is_bot(ua):
        return response
    try:
        view = (request.method == "GET" and response.status_code == 200
                and response.headers.get("content-type", "").startswith("text/html"))
        analytics.record(analytics.request_kind(path, view),
                         user_id=(request.scope.get("session") or {}).get("uid"),
                         visitor=analytics.visitor_id(analytics.client_ip(request), ua),
                         path=analytics.normalize_path(path), ref=analytics.source(request) if view else None,
                         device=analytics.device(ua), status=response.status_code,
                         ms=int((time.perf_counter() - started) * 1000))
    except Exception:
        log.exception("tracking failed")
    return response


# Strict browser security policy: only our own scripts run (no inline scripts or handlers), the site
# can't be framed, and nothing is loaded from other sites except Google Fonts.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'")


@app.middleware("http")
async def security(request: Request, call_next):
    """Outermost layer: block cross-site form posts (CSRF) and add security headers to every response."""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        source = request.headers.get("origin") or request.headers.get("referer")
        if source and urlparse(source).netloc != request.url.netloc:
            return PlainTextResponse("Cross-site request blocked", status_code=403)
    response = await call_next(request)
    h = response.headers
    h.setdefault("Content-Security-Policy", CSP)
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")  # pages may set a stricter one
    mic = "(self)" if request.url.path.startswith("/interview/") else "()"  # "Speak" in practice interviews
    h["Permissions-Policy"] = f"camera=(), microphone={mic}, geolocation=(), payment=()"
    h["Cross-Origin-Opener-Policy"] = "same-origin"
    if os.environ.get("HTTPS_ONLY", "0") == "1":
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if private_mode() or APP_ENV != "prod":
        h["X-Robots-Tag"] = "noindex, nofollow"
    if (request.scope.get("session") or {}).get("uid") and h.get("content-type", "").startswith("text/html"):
        h["Cache-Control"] = "no-store"  # signed-in pages never sit in shared or back-button caches
    return response


# ---------------------------------------------------------------- helpers

def _password_stamp(user: dict) -> str:
    """Changes whenever the password changes, so old sessions stop working."""
    return password_stamp(user["password_hash"])


def _start_session(request: Request, user: dict) -> None:
    request.session.clear()
    request.session["uid"] = user["id"]
    request.session["pw"] = _password_stamp(user)


class LoginRequired(Exception):
    pass


@app.exception_handler(LoginRequired)
def _to_login(request: Request, _exc):
    return RedirectResponse("/login", status_code=303)


def current_user(request: Request) -> dict:
    uid = request.session.get("uid")
    user = store.get_user(uid) if uid else None
    stamp = request.session.get("pw")
    if not user or (stamp and stamp != _password_stamp(user)):
        request.session.clear()
        raise LoginRequired()
    if not stamp:  # sessions from before password stamps
        request.session["pw"] = _password_stamp(user)
    return user


def flash(request: Request, message: str, level: str = "ok") -> None:
    """Feedback (saved, wrong password…): a toast. Anything asking the user to act goes through ask()."""
    request.session["flash"] = [level, message]


def ask(request: Request, title: str, body: str, actions: list[tuple] = (), close: str = "Close") -> None:
    """A call to action shown as a pop-up on the next page: actions are (button label, URL it POSTs to),
    optionally with a dict of form fields to send and a method ("get" opens a page instead)."""
    request.session["dialog"] = {"title": title, "body": body, "close": close,
                                 "actions": [{"label": a[0], "url": a[1], "fields": a[2] if len(a) > 2 else {},
                                              "method": a[3] if len(a) > 3 else "post"} for a in actions]}


def back(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=303)


def render(request: Request, name: str, user: dict | None, **ctx):
    msg = request.session.pop("flash", None)
    base = {"user": user, "flash": msg, "dialog": request.session.pop("dialog", None), "tab": name.split(".")[0],
            "smtp_ok": mail_configured(),
            "running": bool(user) and is_running_for(user["id"]), "app_name": APP_NAME, "app_env": APP_ENV,
            "app_version": APP_VERSION, "site_url": SITE_URL, "private": private_mode(),
            "interview_live": interview.LLM.ready()}
    if user:
        base["notifications"] = store.unread_notifications(user["id"])
        base["s"] = store.user_settings(user)
        base["news"] = announcements.whats_new("/" + base["tab"])
    return templates.TemplateResponse(request, name, {**base, **ctx})


def email_user(user: dict, subject: str, message: str, *, eyebrow: str = APP_NAME, cta_label: str = "",
               cta_path: str = "/jobs?ref=email") -> None:
    """A one-off email in the shared design (company added, needs confirmation…)."""
    to = store.user_settings(user).get("email_to") or user["email"]
    if mail_configured():
        try:
            body_html, body_text = emails.notice(subject, message, eyebrow=eyebrow, cta_label=cta_label, cta_path=cta_path)
            send_report(to, subject, body_html, None, body_text)
        except Exception as e:
            log.warning("notification email failed: %s", e)


# ---------------------------------------------------------------- auth

@app.get("/login")
def login_page(request: Request):
    if store.user_count() == 0:
        return back("/signup")
    return render(request, "login.html", None, signup=signup_open(store.user_count()))


@app.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...)):
    email = email.strip().lower()
    ip = analytics.client_ip(request)
    if login_limiter.blocked(ip, email):
        flash(request, "Too many attempts. Wait 15 minutes and try again.", "error")
        return back("/login")
    user = store.get_user_by_email(email)
    if not user or not verify_password(password, user["password_hash"]):
        login_limiter.fail(ip, email)
        analytics.event(request, "login_failed")
        flash(request, "Wrong email or password.", "error")
        return back("/login")
    login_limiter.reset(email)
    _start_session(request, user)
    analytics.event(request, "login", user["id"])
    return back("/jobs")


# ---------------------------------------------------------------- forgot / reset password

@app.get("/forgot")
def forgot_page(request: Request):
    return render(request, "forgot.html", None, step="ask")


@app.post("/forgot")
def forgot_send(request: Request, email: str = Form(...)):
    """Always answers the same way, so the form can't reveal who has an account."""
    email = email.strip().lower()
    ip = analytics.client_ip(request)
    if reset_limiter.blocked(ip, email):
        flash(request, "Too many requests. Wait an hour and try again.", "error")
        return back("/forgot")
    reset_limiter.fail(ip, email)
    user = store.get_user_by_email(email)
    if user and mail_configured():
        link = f"{SITE_URL}/reset?token={reset_token(user)}"
        try:
            body_html, body_text = emails.notice(
                "Reset your password",
                "Someone (hopefully you) asked to reset the password for this account. The link works for one hour "
                "and only once. If you didn't ask, ignore this email and your password stays the same.",
                eyebrow="Account", cta_label="Choose a new password", cta_url=link)
            send_report(user["email"], "Reset your Apply Pie password", body_html, None, body_text)
        except Exception as e:
            log.warning("reset email failed: %s", e)
        analytics.event(request, "password_reset_requested", user["id"])
    return render(request, "forgot.html", None, step="sent", email=email)


@app.get("/reset")
def reset_page(request: Request, token: str = ""):
    user = read_reset_token(token, store.get_user)
    response = render(request, "forgot.html", None, step="reset" if user else "expired", token=token)
    response.headers["Referrer-Policy"] = "no-referrer"  # the token must never leak to other sites
    return response


@app.post("/reset")
def reset_save(request: Request, token: str = Form(...), password: str = Form(...)):
    user = read_reset_token(token, store.get_user)
    if not user:
        return render(request, "forgot.html", None, step="expired")
    if len(password) < 8:
        flash(request, "Use at least 8 characters for your password.", "error")
        return back(f"/reset?token={quote(token)}")
    store.update_user(user["id"], password_hash=hash_password(password))
    user = store.get_user(user["id"])
    login_limiter.reset(user["email"])
    _start_session(request, user)  # signed in here; every other session is signed out by the new stamp
    analytics.event(request, "password_reset_done", user["id"])
    flash(request, "Password updated. You're signed in, and signed out everywhere else.")
    return back("/jobs")


# ---------------------------------------------------------------- private beta gate pages

@app.get("/gate")
def gate_page(request: Request):
    if not private_mode() or request.session.get("gate") or request.session.get("uid"):
        return back(_safe_next(request.query_params.get("next")))
    return render(request, "gate.html", None, next=_safe_next(request.query_params.get("next")))


@app.post("/gate")
def gate_enter(request: Request, code: str = Form(""), next: str = Form("/")):
    ip = analytics.client_ip(request)
    if gate_limiter.blocked(ip):
        flash(request, "Too many attempts. Wait 15 minutes and try again.", "error")
        return back("/gate")
    if any(hmac.compare_digest(code.strip().lower(), c.lower()) for c in access_codes()):
        request.session["gate"] = True
        analytics.event(request, "gate_pass")
        return back(_safe_next(next))
    gate_limiter.fail(ip)
    analytics.event(request, "gate_fail")
    flash(request, "That code didn't work. Check it and try again.", "error")
    return back("/gate?next=" + quote(_safe_next(next)))


@app.get("/privacy")
def privacy_page(request: Request):
    uid = request.session.get("uid")
    return render(request, "privacy.html", store.get_user(uid) if uid else None, grievance=GRIEVANCE_EMAIL)


@app.get("/terms")
def terms_page(request: Request):
    uid = request.session.get("uid")
    return render(request, "terms.html", store.get_user(uid) if uid else None, grievance=GRIEVANCE_EMAIL)


@app.get("/signup")
def signup_page(request: Request):
    n = store.user_count()
    if not signup_open(n):
        flash(request, "Sign-up is closed on this site. Ask the admin for an account.", "error")
        return back("/login")
    role = request.query_params.get("role", "").strip()[:60]
    return render(request, "signup.html", None, first=n == 0, signup=True, role=role)


def _clean_roles(text: str) -> list[str]:
    seen, roles = set(), []
    for r in text.split(","):
        r = " ".join(r.split())[:60]
        if r and r.lower() not in seen:
            seen.add(r.lower())
            roles.append(r)
    return roles[:8]


@app.post("/signup")
def signup(request: Request, name: str = Form(""), email: str = Form(...), password: str = Form(...),
           confirm: str = Form(""), role: str = Form(""), agree: bool = Form(False)):
    email = email.strip().lower()
    if not signup_open(store.user_count()):
        return back("/login")
    name = " ".join(name.split())[:80]
    error = (None if name else "Enter your name.") \
        or (None if EMAIL_RE.match(email) else "Enter a valid email.") \
        or (None if len(password) >= 8 else "Use at least 8 characters for your password.") \
        or (None if not confirm or password == confirm else "Passwords don't match.") \
        or ("There's already an account with this email. Log in instead?" if store.get_user_by_email(email) else None) \
        or (None if agree else "Please confirm you're 18 or older and agree to the Terms and Privacy Policy.")
    if error:
        flash(request, error, "error")
        return back("/signup" + (f"?role={quote(role)}" if role else ""))
    uid = store.create_user(email, hash_password(password), name)
    updates = {"terms_accepted_at": store.now_iso()}
    if role:
        updates["roles"] = _clean_roles(role)
    if mail_configured():  # without email there's nothing to verify (or send)
        updates["email_verified"] = False
    store.save_user_settings(uid, updates)
    user = store.get_user(uid)
    if not updates.get("email_verified", True):
        _send_verification(user)
    analytics.event(request, "signup", uid, meta=role[:60] or None)
    _start_session(request, user)
    return back("/welcome")


# ---------------------------------------------------------------- email verification

def _send_verification(user: dict) -> None:
    link = f"{SITE_URL}/verify?token={verify_token(user)}"
    try:
        body_html, body_text = emails.notice(
            "Confirm your email",
            "Tap the button to confirm this is your email address. We only send your daily job shortlist after "
            "you confirm. The link works for 7 days. If you didn't create an Apply Pie account, ignore this email.",
            eyebrow="Account", cta_label="Confirm my email", cta_url=link)
        send_report(user["email"], "Confirm your email for Apply Pie", body_html, None, body_text)
    except Exception as e:
        log.warning("verification email failed: %s", e)


def _ask_to_verify(request: Request, user: dict, title: str = "Confirm your email to get your shortlist") -> None:
    ask(request, title, f"We sent a confirmation link to {user['email']}. Open it to start your daily shortlist and "
                        "\"Search now & email\". Can't find it? Check spam, or send a new link.",
        [("Send a new link", "/verify/resend")], close="Later")


@app.get("/verify")
def verify_email(request: Request, token: str = ""):
    user = read_verify_token(token, store.get_user)
    if not user:
        me = store.get_user(request.session["uid"]) if request.session.get("uid") else None
        if me:
            _ask_to_verify(request, me, "That link has expired")
        else:
            flash(request, "That confirmation link is invalid or expired. Log in to send a new one.", "error")
        return back("/jobs" if me else "/login")
    s = store.user_settings(user)
    if not s["email_verified"]:
        store.save_user_settings(user["id"], {"email_verified": True})
        analytics.event(request, "email_verified", user["id"])
        if s["onboarded"] and not analytics.user_did(user["id"], "first_email"):
            # Their first shortlist was held back until now: send it (it reuses a recent search when it can).
            threading.Thread(target=run, kwargs={"user_ids": [user["id"]], "send_email": True, "wait": True},
                             daemon=True).start()
    flash(request, "Email confirmed. Your shortlist will arrive in your inbox.")
    response = back("/jobs" if request.session.get("uid") == user["id"] else "/login")
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.post("/verify/resend")
def verify_resend(request: Request, user=Depends(current_user)):
    if store.user_settings(user)["email_verified"]:
        return back("/jobs")
    if verify_limiter.blocked(str(user["id"])):
        flash(request, "We've sent several links already. Check your spam folder, or try again in an hour.", "error")
        return back("/jobs")
    verify_limiter.fail(str(user["id"]))
    _send_verification(user)
    flash(request, f"Sent a new confirmation link to {user['email']}.")
    return back("/jobs")


# ---------------------------------------------------------------- onboarding

@app.get("/welcome")
def welcome_page(request: Request, user=Depends(current_user)):
    return render(request, "welcome.html", user, step=1, popular=POPULAR_ROLES)


@app.post("/welcome")
def welcome_save(request: Request, roles: str = Form(""), years_experience: float = Form(0),
                 user=Depends(current_user)):
    clean = _clean_roles(roles)
    if not clean:
        flash(request, "Add at least one role you're looking for.", "error")
        return back("/welcome")
    store.save_user_settings(user["id"], {"roles": clean, "years_experience": max(0.0, min(40.0, years_experience))})
    analytics.event(request, "onboarding_roles", user["id"], meta=", ".join(clean)[:80])
    return back("/welcome/2")


@app.get("/welcome/2")
def welcome_page_2(request: Request, user=Depends(current_user)):
    if not store.user_settings(user)["roles"]:
        return back("/welcome")
    return render(request, "welcome.html", user, step=2, popular=POPULAR_ROLES)


@app.post("/welcome/2")
def welcome_finish(request: Request, run_hour: int = Form(19), include_abroad: bool = Form(False),
                   name: str = Form(""), current_title: str = Form(""), experience_summary: str = Form(""),
                   user=Depends(current_user)):
    first_time = not store.user_settings(user)["onboarded"]
    updates = {"run_hour": max(0, min(23, run_hour)), "include_abroad": include_abroad, "onboarded": True,
               "current_title": current_title.strip()[:80], "experience_summary": experience_summary.strip()[:200]}
    if name.strip():
        updates["candidate_name"] = name.strip()[:80]
        store.update_user(user["id"], name=name.strip()[:80])
    store.save_user_settings(user["id"], updates)
    analytics.event(request, "onboarding_done", user["id"])
    if first_time:
        # The first batch is the moment of value: start it now instead of waiting for the evening.
        threading.Thread(target=run, kwargs={"user_ids": [user["id"]], "send_email": True, "wait": True},
                         daemon=True).start()
        analytics.event(request, "first_search_started", user["id"])
        return back("/jobs?welcome=1")
    flash(request, "Saved.")
    return back("/jobs")


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    flash(request, "You're logged out.")
    return back("/login")


# ---------------------------------------------------------------- jobs

@app.get("/")
def home(request: Request):
    uid = request.session.get("uid")
    if uid and store.get_user(uid):
        return back("/jobs")
    companies = [c for c in store.list_companies() if c["status"] == "active" and c["enabled"]]
    with store.connect() as con:
        delivered = con.execute("SELECT COUNT(*) FROM user_jobs WHERE emailed_at IS NOT NULL").fetchone()[0]
    return render(request, "landing.html", None, signup=signup_open(store.user_count()), popular=POPULAR_ROLES,
                  company_count=len(companies), company_names=[c["name"] for c in companies],
                  intl_count=sum(c["region"] == "international" for c in companies), delivered=delivered)


@app.get("/robots.txt")
def robots():
    if private_mode():
        # Crawlers may fetch pages so they see the noindex header and drop the site; a Disallow here
        # would stop them reading it and can leave the bare URL listed in search results.
        return PlainTextResponse("User-agent: *\nAllow: /\n")
    private = ["/jobs", "/applied", "/companies", "/settings", "/account", "/admin", "/welcome", "/reports", "/e"]
    lines = ["User-agent: *", "Allow: /", *(f"Disallow: {p}" for p in private), f"Sitemap: {SITE_URL}/sitemap.xml"]
    return PlainTextResponse("\n".join(lines) + "\n")


@app.get("/sitemap.xml")
def sitemap():
    if private_mode():
        raise HTTPException(404)
    urls = "".join(f"<url><loc>{SITE_URL}{p}</loc></url>" for p in ("/", "/signup", "/login"))
    return Response('<?xml version="1.0" encoding="UTF-8"?>'
                    f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                    media_type="application/xml")


@app.get("/jobs")
def jobs_page(request: Request, user=Depends(current_user)):
    s = store.user_settings(user)
    if not s["onboarded"]:
        return back("/welcome")
    jobs = store.user_jobs(user["id"], applied=False)
    for j in jobs:
        ext = j["key"].split("|", 1)[-1]
        j["referral"] = referral_message(
            Job(j["company"], j["title"], j["url"] or "", ext_id="" if ext == j["url"] else ext), s)
        j["p"] = (j["priority"] or "P4")[:2]
    applied = store.user_jobs(user["id"], applied=True)
    runs = store.recent_runs(user["id"], 5)
    # Getting-started checklist, shown until every step is done.
    checklist = [
        ("Tell us what you're looking for", True),
        ("Get your first batch of jobs", bool(jobs or applied or any(r["status"] != "running" for r in runs))),
        ("Copy a referral message for a job", analytics.user_did(user["id"], "copy_referral")),
        ("Mark a job as applied", bool(applied)),
    ]
    if not s["email_verified"] and not request.session.get("verify_prompted"):
        request.session["verify_prompted"] = True  # once per sign-in; "Search now & email" asks again
        if "dialog" not in request.session:  # don't replace a pop-up that's already waiting
            _ask_to_verify(request, user)
    waitlist = store.user_waitlist(user["id"])
    return render(request, "jobs.html", user, jobs=jobs, runs=runs, fresh=sum(j["p"] == "P1" for j in jobs),
                  on_pro_list=("pro", "") in waitlist, referral_asked={c for f, c in waitlist if f == "referral"},
                  practice_asked={c for f, c in waitlist if f == "interview"},
                  applied_count=len(applied), checklist=None if all(d for _, d in checklist) else checklist,
                  welcome=request.query_params.get("welcome") == "1")


@app.post("/jobs/{job_id}/applied")
def mark_applied(job_id: int, request: Request, applied: bool = Form(True), user=Depends(current_user)):
    store.set_applied(user["id"], job_id, applied)
    analytics.event(request, "applied" if applied else "unapplied", user["id"])
    flash(request, "Moved to Applied." if applied else "Moved back to Jobs.")
    return back("/applied" if not applied else "/jobs")


@app.post("/waitlist")
def waitlist_join(request: Request, feature: str = Form(...), company: str = Form(""), next: str = Form("/jobs"),
                  user=Depends(current_user)):
    """"Get Pro", "Request a referral" and practice interviews before they exist: measures who would use them,
    and who to tell first."""
    company = " ".join(company.split())[:80] if feature in ("referral", "interview") else ""
    if feature not in store.WAITLIST_FEATURES or (feature == "referral" and not company):
        raise HTTPException(400)
    if store.join_waitlist(user["id"], feature, company):
        analytics.event(request, f"waitlist_{feature}", user["id"], meta=company or None)
    flash(request, {
        "pro": "You're on the Pro waitlist. We'll email you first when it launches.",
        "referral": f"Noted: you want a referral review at {company}. We'll email you when referral reviews launch there.",
        "interview": "You're on the practice-interview waitlist" + (f" for {company}" if company else "")
                     + ". We'll email you first when it launches.",
    }[feature])
    return back(_safe_next(next))


@app.post("/run")
def run_now(request: Request, email: bool = Form(True), user=Depends(current_user)):
    if email and not store.user_settings(user)["email_verified"]:
        # The email couldn't be sent anyway; Preview still works for looking at jobs without email.
        _ask_to_verify(request, user, "Confirm your email first")
    elif is_running_for(user["id"]):
        flash(request, "Your search is already running. This page updates automatically.", "error")
    else:
        # wait=True: if someone else's search is running, this one queues behind it (and usually reuses it).
        threading.Thread(target=run, kwargs={"user_ids": [user["id"]], "send_email": email, "wait": True},
                         daemon=True).start()
        analytics.event(request, "search_now" if email else "preview", user["id"])
        flash(request, "Search started. It can take up to 30 minutes; this page refreshes automatically.")
    return back("/jobs")


@app.get("/reports/{name}")
def download(name: str, request: Request, user=Depends(current_user)):
    folder = (REPORTS_DIR / f"u{user['id']}").resolve()
    path = (folder / name).resolve()
    if path.parent != folder:
        raise HTTPException(404)
    if not path.exists():
        flash(request, f"That report is no longer on the server: previews are kept for {REPORT_DAYS} days, "
                       "and emailed reports live in your inbox.", "error")
        return back("/settings")
    return FileResponse(path, filename=name)


# ---------------------------------------------------------------- practice interviews

# Without an API key (or with INTERVIEW_ENABLED=0) the tab is the "coming soon" waitlist (phase 0);
# with one, the real thing (jobagent/interview.py, docs/ai-mock-interview.md).

def _interview_jobs(uid: int) -> list[dict]:
    """Jobs to practise for: applications first (Interviewing at the top), then the newest jobs."""
    applied = store.user_jobs(uid, applied=True)
    applied.sort(key=lambda j: j.get("app_status") != "Interviewing")
    return applied + store.user_jobs(uid, applied=False, limit=60)


@app.get("/interview")
def interview_page(request: Request, user=Depends(current_user)):
    asked = {c for f, c in store.user_waitlist(user["id"]) if f == "interview"}
    jobs = _interview_jobs(user["id"])
    interviewing = {j["company"] for j in jobs if j.get("app_status") == "Interviewing"}
    companies = list(dict.fromkeys([j["company"] for j in jobs if j["company"] in interviewing]
                                   + [j["company"] for j in jobs]))[:40]
    past = store.user_interviews(user["id"])
    return render(request, "interview.html", user, tab="interview", asked=asked, companies=companies,
                  interviewing=interviewing, past=past, quota=interview.quota(user), kinds=interview.kinds(),
                  resumable={iv["id"] for iv in past if interview.resumable(iv)},
                  labels=interview.SCORE_LABELS)


@app.get("/interview/new")
def interview_new(request: Request, job: int | None = None, kind: str = "behavioural", user=Depends(current_user)):
    if not interview.LLM.ready():
        return back("/interview")
    jobs = _interview_jobs(user["id"])
    chosen = next((j for j in jobs if j["id"] == job), None) or (store.user_job(user["id"], job) if job else None)
    last = next(iter(store.user_interviews(user["id"], limit=1)), None)
    s = store.user_settings(user)
    background = (last["setup"]["background"] if last else "") or " ".join(
        x for x in (s.get("current_title") and f"{s['current_title']}.", s.get("experience_summary")) if x)
    return render(request, "interview_new.html", user, tab="interview", jobs=jobs, chosen=chosen,
                  kinds=interview.kinds(), kind=kind if kind in interview.kinds() else "behavioural",
                  lengths=interview.lengths(), background=background, quota=interview.quota(user),
                  role=(s.get("roles") or [""])[0])


@app.post("/interview/start")
def interview_start(request: Request, kind: str = Form(...), minutes: int = Form(...), job_id: str = Form(""),
                    role: str = Form(""), description: str = Form(""), background: str = Form(""),
                    consent: str = Form(""), user=Depends(current_user)):
    if not interview.LLM.ready():
        return back("/interview")
    if kind not in interview.kinds() or minutes not in interview.lengths():
        raise HTTPException(400)
    job = store.user_job(user["id"], int(job_id)) if job_id.isdigit() else None
    if job_id and not job:
        raise HTTPException(404)
    if consent != "yes":
        flash(request, "Please tick the box about how your answers are processed, then start.", "error")
        return back(f"/interview/new?job={job_id}&kind={kind}")
    blocked = interview.can_start(user)
    if blocked:
        analytics.event(request, "interview_limit", user["id"], meta=blocked)
        if blocked == "month":
            ask(request, "You've used this month's free practice interview",
                "Pro will include more practice interviews every month, plus instant job alerts and tailored "
                "resume points. Join the waitlist and we'll email you first when it launches. Your next free "
                "interview unlocks on the 1st.",
                [("Join the Pro waitlist", "/waitlist", {"feature": "pro", "next": "/interview"})], close="Not now")
        else:
            flash(request, f"That's {interview.DAILY_LIMIT} practice interviews today. Come back tomorrow.", "error")
        return back("/interview")
    iid = interview.start(user, kind, minutes, job, role, background, description)
    analytics.event(request, "interview_start", user["id"], meta=kind)
    return back(f"/interview/{iid}")


def _own_interview(iid: int, user: dict) -> dict:
    iv = store.get_interview(iid, user["id"])
    if not iv:
        raise HTTPException(404)
    return iv


@app.get("/interview/{iid}")
def interview_room(iid: int, request: Request, user=Depends(current_user)):
    iv = _own_interview(iid, user)
    if not interview.resumable(iv):
        interview.end(iv)
        return back(f"/interview/{iid}/report")
    turns = [t for t in store.interview_turns(iid) if t["role"] != "note"]
    return render(request, "interview_room.html", user, tab="interview", iv=iv, turns=turns,
                  kind=interview.kinds()[iv["kind"]], live=interview.LLM.ready(), voice=interview.voice_ready(),
                  question=min(iv["state"]["q"] + 1, len(iv["setup"]["questions"])))


# shortcut: one small lock per interview, never freed; fine below ~100k interviews between restarts
_turn_locks: dict[int, asyncio.Lock] = {}


@app.post("/interview/{iid}/turn")
async def interview_turn(iid: int, request: Request, answer: str = Form(""), user=Depends(current_user)):
    """Streams the interviewer's reply as newline-delimited JSON (see static/interview.js)."""
    iv = _own_interview(iid, user)
    if iv["status"] != "running" or not interview.LLM.ready():
        return PlainTextResponse("This interview has ended.", status_code=409)
    lock = _turn_locks.setdefault(iid, asyncio.Lock())
    if lock.locked():
        return PlainTextResponse("The interviewer is still speaking.", status_code=409)

    async def events():
        if lock.locked():  # checked again here: no await between this and taking the lock, so it can't race
            yield json.dumps({"type": "error", "message": "The interviewer is still speaking."}) + "\n"
            return
        async with lock:
            fresh = store.get_interview(iid, user["id"])  # another request may have moved it on meanwhile
            if fresh["status"] != "running":
                yield json.dumps({"type": "error", "message": "This interview has ended."}) + "\n"
                return
            async for ev in interview.turn(fresh, answer):
                if ev["type"] == "done" and ev["ended"]:
                    analytics.event(request, "interview_complete", user["id"], meta=fresh["kind"])
                yield json.dumps(ev) + "\n"
    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.get("/interview/{iid}/voice/{idx}")
def interview_voice(iid: int, idx: int, user=Depends(current_user)):
    """The interviewer's saved line `idx`, spoken by Google's voice. Only saved interviewer lines of the user's
    own interview, so the key can't be used to voice anything else."""
    iv = _own_interview(iid, user)
    line = next((t for t in store.interview_turns(iid) if t["idx"] == idx and t["role"] == "interviewer"), None)
    if not line or not interview.voice_ready():
        raise HTTPException(404)
    try:
        audio = interview.voice_audio(iid, idx, interview.voice_name(iv), line["content"])
    except Exception:
        log.exception("interview %s: voice failed", iid)
        raise HTTPException(502) from None  # the page falls back to the browser's voice
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=86400"})


@app.post("/interview/{iid}/end")
def interview_end(iid: int, request: Request, user=Depends(current_user)):
    iv = _own_interview(iid, user)
    if iv["status"] == "running":
        analytics.event(request, "interview_end_early", user["id"], meta=iv["kind"])
    interview.end(iv)
    return back(f"/interview/{iid}/report")


@app.get("/interview/{iid}/report")
def interview_report(iid: int, request: Request, user=Depends(current_user)):
    iv = _own_interview(iid, user)
    if iv["status"] == "running" and interview.resumable(iv):
        return back(f"/interview/{iid}")
    turns = [t for t in store.interview_turns(iid) if t["role"] != "note"]
    stuck = iv["status"] == "scoring" and interview.minutes_since(iv["updated_at"]) > 15  # e.g. a restart mid-report
    return render(request, "interview_report.html", user, tab="interview", iv=iv, turns=turns,
                  kind=interview.kinds()[iv["kind"]], r=iv["report"] or {}, status="failed" if stuck else iv["status"],
                  labels=interview.SCORE_LABELS, verdicts=interview.VERDICT_LABELS)


@app.post("/interview/{iid}/report")
def interview_report_retry(iid: int, request: Request, user=Depends(current_user)):
    iv = _own_interview(iid, user)
    if iv["status"] in ("failed", "scoring") and interview.LLM.ready():
        store.update_interview(iid, status="scoring")
        interview.start_report(iid)
    return back(f"/interview/{iid}/report")


@app.post("/interview/{iid}/rate")
def interview_rate(iid: int, request: Request, rating: int = Form(...), user=Depends(current_user)):
    _own_interview(iid, user)
    if not 1 <= rating <= 5:
        raise HTTPException(400)
    store.update_interview(iid, rating=rating)
    analytics.event(request, "interview_rating", user["id"], meta=str(rating))
    flash(request, "Thanks! That helps us make the interviewer more realistic.")
    return back(f"/interview/{iid}/report")


def _offer_practice(request: Request, user: dict, company: str, job_id: int | None = None) -> None:
    """An interview is coming up: the moment practice is worth most."""
    if interview.LLM.ready():
        analytics.event(request, "interview_prompt", user["id"], meta=company[:80])
        ask(request, f"Interview coming up at {company}?",
            "Rehearse it now: a 15 or 25 minute practice interview for this exact role. The interviewer asks what "
            "this job would ask and follows up like a real one, then you get a scored report with what to fix.",
            [("Practise now", "/interview/new", {"job": job_id} if job_id else {}, "get")], close="Not now")
        return
    if any(f == "interview" and c in (company, "") for f, c in store.user_waitlist(user["id"])):
        return
    analytics.event(request, "interview_prompt", user["id"], meta=company[:80])
    ask(request, f"Interview coming up at {company}?",
        "We're building practice interviews for your exact job: an AI interviewer asks the questions this role "
        "would face, follows up like a real one, and then shows you a scored report with what to fix. "
        "Want early access? It's free and commits you to nothing.",
        [("Get early access", "/waitlist", {"feature": "interview", "company": company, "next": "/applied"})],
        close="Not now")


# ---------------------------------------------------------------- applied

@app.get("/applied")
def applied_page(request: Request, user=Depends(current_user)):
    jobs = store.user_jobs(user["id"], applied=True)
    counts = {st: sum((j["app_status"] or "Applied") == st for j in jobs) for st in store.APP_STATUSES}
    return render(request, "applied.html", user, jobs=jobs, statuses=store.APP_STATUSES, counts=counts)


@app.post("/applied/add")
def applied_add(request: Request, company: str = Form(...), title: str = Form(...), url: str = Form(""),
                applied_on: str = Form(""), status: str = Form("Applied"), notes: str = Form(""),
                user=Depends(current_user)):
    store.add_manual_application(user["id"], company.strip(), title.strip(), url.strip(), applied_on or None,
                                 status, notes.strip())
    analytics.event(request, "application_added", user["id"])
    flash(request, f"Added {title} at {company}.")
    if status == "Interviewing":
        _offer_practice(request, user, company.strip())
    return back("/applied")


@app.post("/applied/{job_id}")
def applied_update(job_id: int, request: Request, status: str = Form(...), notes: str = Form(""),
                   applied_on: str = Form(""), user=Depends(current_user)):
    before = store.user_job(user["id"], job_id)
    store.update_application(user["id"], job_id, status, notes.strip(), applied_on or None)
    flash(request, "Application updated.")
    if before and status == "Interviewing" and before["app_status"] != "Interviewing":
        _offer_practice(request, user, before["company"], job_id)
    return back("/applied")


@app.post("/applied/{job_id}/delete")
def applied_delete(job_id: int, request: Request, user=Depends(current_user)):
    store.delete_job(user["id"], job_id)
    flash(request, "Removed.")
    return back("/applied")


# ---------------------------------------------------------------- companies

def _verify_in_background(cid: int, uid: int) -> None:
    company, user = store.get_company(cid), store.get_user(uid)
    s = store.user_settings(user)
    try:
        r = verify_company(company["name"], company["input_url"], s["roles"], s["exclude_title_keywords"],
                           region=company["region"] or "india", allow_browser=bool(user["is_admin"]))
    except Exception as e:
        log.exception("verification crashed")
        r = None
        msg = f"Verification error: {e}"
    if r and r.needs_confirmation:
        store.update_company(cid, status="needs_confirmation", options=r.options, message=r.message,
                             checked_at=store.now_iso())
        note = f"{company['name']}: please confirm which job board is correct on the Companies tab."
        store.notify(uid, note, "warn")
        email_user(user, f"Which {company['name']} is the right one?", note, eyebrow="Companies",
                   cta_label="Confirm on Companies", cta_path="/companies?ref=email")
        return
    if r and r.ok:
        extra = _matching_note(r.matching, company["region"])
        store.update_company(cid, status="active", ats=r.config["ats"], config=r.config,
                             message=r.message + extra, checked_at=store.now_iso(), options=None)
        note = f"{company['name']} verified and added. It will be included from the next search.{extra}"
        store.notify(uid, note, "ok")
    else:
        msg = r.message if r else msg
        store.update_company(cid, status="failed", message=msg, checked_at=store.now_iso())
        note = f"{company['name']} could NOT be added: {msg}"
        store.notify(uid, note, "error")
    ok = bool(r and r.ok)
    email_user(user, f"{company['name']} {'is now in your daily search' if ok else 'could not be added'}", note,
               eyebrow="Companies", cta_label="Open Companies" if ok else "Try another link",
               cta_path="/companies?ref=email")


def _matching_note(n: int | None, region: str | None) -> str:
    if n is None:
        return ""
    where = "in India or abroad with relocation" if region == "international" else "in India"
    return f" {n}{'+' if n == 20 else ''} current job(s) {where} match your roles."


@app.get("/companies")
def companies_page(request: Request, user=Depends(current_user)):
    companies = store.list_companies()
    checking = any(c["status"] == "checking" for c in companies)
    return render(request, "companies.html", user, companies=companies, checking=checking, describe=describe,
                  careers_url=careers_url)


@app.post("/companies/add")
def companies_add(request: Request, name: str = Form(...), url: str = Form(""), international: bool = Form(False),
                  user=Depends(current_user)):
    name, url = name.strip(), url.strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    existing = store.find_company_by_name(name)
    if existing and existing["status"] in ("active", "checking", "needs_confirmation"):
        flash(request, f"{name} is already in the list ({existing['status']}).", "error")
        return back("/companies")
    if existing:
        store.delete_company(existing["id"])  # replace a failed attempt
    cid = store.add_pending_company(name, url, user["id"], "international" if international else "india")
    threading.Thread(target=_verify_in_background, args=(cid, user["id"]), daemon=True).start()
    analytics.event(request, "company_added", user["id"], meta=name[:80])
    flash(request, f"Checking {name}'s careers site. You'll be notified here and by email; it joins the "
                   "search only once jobs can be pulled.")
    return back("/companies")


def _editable(company: dict | None, user: dict) -> dict:
    if not company:
        raise HTTPException(404)
    if not (user["is_admin"] or company["added_by"] == user["id"]):
        raise HTTPException(403, "Only the admin or the person who added this company can change it.")
    return company


@app.post("/companies/{cid}/confirm")
def companies_confirm(cid: int, request: Request, option: int = Form(...), user=Depends(current_user)):
    c = _editable(store.get_company(cid), user)
    if c["status"] != "needs_confirmation" or not 0 <= option < len(c["options"]):
        raise HTTPException(400)
    cfg = c["options"][option]["config"]
    s = store.user_settings(user)
    n = count_matching({**cfg, "region": c["region"]}, s["roles"], s["exclude_title_keywords"])
    extra = _matching_note(n, c["region"])
    store.update_company(cid, status="active", ats=cfg["ats"], config=cfg, options=None,
                         message=f"Confirmed: {describe(cfg)}.{extra}", checked_at=store.now_iso())
    store.notify(user["id"], f"{c['name']} added. It will be included from the next search.{extra}", "ok")
    return back("/companies")


@app.post("/companies/{cid}/retry")
def companies_retry(cid: int, request: Request, url: str = Form(""), user=Depends(current_user)):
    c = _editable(store.get_company(cid), user)
    url = url.strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    store.update_company(cid, status="checking", message="Checking the careers site...", options=None,
                         input_url=url or c["input_url"])
    threading.Thread(target=_verify_in_background, args=(cid, user["id"]), daemon=True).start()
    flash(request, f"Re-checking {c['name']}.")
    return back("/companies")


@app.post("/companies/{cid}/toggle")
def companies_toggle(cid: int, request: Request, user=Depends(current_user)):
    c = _editable(store.get_company(cid), user)
    store.update_company(cid, enabled=0 if c["enabled"] else 1)
    flash(request, f"{c['name']} {'paused' if c['enabled'] else 'resumed'}.")
    return back("/companies")


@app.post("/companies/{cid}/delete")
def companies_delete(cid: int, request: Request, user=Depends(current_user)):
    c = _editable(store.get_company(cid), user)
    store.delete_company(cid)
    flash(request, f"{c['name']} removed.")
    return back("/companies")


# ---------------------------------------------------------------- settings & account

@app.get("/settings")
def settings_page(request: Request, user=Depends(current_user)):
    return render(request, "settings.html", user, runs=store.recent_runs(user["id"]), role_options=ROLE_SUGGESTIONS)


@app.post("/settings")
def update_settings(
    request: Request,
    roles: str = Form(...), years_experience: float = Form(...), email_to: str = Form(""),
    candidate_name: str = Form(""), current_title: str = Form(""), experience_summary: str = Form(""),
    message_template: str = Form(...), max_age_days: int = Form(30), tolerance_months: int = Form(6),
    run_hour: int = Form(19), include_unknown_experience: bool = Form(False), daily_email: bool = Form(False),
    include_abroad: bool = Form(False), product_updates: bool = Form(False), user=Depends(current_user),
):
    clean = _clean_roles(roles)  # same rules as onboarding: every role is searched for, for everyone due that hour
    if not clean:
        flash(request, "Add at least one role you're looking for.", "error")
        return back("/settings")
    store.save_user_settings(user["id"], {
        "roles": clean,
        "years_experience": max(0.0, min(40.0, years_experience)), "email_to": email_to.strip(),
        "candidate_name": candidate_name.strip(), "current_title": current_title.strip(),
        "experience_summary": experience_summary.strip(), "message_template": message_template.strip(),
        "max_age_days": max(1, min(90, max_age_days)), "tolerance_months": max(0, min(24, tolerance_months)),
        "run_hour": max(0, min(23, run_hour)), "include_unknown_experience": include_unknown_experience,
        "daily_email": daily_email, "include_abroad": include_abroad, "product_updates": product_updates,
    })
    analytics.event(request, "settings_saved", user["id"])
    flash(request, "Settings saved.")
    return back("/settings")


@app.get("/account")
def account_page(request: Request, user=Depends(current_user)):
    return render(request, "account.html", user)


@app.post("/account")
def account_update(request: Request, name: str = Form(""), email: str = Form(...), password: str = Form(""),
                   user=Depends(current_user)):
    email = email.strip().lower()
    other = store.get_user_by_email(email)
    if not EMAIL_RE.match(email) or (other and other["id"] != user["id"]):
        flash(request, "That email is invalid or already used.", "error")
    elif email != user["email"] and not verify_password(password, user["password_hash"]):
        # The login email is where password resets go, so changing it is as sensitive as the password.
        flash(request, "Enter your current password to change your login email.", "error")
    else:
        store.update_user(user["id"], name=name.strip(), email=email)
        if email != user["email"] and mail_configured():
            store.save_user_settings(user["id"], {"email_verified": False})
            _send_verification(store.get_user(user["id"]))
            flash(request, f"Account updated. We sent a confirmation link to {email}; emails resume once you confirm.")
        else:
            flash(request, "Account updated.")
    return back("/account")


@app.post("/account/password")
def account_password(request: Request, current: str = Form(...), new: str = Form(...), confirm: str = Form(...),
                     user=Depends(current_user)):
    if not verify_password(current, user["password_hash"]):
        flash(request, "Current password is wrong.", "error")
    elif len(new) < 8 or new != confirm:
        flash(request, "New password must be 8+ characters and match the confirmation.", "error")
    else:
        store.update_user(user["id"], password_hash=hash_password(new))
        _start_session(request, store.get_user(user["id"]))  # other devices are signed out
        flash(request, "Password changed. You've been signed out everywhere else.")
    return back("/account")


@app.get("/account/export")
def account_export(user=Depends(current_user)):
    data = json.dumps(store.export_user(user["id"]), indent=2, default=str)
    return Response(data, media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="applypie-my-data.json"'})


@app.post("/account/delete")
def account_delete(request: Request, password: str = Form(...), user=Depends(current_user)):
    if not verify_password(password, user["password_hash"]):
        flash(request, "That password is wrong, so nothing was deleted.", "error")
        return back("/account")
    if user["is_admin"] and sum(u["is_admin"] for u in store.all_users()) == 1:
        flash(request, "You're the only admin. Make someone else an admin first.", "error")
        return back("/account")
    folder = REPORTS_DIR / f"u{user['id']}"
    for f in folder.glob("*"):
        f.unlink(missing_ok=True)
    store.delete_user(user["id"])
    request.session.clear()
    flash(request, "Your account and all its data have been deleted.")
    return back("/login")


@app.post("/account/testmail")
def account_testmail(request: Request, user=Depends(current_user)):
    to = store.user_settings(user).get("email_to") or user["email"]
    try:
        body_html, body_text = emails.notice(
            "Email is working", "This is a test from Apply Pie. Your daily shortlist will arrive at this address.",
            eyebrow="Test email", cta_label="Open your shortlist")
        send_report(to, "Test email: it works", body_html, None, body_text)
        flash(request, f"Test email sent to {to}.")
    except Exception as e:
        flash(request, f"Email failed: {type(e).__name__}: {e}. If SMTP is blocked here, set BREVO_API_KEY.", "error")
    return back("/account")


@app.post("/notifications/dismiss")
def notifications_dismiss(request: Request, user=Depends(current_user)):
    store.dismiss_notifications(user["id"])
    ref = urlparse(request.headers.get("referer") or "")
    same_site = ref.netloc == request.url.netloc and ref.path.startswith("/")
    return back(ref.path if same_site else "/jobs")


@app.post("/e", status_code=204)
def client_event(request: Request, kind: str = Form(...), meta: str = Form("")):
    """Small events from the browser. Same-site only. Product events need a login; landing-page
    events (CTA clicks, scroll depth…) are accepted from visitors too, within a daily cap."""
    uid = request.session.get("uid")
    origin = urlparse(request.headers.get("origin") or request.headers.get("referer") or "").netloc
    if origin != request.url.netloc:
        return None
    if uid and kind in analytics.CLIENT_EVENTS | analytics.ANON_EVENTS:
        analytics.event(request, kind, uid, meta=meta[:80] or None)
    elif kind in analytics.ANON_EVENTS:
        ua = request.headers.get("user-agent", "")
        visitor = analytics.visitor_id(analytics.client_ip(request), ua)
        if not analytics.is_bot(ua) and analytics.allow_anonymous(visitor):
            analytics.record(kind, visitor=visitor, device=analytics.device(ua), meta=meta[:80].strip().lower() or None)
    return None


# ---------------------------------------------------------------- admin

def admin_user(request: Request) -> dict:
    user = current_user(request)
    if not user["is_admin"]:
        raise HTTPException(403, "Admins only")
    return user


@app.get("/admin")
def admin_page(request: Request, days: int = 30, user=Depends(admin_user)):
    days = days if days in (7, 30, 90) else 30
    m = analytics.metrics(days)
    for u in m["users"]:
        u["searching"] = is_running_for(u["id"])
    news = []
    for a in announcements.load():
        todo, done = announcements.audience(a["id"])
        news.append({**a, "todo": len(todo), "done": done})
    return render(request, "admin.html", user, m=m, chart_data=analytics.chart_json(m), announcements=news,
                  waitlist=store.waitlist_summary(),
                  interviews=store.interview_stats(interview._since(days=days), interview._since(month=True)),
                  interview_live=interview.LLM.ready(), interview_kinds=interview.kinds(),
                  sending=announcements.is_sending())


def _announcement(aid: str) -> dict:
    a = announcements.get(aid)
    if not a:
        raise HTTPException(404)
    return a


@app.post("/admin/announcements/{aid}/preview")
def announcement_preview(aid: str, request: Request, user=Depends(admin_user)):
    a = _announcement(aid)
    try:
        announcements.preview(a, user)
        flash(request, f"Preview sent to {announcements.address(user)}.")
    except Exception as e:
        flash(request, f"Preview failed: {type(e).__name__}: {e}", "error")
    return back("/admin#announcements")


@app.post("/admin/announcements/{aid}/send")
def announcement_send(aid: str, request: Request, user=Depends(admin_user)):
    a = _announcement(aid)
    if announcements.is_sending():
        flash(request, "An announcement is already being sent. Refresh in a minute.", "error")
    else:
        threading.Thread(target=announcements.send, args=(a,), daemon=True).start()
        flash(request, f"Sending \"{a['subject']}\" to {len(announcements.audience(aid)[0])} users. Refresh to see progress.")
    return back("/admin#announcements")


@app.post("/admin/users/{uid}/admin")
def admin_toggle(uid: int, request: Request, make_admin: bool = Form(False), user=Depends(admin_user)):
    target = store.get_user(uid)
    if not target:
        raise HTTPException(404)
    if uid == user["id"] and not make_admin:
        flash(request, "You can't remove your own admin access.", "error")
    else:
        store.set_admin(uid, make_admin)
        flash(request, f"{target['email']} is {'now an admin' if make_admin else 'no longer an admin'}.")
    return back("/admin#users")


@app.get("/healthz")
def health():
    return {"ok": True, "env": APP_ENV, "version": APP_VERSION}
