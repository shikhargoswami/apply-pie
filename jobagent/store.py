"""SQLite store: users, the jobs each user has been sent / applied to, companies, runs, notifications."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from .config import DATA_DIR, DEFAULTS, SETTINGS_FILE, load_seed_companies
from .models import Job

DB_PATH = DATA_DIR / "jobagent.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, name TEXT,
    is_admin INTEGER DEFAULT 0, settings TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS user_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL, key TEXT NOT NULL,
    company TEXT, title TEXT, url TEXT, location TEXT,
    posted_at TEXT, experience TEXT, priority TEXT,
    first_seen TEXT, emailed_at TEXT,
    applied_at TEXT, app_status TEXT, notes TEXT, source TEXT DEFAULT 'agent',
    relocation INTEGER DEFAULT 0,
    UNIQUE (user_id, key)
);
CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, ats TEXT, config TEXT,
    status TEXT NOT NULL,          -- active | checking | needs_confirmation | failed
    enabled INTEGER DEFAULT 1, origin TEXT, added_by INTEGER, input_url TEXT,
    created_at TEXT, checked_at TEXT, message TEXT, options TEXT,
    last_found INTEGER, last_error TEXT,
    region TEXT DEFAULT 'india'    -- india | international (jobs abroad kept only with relocation)
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT, finished_at TEXT, status TEXT,
    new_jobs INTEGER, report TEXT, sources TEXT, message TEXT, user_id INTEGER
);
-- Analytics: page views, requests (latency) and product events. See analytics.py.
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL, kind TEXT NOT NULL,   -- view | req | signup | login | applied | copy_referral | ...
    user_id INTEGER, visitor TEXT,          -- visitor = daily-rotating hash, never a raw IP
    path TEXT, ref TEXT, device TEXT, status INTEGER, ms INTEGER, meta TEXT
);
CREATE INDEX IF NOT EXISTS events_kind_ts ON events (kind, ts);
CREATE INDEX IF NOT EXISTS events_user_ts ON events (user_id, ts);
-- Built-in companies already added once, so a later release adds new ones without
-- bringing back built-ins an admin removed.
CREATE TABLE IF NOT EXISTS seeded_companies (name TEXT PRIMARY KEY);
-- Job detail pages already downloaded (Workday), so later searches don't ask the site again.
CREATE TABLE IF NOT EXISTS job_details (url TEXT PRIMARY KEY, data TEXT NOT NULL, fetched_at TEXT NOT NULL);
-- Interest in features that don't exist yet ("Get Pro", "Request a referral"): who to tell when they launch.
CREATE TABLE IF NOT EXISTS waitlist (
    user_id INTEGER NOT NULL, feature TEXT NOT NULL, company TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, feature, company)
);
-- Which user got which new-feature email (config/announcements.yaml), so nobody gets one twice.
CREATE TABLE IF NOT EXISTS announcement_sends (
    announcement_id TEXT NOT NULL, user_id INTEGER NOT NULL, sent_at TEXT,
    PRIMARY KEY (announcement_id, user_id)
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER, created_at TEXT, level TEXT, message TEXT, read INTEGER DEFAULT 0
);
-- Practice interviews (jobagent/interview.py). setup: what the interview is about (fixed for the whole
-- interview); state: where it is (phase, question, follow-ups); report: the scored feedback.
CREATE TABLE IF NOT EXISTS interviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL, minutes INTEGER NOT NULL,
    job_id INTEGER, company TEXT NOT NULL, role TEXT NOT NULL, setup TEXT NOT NULL, state TEXT NOT NULL,
    status TEXT NOT NULL, report TEXT, rating INTEGER, model TEXT NOT NULL, prompt_version TEXT NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0, cache_read_tokens INTEGER NOT NULL DEFAULT 0,
    cache_write_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL NOT NULL DEFAULT 0, started_at TEXT NOT NULL, updated_at TEXT NOT NULL, ended_at TEXT
);
CREATE INDEX IF NOT EXISTS interviews_by_user ON interviews (user_id, started_at);
-- role: interviewer / candidate / note (the stage note the interviewer saw before that turn)
CREATE TABLE IF NOT EXISTS interview_turns (
    interview_id INTEGER NOT NULL, idx INTEGER NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL,
    created_at TEXT NOT NULL, PRIMARY KEY (interview_id, idx)
);
"""

