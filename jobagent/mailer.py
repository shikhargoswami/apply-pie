"""Email sender: Gmail/SMTP (App Password), or Brevo's HTTPS API where SMTP ports are blocked."""
from __future__ import annotations

import base64
import html
import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from .config import APP_ENV, APP_NAME, SITE_URL
from .models import Job, SourceResult


def mail_configured() -> bool:
    return bool(os.environ.get("BREVO_API_KEY")
                or (os.environ.get("SMTP_USER") and os.environ.get("SMTP_PASSWORD")))


def build_body(jobs: list[Job], results: list[SourceResult], roles: list[str], years) -> str:
    failed = [r for r in results if r.error]
    top = jobs[:15]
    rows = "".join(
        f"<tr><td>{html.escape(j.priority)}</td><td><a href='{html.escape(j.url)}'>{html.escape(j.title)}</a></td>"
        f"<td>{html.escape(j.company)}{' &#9992; ' + html.escape(j.location) + ' (relocation)' if j.relocation else ''}</td>"
        f"<td>{html.escape(j.exp_text)}</td>"
        f"<td>{j.posted_at.strftime('%d %b') if j.posted_at else '-'}</td></tr>"
        for j in top
    )
    table = (f"<table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;font-size:13px'>"
             f"<tr style='background:#1F4E78;color:#fff'><th>Priority</th><th>Role</th><th>Company</th>"
             f"<th>Experience</th><th>Posted</th></tr>{rows}</table>") if top else ""
    fail_html = ""
    if failed:
        items = "".join(f"<li>{html.escape(r.company)}: {html.escape(r.error[:150])}</li>" for r in failed)
        fail_html = f"<p style='color:#a33'><b>Sources that could not be checked today ({len(failed)}):</b></p><ul>{items}</ul>"
    button = (f"<p style='margin:20px 0'><a href='{SITE_URL}/jobs?ref=email' style='background:#ea580c;color:#fff;"
              "padding:11px 20px;border-radius:999px;text-decoration:none;font-weight:600'>Open your shortlist</a></p>")
    return (
        f"<p>Looking for: <b>{html.escape(', '.join(roles))}</b> &middot; {years:g} yrs experience (±6 months)</p>"
        + (f"<p><b>{len(jobs)}</b> new job(s) for you today from {len(results)} companies' careers pages, freshest first. "
           "The attached sheet has every job with a LinkedIn referral message ready to send.</p>"
           if jobs else "<p>No new matching jobs today. We'll keep checking every day.</p>")
        + button
        + (f"<p>Top {len(top)}:</p>{table}" if top else "")
        + fail_html
        + f"<p style='color:#78716c;font-size:12px;margin-top:24px'>Change roles, experience or the time this arrives in "
          f"<a href='{SITE_URL}/settings?ref=email'>Settings</a>. You can turn off the daily email there any time.</p>"
    )


def _send_brevo(to: str, subject: str, body_html: str, attachment: Path | None) -> None:
    import httpx

    sender = os.environ.get("EMAIL_FROM") or os.environ["SMTP_USER"]
    payload = {"sender": {"email": sender, "name": APP_NAME}, "to": [{"email": to}],
               "subject": subject, "htmlContent": body_html}
    if attachment:
        payload["attachment"] = [{"name": attachment.name,
                                  "content": base64.b64encode(attachment.read_bytes()).decode()}]
    r = httpx.post("https://api.brevo.com/v3/smtp/email", json=payload, timeout=60,
                   headers={"api-key": os.environ["BREVO_API_KEY"], "accept": "application/json"})
    r.raise_for_status()


def send_report(to: str, subject: str, body_html: str, attachment: Path | None) -> None:
    if APP_ENV != "prod":
        subject = f"[{APP_ENV.upper()}] {subject}"
    if os.environ.get("BREVO_API_KEY"):
        return _send_brevo(to, subject, body_html, attachment)
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "587"))
    user, password = os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"]

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((APP_NAME, os.environ.get("EMAIL_FROM", user)))
    msg["To"] = to
    msg.set_content("Your daily job report is attached. View this email in HTML for the summary.")
    msg.add_alternative(body_html, subtype="html")
    if attachment:
        msg.add_attachment(attachment.read_bytes(), maintype="application",
                           subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           filename=attachment.name)
    with smtplib.SMTP(host, port, timeout=60) as s:
        s.starttls()
        s.login(user, password)
        s.send_message(msg)
