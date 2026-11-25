"""Email sender: Gmail/SMTP (App Password), or Brevo's HTTPS API where SMTP ports are blocked."""
from __future__ import annotations

import base64
import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from .config import APP_ENV, APP_NAME, SITE_URL


def mail_configured() -> bool:
    return bool(os.environ.get("BREVO_API_KEY")
                or (os.environ.get("SMTP_USER") and os.environ.get("SMTP_PASSWORD")))


def _send_brevo(to: str, subject: str, body_html: str, attachment: Path | None, body_text: str) -> None:
    import httpx

    sender = os.environ.get("EMAIL_FROM") or os.environ["SMTP_USER"]
    payload = {"sender": {"email": sender, "name": APP_NAME}, "to": [{"email": to}],
               "subject": subject, "htmlContent": body_html, "textContent": body_text}
    if attachment:
        payload["attachment"] = [{"name": attachment.name,
                                  "content": base64.b64encode(attachment.read_bytes()).decode()}]
    r = httpx.post("https://api.brevo.com/v3/smtp/email", json=payload, timeout=60,
                   headers={"api-key": os.environ["BREVO_API_KEY"], "accept": "application/json"})
    r.raise_for_status()


def send_report(to: str, subject: str, body_html: str, attachment: Path | None, body_text: str = "") -> None:
    """Send an email with an HTML body, a plain-text alternative and an optional Excel attachment."""
    body_text = body_text or "Open this email in an app that shows HTML, or visit " + SITE_URL
    if APP_ENV != "prod":
        subject = f"[{APP_ENV.upper()}] {subject}"
    if os.environ.get("BREVO_API_KEY"):
        return _send_brevo(to, subject, body_html, attachment, body_text)
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "587"))
    user, password = os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"]

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((APP_NAME, os.environ.get("EMAIL_FROM", user)))
    msg["To"] = to
    msg.set_content(body_text)
    msg.add_alternative(body_html, subtype="html")
    if attachment:
        msg.add_attachment(attachment.read_bytes(), maintype="application",
                           subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           filename=attachment.name)
    with smtplib.SMTP(host, port, timeout=60) as s:
        s.starttls()
        s.login(user, password)
        s.send_message(msg)