APP_STATUSES = ["Applied", "Referral requested", "Interviewing", "Offer", "Rejected", "Withdrawn"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _add_column(con, table: str, column: str, decl: str) -> None:
    if column not in {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")


def init_db() -> None:
    with connect() as con:
        con.executescript(SCHEMA)
        _add_column(con, "runs", "user_id", "INTEGER")  # databases created before accounts existed
        _add_column(con, "user_jobs", "relocation", "INTEGER DEFAULT 0")
        _add_column(con, "companies", "region", "TEXT DEFAULT 'india'")
        _add_column(con, "user_jobs", "description", "TEXT")  # trimmed, for practice interviews
        _add_column(con, "interviews", "tts_chars", "INTEGER DEFAULT 0")  # characters sent to Google's voice
        seeds = load_seed_companies()
        if not con.execute("SELECT 1 FROM seeded_companies LIMIT 1").fetchone():
            # First start on this schema: everything already in the table counts as seeded.
            con.executemany("INSERT OR IGNORE INTO seeded_companies VALUES (?)",
                            [(r["name"],) for r in con.execute("SELECT name FROM companies WHERE origin='builtin'")])
        done = {r["name"] for r in con.execute("SELECT name FROM seeded_companies")}
        taken = {r["name"].lower() for r in con.execute("SELECT name FROM companies")}
        new = [c for c in seeds if c["name"] not in done and c["name"].lower() not in taken]
        ts = now_iso()
        con.executemany(
            "INSERT INTO companies (name, ats, config, status, origin, created_at, checked_at, message, region) "
            "VALUES (?,?,?, 'active', 'builtin', ?, ?, 'Built-in source', ?)",
            [(c["name"], c["ats"], json.dumps(c), ts, ts, c.get("region", "india")) for c in new])
        con.executemany("INSERT OR IGNORE INTO seeded_companies VALUES (?)", [(c["name"],) for c in seeds])


def _row(r) -> dict | None:
    return dict(r) if r else None


# ---------------------------------------------------------------- users

def user_count() -> int:
    with connect() as con:
        return con.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def create_user(email: str, password_hash: str, name: str) -> int:
    with connect() as con:
        first = con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        settings = dict(DEFAULTS)
        if first and SETTINGS_FILE.exists():  # carry over pre-accounts settings
            settings.update(json.loads(SETTINGS_FILE.read_text()))
        settings["email_to"] = settings.get("email_to") or email
        settings["onboarded"] = bool(first and SETTINGS_FILE.exists())  # everyone else picks their roles first
        if name and not settings.get("candidate_name"):
            settings["candidate_name"] = name
        uid = con.execute(
            "INSERT INTO users (email, password_hash, name, is_admin, settings, created_at) VALUES (?,?,?,?,?,?)",
            (email, password_hash, name, int(first), json.dumps(settings), now_iso())).lastrowid
        if first:
            _adopt_legacy_history(con, uid)
        return uid


def _adopt_legacy_history(con, uid: int) -> None:
    """Jobs sent before accounts existed belong to the first account."""
    if con.execute("SELECT name FROM sqlite_master WHERE name='seen_jobs'").fetchone():
        con.execute(
            "INSERT OR IGNORE INTO user_jobs (user_id, key, company, title, url, location, posted_at, experience, "
            "priority, first_seen, emailed_at) SELECT ?, key, company, title, url, location, posted_at, experience, "
            "priority, first_seen, emailed_at FROM seen_jobs", (uid,))
        con.execute("DROP TABLE seen_jobs")
    con.execute("UPDATE runs SET user_id=? WHERE user_id IS NULL", (uid,))


def get_user(uid: int) -> dict | None:
    with connect() as con:
        return _row(con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())


def get_user_by_email(email: str) -> dict | None:
    with connect() as con:
        return _row(con.execute("SELECT * FROM users WHERE email=?", (email.lower(),)).fetchone())


def export_user(uid: int) -> dict:
    """Everything stored about one user, for "Download my data"."""
    with connect() as con:
        user = dict(con.execute("SELECT id, email, name, is_admin, settings, created_at FROM users WHERE id=?",
                                (uid,)).fetchone())
        user["settings"] = json.loads(user["settings"] or "{}")
        tables = {
            "jobs_and_applications": "SELECT company, title, url, location, posted_at, experience, priority, "
                                     "relocation, first_seen, emailed_at, applied_at, app_status, notes, source "
                                     "FROM user_jobs WHERE user_id=?",
            "searches": "SELECT started_at, finished_at, status, new_jobs, message FROM runs WHERE user_id=?",
            "notifications": "SELECT created_at, level, message, read FROM notifications WHERE user_id=?",
            "activity": "SELECT ts, kind, path, device, meta FROM events WHERE user_id=?",
            "companies_added": "SELECT name, input_url, status, created_at FROM companies WHERE added_by=?",
            "waitlists": "SELECT feature, company, created_at FROM waitlist WHERE user_id=?",
            "practice_interviews": "SELECT id, started_at, ended_at, kind, minutes, company, role, status, report, rating "
                                   "FROM interviews WHERE user_id=?",
            "practice_interview_turns": "SELECT t.interview_id, t.idx, t.role, t.content, t.created_at FROM interview_turns t "
                                        "JOIN interviews i ON i.id = t.interview_id WHERE i.user_id=? AND t.role != 'note'",
        }
        out = {"account": user, **{k: [dict(r) for r in con.execute(sql, (uid,))] for k, sql in tables.items()}}
    out["exported_at"] = now_iso()
    return out


def delete_user(uid: int) -> None:
    """Erase an account and everything tied to it. Companies the user added stay in the shared list,
    but no longer point to them."""
    with connect() as con:
        for sql in ("DELETE FROM user_jobs WHERE user_id=?", "DELETE FROM runs WHERE user_id=?",
                    "DELETE FROM notifications WHERE user_id=?", "DELETE FROM events WHERE user_id=?",
                    "DELETE FROM announcement_sends WHERE user_id=?", "DELETE FROM waitlist WHERE user_id=?",
                    "DELETE FROM interview_turns WHERE interview_id IN (SELECT id FROM interviews WHERE user_id=?)",
                    "DELETE FROM interviews WHERE user_id=?",
                    "UPDATE companies SET added_by=NULL WHERE added_by=?", "DELETE FROM users WHERE id=?"):
            con.execute(sql, (uid,))


WAITLIST_FEATURES = ("pro", "referral", "interview")  # interview: practice interviews (docs/ai-mock-interview.md)


def join_waitlist(uid: int, feature: str, company: str = "") -> bool:
    """True if this is a new sign-up for that feature (and company, for referrals)."""
    with connect() as con:
        return con.execute("INSERT OR IGNORE INTO waitlist (user_id, feature, company, created_at) VALUES (?,?,?,?)",
                           (uid, feature, company, now_iso())).rowcount == 1


def user_waitlist(uid: int) -> set[tuple[str, str]]:
    with connect() as con:
        return {(r["feature"], r["company"]) for r in con.execute(
            "SELECT feature, company FROM waitlist WHERE user_id=?", (uid,))}


def waitlist_summary() -> dict:
    """For the admin dashboard: people per feature, and the companies people want referrals at."""
    with connect() as con:
        people = {r[0]: r[1] for r in con.execute(
            "SELECT feature, COUNT(DISTINCT user_id) FROM waitlist GROUP BY feature")}
        companies = [{"name": r[0], "value": r[1]} for r in con.execute(
            "SELECT company, COUNT(*) c FROM waitlist WHERE feature='referral' GROUP BY company ORDER BY c DESC LIMIT 10")]
        requests = con.execute("SELECT COUNT(*) FROM waitlist WHERE feature='referral'").fetchone()[0]
        practice = [{"name": r[0], "value": r[1]} for r in con.execute(
            "SELECT company, COUNT(*) c FROM waitlist WHERE feature='interview' AND company != '' "
            "GROUP BY company ORDER BY c DESC LIMIT 10")]
    return {"pro": people.get("pro", 0), "referral": people.get("referral", 0), "referral_requests": requests,
            "companies": companies, "interview": people.get("interview", 0), "interview_companies": practice}


def set_admin(uid: int, is_admin: bool) -> None:
    with connect() as con:
        con.execute("UPDATE users SET is_admin=? WHERE id=?", (int(is_admin), uid))


def all_users() -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM users ORDER BY id")]


def update_user(uid: int, **fields) -> None:
    if not fields:
        return
    with connect() as con:
        con.execute(f"UPDATE users SET {', '.join(f'{k}=?' for k in fields)} WHERE id=?", (*fields.values(), uid))


def user_settings(user: dict) -> dict:
    s = dict(DEFAULTS)
    s.update(json.loads(user.get("settings") or "{}"))
    return s


def save_user_settings(uid: int, updates: dict) -> dict:
    s = user_settings(get_user(uid))
    s.update(updates)
    update_user(uid, settings=json.dumps(s))
    return s


# ---------------------------------------------------------------- jobs per user

def seen_keys(uid: int) -> set[str]:
    with connect() as con:
        return {r["key"] for r in con.execute("SELECT key FROM user_jobs WHERE user_id=?", (uid,))}


JOB_TEXT_CHARS = 3000  # enough for a practice interview; kept 30 days unless the job is applied to (prune)


def mark_sent(uid: int, jobs: list[Job], emailed: bool) -> None:
    ts = now_iso()
    with connect() as con:
        con.executemany(
            "INSERT OR IGNORE INTO user_jobs (user_id, key, company, title, url, location, posted_at, experience, "
            "priority, first_seen, emailed_at, relocation, description) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(uid, j.key, j.company, j.title, j.url, j.location,
              j.posted_at.isoformat() if j.posted_at else None, j.exp_text, j.priority,
              ts, ts if emailed else None, int(j.relocation), (j.description or "")[:JOB_TEXT_CHARS] or None)
             for j in jobs])


