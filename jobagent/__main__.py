"""CLI.

  python -m jobagent run                 # full run for every user + email (marks emailed jobs as seen)
  python -m jobagent run --no-email      # dry run: build the Excel only, nothing marked as seen
  python -m jobagent run --user me@x.com --only Adobe Meesho
  python -m jobagent check               # test every active company source, print match counts
  python -m jobagent testmail            # send a test email to check SMTP settings
  python -m jobagent cleanup             # delete old reports/history and compact the database
  python -m jobagent admin me@x.com      # give an account admin access (--revoke to remove it)
  python -m jobagent serve               # website + daily scheduler
"""
from __future__ import annotations

import argparse
import logging
import os

from . import config  # noqa: F401  (loads .env before anything reads env vars)


def main() -> None:
    p = argparse.ArgumentParser(prog="jobagent")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--no-email", action="store_true")
    r.add_argument("--mark-seen", action="store_true", help="mark jobs as seen even without emailing")
    r.add_argument("--only", nargs="*", help="company names to run")
    r.add_argument("--user", help="only run for this account email")
    c = sub.add_parser("check")
    c.add_argument("--only", nargs="*")
    t = sub.add_parser("testmail", help="send a test email to check SMTP settings")
    t.add_argument("--to", default=os.environ.get("EMAIL_TO") or os.environ.get("SMTP_USER"))
    sub.add_parser("cleanup", help="delete old reports and history, compact the database")
    ad = sub.add_parser("admin", help="give (or --revoke) admin access for an account")
    ad.add_argument("email")
    ad.add_argument("--revoke", action="store_true")
    sv = sub.add_parser("serve")
    sv.add_argument("--host", default="0.0.0.0")
    sv.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8000)))
    args = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    from . import store
    store.init_db()

    if args.cmd == "testmail":
        from .mailer import send_report

        from .emails import notice

        body_html, body_text = notice("Email is working", "This is a test from the command line. "
                                      "Daily shortlists will arrive at this address.", eyebrow="Test email")
        send_report(args.to, "Test email: it works", body_html, None, body_text)
        print(f"Test email sent to {args.to}")
    elif args.cmd == "run":
        from .pipeline import run

        ids = None
        if args.user:
            u = store.get_user_by_email(args.user.lower())
            if not u:
                raise SystemExit(f"No account {args.user}")
            ids = [u["id"]]
        print(run(user_ids=ids, send_email=not args.no_email, mark_seen=args.mark_seen or None, only=args.only))
    elif args.cmd == "admin":
        u = store.get_user_by_email(args.email.strip().lower())
        if not u:
            raise SystemExit(f"No account for {args.email}")
        store.set_admin(u["id"], not args.revoke)
        print(f"{u['email']}: admin {'removed' if args.revoke else 'granted'}")
    elif args.cmd == "cleanup":
        from .housekeeping import cleanup

        print(cleanup())
    elif args.cmd == "check":
        from .config import DEFAULTS, POPULAR_ROLES
        from .http import Http
        from .matching import build_title_matcher
        from .pipeline import fetch_all
        from .sources import Ctx

        roles = sorted({r for u in store.all_users() for r in store.user_settings(u)["roles"]}) or POPULAR_ROLES[:3]
        companies = store.pipeline_companies()
        if args.only:
            companies = [x for x in companies if x["name"].lower() in {o.lower() for o in args.only}]
        ctx = Ctx(roles, build_title_matcher(roles, DEFAULTS["exclude_title_keywords"]), Http(), DEFAULTS["max_age_days"])
        results = fetch_all(companies, ctx)
        print(f"\n{'Company':18} {'Platform':16} {'India':>6} {'Abroad+reloc':>13}  Status")
        for res in results:
            abroad = sum(j.relocation for j in res.jobs)
            print(f"{res.company:18} {res.ats:16} {len(res.jobs) - abroad:>6} {abroad:>13}  {res.error or 'OK'}")
    else:
        import uvicorn
        uvicorn.run("jobagent.web:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
