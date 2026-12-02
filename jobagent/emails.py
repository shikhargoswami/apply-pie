"""Email content. Every email shares one layout (templates/email/base.html) that follows the website's
design: warm neutrals, one orange accent, pill buttons, job cards with the same tags as the site."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import fmt
from .config import APP_NAME, SITE_URL
from .models import Job
from .report import IST

# The website's light-theme colours (static/app.css), as plain hex for email apps.
C = {
    "bg": "#faf8f5", "card": "#ffffff", "soft": "#f3efe9", "line": "#e9e4dc",
    "ink": "#1c1917", "ink2": "#44403c", "muted": "#78716c", "faint": "#a8a29e",
    "brand": "#ea580c", "brand_soft": "#fff1e6",
    "ok": "#15803d", "ok_bg": "#e8f7ee", "warn": "#b45309", "warn_bg": "#fef5e2", "info": "#1d4ed8", "info_bg": "#eaf0fe",
    "font": "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif",
}
SHOWN = 10  # job cards in the email body; the attached sheet and the site have the rest

_env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates" / "email"),
                   autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)


def _common(subject: str, preheader: str) -> dict:
    return {"C": C, "site": SITE_URL, "app_name": APP_NAME, "subject": subject, "preheader": preheader,
            "today": datetime.now(IST).strftime("%a, %d %b")}


def _card(j: Job) -> dict:
    bg, fg = fmt.avatar_colors(j.company)
    return {"title": j.title, "company": j.company, "location": j.location, "url": j.url,
            "exp_text": "" if j.exp_text in ("", "Not stated") else j.exp_text, "relocation": j.relocation,
            "p": (j.priority or "P4")[:2], "posted": fmt.ago(j.posted_at) if j.posted_at else "",
            "av_bg": bg, "av_fg": fg}


def daily(jobs: list[Job], s: dict) -> tuple[str, str, str]:
    """(subject, html, text) for the daily shortlist; `jobs` may be empty (first email only)."""
    roles = s["roles"]
    fresh = sum((j.priority or "").startswith("P1") for j in jobs)
    abroad = sum(j.relocation for j in jobs)
    what = roles[0] if len(roles) == 1 else "matching"
    if jobs:
        noun = "job" if len(jobs) == 1 else "jobs"
        subject = f"{len(jobs)} new {what} {noun}" + (f" · {fresh} posted today" if fresh else "")
        top = ", ".join(f"{j.title} at {j.company}" for j in jobs[:2])
        preheader = f"{top}{' and more' if len(jobs) > 2 else ''}. Freshest first, referral messages ready."
    else:
        subject = "You're set up. No matches yet, and we're on it"
        preheader = "We'll email you only when new matching jobs appear."
    years = f"{float(s['years_experience']):g}"
    ctx = {**_common(subject, preheader), "jobs": jobs, "shown": [_card(j) for j in jobs[:SHOWN]],
           "fresh": fresh, "abroad": abroad, "roles": roles, "years": years, "hour": int(s["run_hour"])}
    return subject, _env.get_template("daily.html").render(ctx), _daily_text(ctx)


def _daily_text(ctx: dict) -> str:
    """Plain-text version for email apps that don't show HTML."""
    jobs, shown, roles, site = ctx["jobs"], ctx["shown"], ctx["roles"], SITE_URL
    if not jobs:
        lines = ["No matches yet, and we're on it.", "",
                 f"We checked every company's careers page for {', '.join(roles)} roles and nothing new matched today.",
                 "We'll email you only when there's something new. Want more matches? Add a related role in Settings:",
                 f"{site}/settings?ref=email"]
    else:
        head = f"{len(jobs)} new {'job' if len(jobs) == 1 else 'jobs'} for you"
        lines = [head + (f", {ctx['fresh']} posted today" if ctx["fresh"] else ""),
                 f"{' · '.join(roles)} · {ctx['years']} yrs experience (±6 months)", "",
                 f"Open your shortlist: {site}/jobs?ref=email", ""]
        for j in shown:
            facts = [f"{j['company']}, {j['location']}" if j["location"] else j["company"]]
            facts += ["relocation offered"] * bool(j["relocation"]) + [j["exp_text"]] * bool(j["exp_text"])
            facts += [f"posted {j['posted']}"] * bool(j["posted"])
            lines += [f"- {j['title']} | {' | '.join(facts)}", f"  {j['url']}"]
        if len(jobs) > len(shown):
            lines += ["", f"+ {len(jobs) - len(shown)} more in your shortlist and the attached sheet."]
        lines += ["", "Every job has a LinkedIn referral message ready: on your shortlist or in the attached sheet."]
    lines += ["", "--", f"Settings: {site}/settings?ref=email  ·  Privacy: {site}/privacy"]
    return "\n".join(lines) + "\n"


def notice(title: str, message: str, *, eyebrow: str = APP_NAME, cta_label: str = "",
           cta_path: str = "/jobs?ref=email", cta_url: str = "") -> tuple[str, str]:
    """(html, text) for a one-off message: company added, password reset, test email, etc."""
    url = cta_url or f"{SITE_URL}{cta_path}"
    ctx = {**_common(title, message[:120]), "title": title, "message": message, "eyebrow": eyebrow,
           "cta_label": cta_label, "cta_url": url}
    text = f"{title}\n\n{message}\n" + (f"\n{cta_label}: {url}\n" if cta_label else "")
    return _env.get_template("notice.html").render(ctx), text


def announcement(a: dict) -> tuple[str, str]:
    """(html, text) for a new-feature email (config/announcements.yaml)."""
    url = f"{SITE_URL}{a.get('cta_path') or '/jobs?ref=announcement'}"
    html = _env.get_template("announcement.html").render({**_common(a["subject"], a["what"][:120]), "a": a, "cta_url": url})
    steps = "".join(f"{i}. {s}\n" for i, s in enumerate(a.get("how") or [], 1))
    text = (f"{a['title']}\n\n{a['what']}\n" + (f"\nHow to use it:\n{steps}" if steps else "")
            + (f"\nWhy it helps: {a['why']}\n" if a.get("why") else "")
            + (f"\n{a['cta_label']}: {url}\n" if a.get("cta_label") else "")
            + f"\nTurn off new-feature emails: {SITE_URL}/settings#updates\n")
    return html, text