def user_jobs(uid: int, applied: bool | None = None, limit: int = 500) -> list[dict]:
    where = "user_id=?" + {None: "", True: " AND applied_at IS NOT NULL", False: " AND applied_at IS NULL"}[applied]
    order = "applied_at DESC" if applied else "first_seen DESC, priority ASC, posted_at DESC"
    with connect() as con:
        return [dict(r) for r in con.execute(
            f"SELECT * FROM user_jobs WHERE {where} ORDER BY {order} LIMIT ?", (uid, limit))]


def set_applied(uid: int, job_id: int, applied: bool) -> None:
    with connect() as con:
        if applied:
            con.execute("UPDATE user_jobs SET applied_at=COALESCE(applied_at, ?), app_status=COALESCE(app_status, "
                        "'Applied') WHERE id=? AND user_id=?", (now_iso(), job_id, uid))
        else:
            con.execute("UPDATE user_jobs SET applied_at=NULL, app_status=NULL WHERE id=? AND user_id=?",
                        (job_id, uid))


def user_job(uid: int, job_id: int) -> dict | None:
    with connect() as con:
        r = con.execute("SELECT * FROM user_jobs WHERE id=? AND user_id=?", (job_id, uid)).fetchone()
    return dict(r) if r else None


def update_application(uid: int, job_id: int, status: str, notes: str, applied_on: str | None) -> None:
    with connect() as con:
        con.execute("UPDATE user_jobs SET app_status=?, notes=?, applied_at=COALESCE(?, applied_at) "
                    "WHERE id=? AND user_id=?", (status, notes, applied_on or None, job_id, uid))


