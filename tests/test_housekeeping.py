import gzip
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jobagent.pipeline as pipeline
from conftest import signup
from jobagent import housekeeping
from jobagent.models import Job, SourceResult

ROOT = Path(__file__).resolve().parent.parent


def _results():
    now = datetime.now(timezone.utc)
    return [SourceResult("Acme", "greenhouse", [
        Job("Acme", "Product Manager", "https://a/1", "Pune", now, "2-4 years of experience", ext_id="1")])]


def _user(db, email="a@example.com", **settings):
    from jobagent.auth import hash_password
    uid = db.create_user(email, hash_password("secret123"), "A")
    if settings:
        db.save_user_settings(uid, settings)
    return db.get_user(uid)


def test_emailed_report_is_deleted_and_preview_kept(db, monkeypatch):
    sent = []
    monkeypatch.setattr(pipeline, "mail_configured", lambda: True)
    monkeypatch.setattr(pipeline, "send_report", lambda to, subj, body, path, text="": sent.append((to, path.exists())))
    user = _user(db, roles=["Product Manager"], onboarded=True)

    emailed = pipeline.deliver(user, _results(), send_email=True, mark_seen=None)
    assert sent == [("a@example.com", True)]          # attachment existed when sent
    assert emailed["report"] is None
    assert db.recent_runs(user["id"])[0]["report"] is None
    assert not list(housekeeping.REPORTS_DIR.glob(f"u{user['id']}/*.xlsx"))

    preview = pipeline.deliver({**user}, [SourceResult("Acme", "greenhouse", [])], send_email=False, mark_seen=None)
    assert preview["report"] and Path(preview["report"]).exists()


def test_blank_recipient_falls_back_to_login_email(db, monkeypatch):
    sent = []
    monkeypatch.setattr(pipeline, "mail_configured", lambda: True)
    monkeypatch.setattr(pipeline, "send_report", lambda to, *a: sent.append(to))
    user = _user(db, "b@example.com", email_to="", roles=["Product Manager"])
    pipeline.deliver(user, _results(), send_email=True, mark_seen=None)
    assert sent == ["b@example.com"]


def test_cleanup_prunes_old_files_and_rows_but_keeps_job_history(db):
    user = _user(db)
    folder = housekeeping.REPORTS_DIR / f"u{user['id']}"
    folder.mkdir(parents=True, exist_ok=True)
    old, new = folder / "old.xlsx", folder / "new.xlsx"
    old.write_bytes(b"x"), new.write_bytes(b"x")
    os.utime(old, (time.time() - 8 * 86400,) * 2)

    db.mark_sent(user["id"], _results()[0].jobs, emailed=True)
    long_ago = (datetime.now(timezone.utc) - timedelta(days=200)).isoformat(timespec="seconds")
    with db.connect() as con:
        con.execute("INSERT INTO runs (started_at, status, user_id) VALUES (?, 'ok', ?)", (long_ago, user["id"]))
        con.execute("INSERT INTO notifications (user_id, created_at, level, message, read) VALUES (?, ?, 'ok', 'x', 1)",
                    (user["id"], long_ago))
    db.start_run(user["id"])
    db.notify(user["id"], "recent")

    summary = housekeeping.cleanup()
    assert summary["reports_deleted"] == 1 and not old.exists() and new.exists()
    assert summary["runs_deleted"] == 1 and len(db.recent_runs(user["id"])) == 1
    assert summary["notifications_deleted"] == 1 and len(db.unread_notifications(user["id"])) == 1
    assert len(db.seen_keys(user["id"])) == 1            # "never send twice" history is untouched


def test_missing_report_explains_instead_of_404(client):
    signup(client)
    r = client.get("/reports/applypie_2026-01-01_1900.xlsx")
    assert r.url.path == "/settings" and "inbox" in r.text


def test_backup_is_compressed_restorable_and_capped(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    with sqlite3.connect(data / "jobagent.db") as con:
        con.execute("CREATE TABLE t (x)")
        con.execute("INSERT INTO t VALUES (42)")
    backups = data / "backups"
    backups.mkdir()
    for i in range(12):  # older backups, some from before compression
        f = backups / f"jobagent-2026010{i % 10}-00000{i}-old.db{'.gz' if i % 2 else ''}"
        f.write_bytes(b"old")
        os.utime(f, (time.time() - 1000 + i,) * 2)
    script = (ROOT / "deploy" / "backup_db.py").read_text()
    subprocess.run([sys.executable, "-", str(data), "test"], input=script, text=True, check=True, capture_output=True)
    files = sorted(backups.iterdir())
    assert len(files) == 10
    newest = max(files, key=lambda p: p.stat().st_mtime)
    restored = tmp_path / "restored.db"
    restored.write_bytes(gzip.decompress(newest.read_bytes()))
    with sqlite3.connect(restored) as con:
        assert con.execute("SELECT x FROM t").fetchone() == (42,)


def test_saved_job_details_are_kept_a_month(db):
    from datetime import datetime, timedelta, timezone
    details = db.JobDetails()
    details.put("https://x/job/1", {"title": "PM"})
    assert details.get("https://x/job/1") == {"title": "PM"} and details.get("https://x/job/2") is None
    old = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat(timespec="seconds")
    with db.connect() as con:
        con.execute("UPDATE job_details SET fetched_at=?", (old,))
    db.prune(90, 30, 90)
    assert details.get("https://x/job/1") is None

