"""Keeps the data folder small. Runs daily from the web server and via `python -m jobagent cleanup`.

- Excel reports are deleted as soon as they are emailed (the inbox keeps the copy, see pipeline.deliver);
  reports that were never emailed (previews, failed emails) are deleted after REPORT_DAYS.
- Search history, read notifications and analytics events are trimmed (per-request timing rows after
  REQUEST_LOG_DAYS, everything else after EVENT_DAYS), then the database is compacted.
The emailed-job history (user_jobs) is never trimmed: it is what stops a job being sent twice.
"""
from __future__ import annotations

import logging
import time

from . import store
from .config import REPORTS_DIR

log = logging.getLogger(__name__)

REPORT_DAYS = 7
INTERVIEW_DAYS = 90  # practice interview transcripts and reports (Privacy page)
RUN_HISTORY_DAYS = 90
READ_NOTIFICATION_DAYS = 30
UNREAD_NOTIFICATION_DAYS = 90
REQUEST_LOG_DAYS = 30
EVENT_DAYS = 365


def delete_old_reports(days: int = REPORT_DAYS) -> int:
    cutoff = time.time() - days * 86400
    removed = 0
    for f in REPORTS_DIR.glob("u*/*.xlsx"):
        if f.stat().st_mtime < cutoff:
            f.unlink(missing_ok=True)
            removed += 1
    return removed


def cleanup() -> dict:
    before = store.db_size()
    summary = {
        "reports_deleted": delete_old_reports(),
        "interviews_deleted": store.prune_interviews(INTERVIEW_DAYS),
        **store.prune(RUN_HISTORY_DAYS, READ_NOTIFICATION_DAYS, UNREAD_NOTIFICATION_DAYS,
                      REQUEST_LOG_DAYS, EVENT_DAYS),
    }
    store.vacuum()
    summary["db_kb_before"], summary["db_kb_after"] = before // 1024, store.db_size() // 1024
    log.info("housekeeping: %s", summary)
    return summary


def safe_cleanup() -> None:
    try:
        cleanup()
    except Exception:
        log.exception("housekeeping failed")