def add_manual_application(uid: int, company: str, title: str, url: str, applied_on: str | None,
                           status: str, notes: str) -> None:
    key = f"{company.lower()}|{url or title.lower()}"
    with connect() as con:
        con.execute(
            "INSERT INTO user_jobs (user_id, key, company, title, url, first_seen, applied_at, app_status, notes, source) "
            "VALUES (?,?,?,?,?,?,?,?,?, 'manual') ON CONFLICT(user_id, key) DO UPDATE SET "
            "applied_at=excluded.applied_at, app_status=excluded.app_status, notes=excluded.notes",
            (uid, key, company, title, url, now_iso(), applied_on or now_iso(), status, notes))


def delete_job(uid: int, job_id: int) -> None:
    with connect() as con:
        con.execute("DELETE FROM user_jobs WHERE id=? AND user_id=? AND source='manual'", (job_id, uid))


# ---------------------------------------------------------------- companies

def _company(r) -> dict:
    d = dict(r)
    d["config"] = json.loads(d["config"]) if d["config"] else None
    d["options"] = json.loads(d["options"]) if d["options"] else []
    return d


def list_companies() -> list[dict]:
    with connect() as con:
        return [_company(r) for r in con.execute(
            "SELECT * FROM companies ORDER BY CASE status WHEN 'needs_confirmation' THEN 0 WHEN 'checking' THEN 1 "
            "WHEN 'failed' THEN 2 ELSE 3 END, origin DESC, name COLLATE NOCASE")]


def get_company(cid: int) -> dict | None:
    with connect() as con:
        r = con.execute("SELECT * FROM companies WHERE id=?", (cid,)).fetchone()
        return _company(r) if r else None


def find_company_by_name(name: str) -> dict | None:
    with connect() as con:
        r = con.execute("SELECT * FROM companies WHERE lower(name)=lower(?)", (name.strip(),)).fetchone()
        return _company(r) if r else None


def pipeline_companies() -> list[dict]:
    """Only verified, enabled companies are searched."""
    with connect() as con:
        return [{**json.loads(r["config"]), "region": r["region"] or "india"} for r in con.execute(
            "SELECT config, region FROM companies WHERE status='active' AND enabled=1 ORDER BY id")]


def add_pending_company(name: str, url: str, uid: int, region: str = "india") -> int:
    with connect() as con:
        return con.execute(
            "INSERT INTO companies (name, status, origin, added_by, input_url, created_at, message, region) "
            "VALUES (?, 'checking', 'user', ?, ?, ?, 'Checking the careers site...', ?)",
            (name.strip(), uid, url.strip() or None, now_iso(), region)).lastrowid


def update_company(cid: int, **fields) -> None:
    for k in ("config", "options"):
        if k in fields and not isinstance(fields[k], str) and fields[k] is not None:
            fields[k] = json.dumps(fields[k])
    with connect() as con:
        con.execute(f"UPDATE companies SET {', '.join(f'{k}=?' for k in fields)} WHERE id=?", (*fields.values(), cid))


def delete_company(cid: int) -> None:
    with connect() as con:
        con.execute("DELETE FROM companies WHERE id=?", (cid,))


def record_source_health(results: list[dict]) -> None:
    with connect() as con:
        con.executemany("UPDATE companies SET last_found=?, last_error=? WHERE name=? AND status='active'",
                        [(r["found"], r["error"] or None, r["company"]) for r in results])


# ---------------------------------------------------------------- runs

def start_run(uid: int) -> int:
    with connect() as con:
        return con.execute("INSERT INTO runs (started_at, status, user_id) VALUES (?, 'running', ?)",
                           (now_iso(), uid)).lastrowid


def finish_run(run_id: int, status: str, new_jobs: int, report: str | None, sources: list[dict], message: str = ""):
    with connect() as con:
        con.execute("UPDATE runs SET finished_at=?, status=?, new_jobs=?, report=?, sources=?, message=? WHERE id=?",
                    (now_iso(), status, new_jobs, report, json.dumps(sources), message, run_id))


def recent_runs(uid: int, limit: int = 15) -> list[dict]:
    with connect() as con:
        rows = con.execute("SELECT * FROM runs WHERE user_id=? ORDER BY id DESC LIMIT ?", (uid, limit)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["sources"] = json.loads(d["sources"]) if d["sources"] else []
        out.append(d)
    return out


def mark_stale_runs_failed() -> None:
    """A run left 'running' means the process died mid-run (e.g. a redeploy)."""
    with connect() as con:
        con.execute("UPDATE runs SET status='interrupted' WHERE status='running'")
        con.execute("UPDATE companies SET status='failed', message='Check interrupted by a restart; retry it.' "
                    "WHERE status='checking'")


# ---------------------------------------------------------------- notifications

def prune(run_days: int, read_notification_days: int, unread_notification_days: int,
          request_log_days: int = 30, event_days: int = 365) -> dict:
    """Delete old search history and notifications. Report files are handled by housekeeping."""
    def ago(days: int) -> str:
        return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    with connect() as con:
        runs = con.execute("DELETE FROM runs WHERE started_at < ? AND status != 'running'", (ago(run_days),)).rowcount
        notes = con.execute("DELETE FROM notifications WHERE (read=1 AND created_at < ?) OR created_at < ?",
                            (ago(read_notification_days), ago(unread_notification_days))).rowcount
        events = con.execute("DELETE FROM events WHERE (kind IN ('req','probe','gate_view') AND ts < ?) OR ts < ?",
                             (ago(request_log_days), ago(event_days))).rowcount
        con.execute("DELETE FROM job_details WHERE fetched_at < ?", (ago(request_log_days),))  # re-read monthly
        con.execute("UPDATE user_jobs SET description=NULL WHERE description IS NOT NULL AND applied_at IS NULL "
                    "AND first_seen < ?", (ago(30),))
    return {"runs_deleted": runs, "notifications_deleted": notes, "events_deleted": events}


# ---------------------------------------------------------------- practice interviews

_INTERVIEW_JSON = ("setup", "state", "report")


def _interview(r) -> dict | None:
    if not r:
        return None
    d = dict(r)
    for k in _INTERVIEW_JSON:
        d[k] = json.loads(d[k]) if d[k] else None
    return d


def create_interview(uid: int, kind: str, minutes: int, job_id: int | None, company: str, role: str,
                     setup: dict, state: dict, model: str, prompt_version: str) -> int:
    now = now_iso()
    with connect() as con:
        return con.execute(
            "INSERT INTO interviews (user_id, kind, minutes, job_id, company, role, setup, state, status, model, "
            "prompt_version, started_at, updated_at) VALUES (?,?,?,?,?,?,?,?,'running',?,?,?,?)",
            (uid, kind, minutes, job_id, company, role, json.dumps(setup), json.dumps(state), model,
             prompt_version, now, now)).lastrowid


def get_interview(iid: int, uid: int | None = None) -> dict | None:
    """One interview; with uid, only if it belongs to that user."""
    with connect() as con:
        r = con.execute("SELECT * FROM interviews WHERE id=?" + (" AND user_id=?" if uid is not None else ""),
                        (iid,) if uid is None else (iid, uid)).fetchone()
    return _interview(r)


def user_interviews(uid: int, limit: int = 30) -> list[dict]:
    with connect() as con:
        return [_interview(r) for r in con.execute(
            "SELECT * FROM interviews WHERE user_id=? ORDER BY started_at DESC LIMIT ?", (uid, limit))]


def interview_turns(iid: int) -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute(
            "SELECT idx, role, content, created_at FROM interview_turns WHERE interview_id=? ORDER BY idx", (iid,))]


def add_interview_turns(iid: int, *turns: tuple[str, str]) -> int:
    """Append (role, content) turns in one transaction: the history is append-only. Returns the last idx."""
    with connect() as con:
        idx = con.execute("SELECT COALESCE(MAX(idx), -1) + 1 FROM interview_turns WHERE interview_id=?",
                          (iid,)).fetchone()[0]
        now = now_iso()
        con.executemany("INSERT INTO interview_turns VALUES (?,?,?,?,?)",
                        [(iid, idx + i, role, content, now) for i, (role, content) in enumerate(turns)])
        con.execute("UPDATE interviews SET updated_at=? WHERE id=?", (now, iid))
    return idx + len(turns) - 1


def update_interview(iid: int, usage: dict | None = None, **fields) -> None:
    """Set fields (setup/state/report are stored as JSON); usage adds token counts and cost."""
    sets, args = ["updated_at=?"], [now_iso()]
    for k, v in fields.items():
        sets.append(f"{k}=?")
        args.append(json.dumps(v) if k in _INTERVIEW_JSON and v is not None else v)
    for k in ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens", "cost_usd", "tts_chars"):
        if usage and usage.get(k):
            sets.append(f"{k}={k}+?")
            args.append(usage[k])
    with connect() as con:
        con.execute(f"UPDATE interviews SET {', '.join(sets)} WHERE id=?", (*args, iid))


def count_interviews(uid: int, since: str, answered: bool = False) -> int:
    """Interviews started since `since`; answered=True counts only those where the candidate answered."""
    extra = (" AND EXISTS (SELECT 1 FROM interview_turns t WHERE t.interview_id = i.id AND t.role='candidate')"
             if answered else "")
    with connect() as con:
        return con.execute(f"SELECT COUNT(*) FROM interviews i WHERE user_id=? AND started_at >= ?{extra}",
                           (uid, since)).fetchone()[0]


def interview_stats(since: str, month_start: str) -> dict:
    """For the admin dashboard. No transcripts: only counts, ratings and cost."""
    with connect() as con:
        row = con.execute(
            "SELECT COUNT(*) started, SUM(status='done' AND report NOT LIKE '%too_short%') completed, "
            "AVG(rating) rating, COUNT(rating) rated FROM interviews WHERE started_at >= ?", (since,)).fetchone()
        cost = con.execute("SELECT COALESCE(SUM(cost_usd), 0), COUNT(*), COALESCE(SUM(tts_chars), 0) FROM interviews "
                           "WHERE started_at >= ?",
                           (month_start,)).fetchone()
        kinds = [{"name": r[0], "value": r[1]} for r in con.execute(
            "SELECT kind, COUNT(*) FROM interviews WHERE started_at >= ? GROUP BY kind ORDER BY 2 DESC", (since,))]
        recent = [dict(r) for r in con.execute(
            "SELECT id, user_id, kind, minutes, company, status, rating, cost_usd, started_at, "
            "(SELECT COUNT(*) FROM interview_turns t WHERE t.interview_id = i.id AND t.role='candidate') answers "
            "FROM interviews i ORDER BY started_at DESC LIMIT 10")]
    started, completed = row["started"] or 0, row["completed"] or 0
    return {"started": started, "completed": completed, "rating": row["rating"], "rated": row["rated"],
            "completion": round(100 * completed / started) if started else 0, "cost_month": cost[0],
            "cost_per": cost[0] / cost[1] if cost[1] else 0, "voice_chars": cost[2], "kinds": kinds, "recent": recent}


def prune_interviews(days: int) -> int:
    """Transcripts and reports are kept for `days` (the Privacy page promises 90)."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    with connect() as con:
        con.execute("DELETE FROM interview_turns WHERE interview_id IN (SELECT id FROM interviews WHERE started_at < ?)",
                    (cutoff,))
        return con.execute("DELETE FROM interviews WHERE started_at < ?", (cutoff,)).rowcount


def vacuum() -> None:
    """Give the space freed by deletes back to the disk."""
    con = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None)
    try:
        con.execute("VACUUM")
    finally:
        con.close()


def db_size() -> int:
    return DB_PATH.stat().st_size if DB_PATH.exists() else 0


def notify(uid: int, message: str, level: str = "info") -> None:
    with connect() as con:
        con.execute("INSERT INTO notifications (user_id, created_at, level, message) VALUES (?,?,?,?)",
                    (uid, now_iso(), level, message))


def unread_notifications(uid: int) -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute(
            "SELECT * FROM notifications WHERE user_id=? AND read=0 ORDER BY id DESC LIMIT 10", (uid,))]


def dismiss_notifications(uid: int) -> None:
    with connect() as con:
        con.execute("UPDATE notifications SET read=1 WHERE user_id=?", (uid,))


# ---------------------------------------------------------------- new-feature emails

def announcement_recipients(announcement_id: str) -> set[int]:
    with connect() as con:
        return {r[0] for r in con.execute("SELECT user_id FROM announcement_sends WHERE announcement_id=?",
                                          (announcement_id,))}


def mark_announcement_sent(announcement_id: str, uid: int) -> None:
    with connect() as con:
        con.execute("INSERT OR IGNORE INTO announcement_sends VALUES (?,?,?)", (announcement_id, uid, now_iso()))


class JobDetails:
    """Job detail pages saved between searches. A posting's details rarely change, and most postings stay
    open for weeks, so after the first search a site is asked only about new postings."""

    def get(self, url: str) -> dict | None:
        with connect() as con:
            r = con.execute("SELECT data FROM job_details WHERE url=?", (url,)).fetchone()
        return json.loads(r["data"]) if r else None

    def put(self, url: str, data: dict) -> None:
        with connect() as con:
            con.execute("INSERT OR REPLACE INTO job_details VALUES (?,?,?)", (url, json.dumps(data), now_iso()))
