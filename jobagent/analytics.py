"""Privacy-friendly site analytics and the admin dashboard's metrics.

Tracking writes one row per page view, request or product event to the `events` table.
Visitors are counted without cookies: a hash of (secret, day, IP, user agent) that changes every
day, so the same person is one visitor per day and raw IP addresses are never stored.
Bots and uptime monitors are ignored. Rows are buffered in memory and flushed every few
seconds, so a request never waits on the database.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import statistics
import threading
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from . import store
from .auth import session_secret
from .config import APP_ENV, APP_VERSION, DATA_DIR

# Kinds sent by the browser (everything else is recorded server-side).
CLIENT_EVENTS = {"copy_referral", "open_job"}
BOT_RE = re.compile(r"bot|crawl|spider|slurp|curl|wget|python|httpx|go-http|java/|monitor|uptime|preview|"
                    r"headless|lighthouse|facebookexternalhit|whatsapp|scan", re.I)
MOBILE_RE = re.compile(r"mobi|android|iphone|ipad", re.I)
IST_SHIFT = "'+5 hours', '+30 minutes'"  # SQLite modifiers: bucket days in India time

_buffer: list[tuple] = []
_lock = threading.Lock()
_FLUSH_AT = 200


# ------------------------------------------------------------------ tracking

def is_bot(ua: str) -> bool:
    return not ua or bool(BOT_RE.search(ua))


def device(ua: str) -> str:
    return "mobile" if MOBILE_RE.search(ua or "") else "desktop"


def visitor_id(ip: str, ua: str) -> str:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return hashlib.sha256(f"{session_secret()}|{day}|{ip}|{ua}".encode()).hexdigest()[:16]


def normalize_path(path: str) -> str:
    """Group URLs by page, never storing ids or file names."""
    path = re.sub(r"/reports/[^/]+", "/reports/{name}", path)
    return re.sub(r"/\d+(?=/|$)", "/{id}", path) or "/"


def client_ip(request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "")


def source(request) -> str | None:
    """Where a visit came from: ?utm_source / ?ref, else the referring site (None = direct)."""
    tag = request.query_params.get("utm_source") or request.query_params.get("ref")
    if tag:
        return tag[:60].lower()
    host = urlparse(request.headers.get("referer", "")).netloc.lower().removeprefix("www.")
    own = request.url.netloc.lower().removeprefix("www.")
    if not host or host == own or host.endswith("." + own.split(":")[0]) or host.endswith("sslip.io"):
        return None
    return host[:80]


def record(kind: str, *, user_id: int | None = None, visitor: str | None = None, path: str | None = None,
           ref: str | None = None, device: str | None = None, status: int | None = None, ms: int | None = None,
           meta: str | None = None) -> None:
    row = (store.now_iso(), kind, user_id, visitor, path, ref, device, status, ms, meta)
    with _lock:
        _buffer.append(row)
        full = len(_buffer) >= _FLUSH_AT
    if full:
        flush()


def event(request, kind: str, user_id: int | None = None, meta: str | None = None) -> None:
    """A product event (signup, login, applied…) tied to the current visitor."""
    ua = request.headers.get("user-agent", "")
    record(kind, user_id=user_id, visitor=visitor_id(client_ip(request), ua), device=device(ua), meta=meta)


def flush() -> None:
    with _lock:
        rows, _buffer[:] = list(_buffer), []
    if rows:
        with store.connect() as con:
            con.executemany("INSERT INTO events (ts, kind, user_id, visitor, path, ref, device, status, ms, meta) "
                            "VALUES (?,?,?,?,?,?,?,?,?,?)", rows)


def safe_flush() -> None:
    try:
        flush()
    except Exception:  # analytics must never break the site
        import logging
        logging.getLogger(__name__).exception("analytics flush failed")


# ------------------------------------------------------------------ metrics

def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def _pct(part: float, whole: float) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _percentile(values: list[int], p: float) -> int | None:
    if not values:
        return None
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))]


def _memory() -> tuple[int, int] | None:
    try:
        info = dict(line.split(":", 1) for line in open("/proc/meminfo"))
        return int(info["MemAvailable"].split()[0]) // 1024, int(info["MemTotal"].split()[0]) // 1024
    except (OSError, KeyError, ValueError):
        return None


def metrics(days: int = 30) -> dict:
    flush()
    now = datetime.now(timezone.utc)
    start, prev = now - timedelta(days=days), now - timedelta(days=2 * days)
    s, p = _iso(start), _iso(prev)
    n = _iso(now + timedelta(minutes=1))  # include rows stamped in the current second
    ist_today = (now + timedelta(hours=5, minutes=30)).date()
    day_list = [(ist_today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]

    with store.connect() as con:
        def one(sql, *args):
            return con.execute(sql, args).fetchone()[0] or 0

        def per_day(sql, *args) -> list[int]:
            got = {r[0]: r[1] for r in con.execute(sql, args)}
            return [got.get(d, 0) for d in day_list]

        def day(col: str) -> str:
            return f"date({col}, {IST_SHIFT})"

        def window(a: str, b: str) -> dict:
            return {
                "visitors": one("SELECT COUNT(DISTINCT visitor || " + day("ts") + ") FROM events "
                                "WHERE kind='view' AND ts>=? AND ts<?", a, b),
                "pageviews": one("SELECT COUNT(*) FROM events WHERE kind='view' AND ts>=? AND ts<?", a, b),
                "signups": one("SELECT COUNT(*) FROM users WHERE created_at>=? AND created_at<?", a, b),
                "active_users": one("SELECT COUNT(DISTINCT user_id) FROM events WHERE user_id IS NOT NULL "
                                    "AND ts>=? AND ts<?", a, b),
                "emails": one("SELECT COUNT(*) FROM runs WHERE message LIKE 'Emailed%' AND started_at>=? "
                              "AND started_at<?", a, b),
                "delivered": one("SELECT COUNT(*) FROM user_jobs WHERE emailed_at>=? AND emailed_at<?", a, b),
                "applied": one("SELECT COUNT(*) FROM user_jobs WHERE applied_at>=? AND applied_at<?", a, b),
            }

        cur, before = window(s, n), window(p, s)
        cur["conversion"] = _pct(cur["signups"], cur["visitors"])
        before["conversion"] = _pct(before["signups"], before["visitors"])
        cur["apply_rate"] = _pct(cur["applied"], cur["delivered"])
        before["apply_rate"] = _pct(before["applied"], before["delivered"])

        users_before = one("SELECT COUNT(*) FROM users WHERE created_at<?", s)
        signups_daily = per_day(f"SELECT {day('created_at')} d, COUNT(*) FROM users WHERE created_at>=? GROUP BY d", s)
        cumulative, total = [], users_before
        for v in signups_daily:
            total += v
            cumulative.append(total)

        series = {
            "days": day_list,
            "visitors": per_day(f"SELECT {day('ts')} d, COUNT(DISTINCT visitor) FROM events WHERE kind='view' "
                                "AND ts>=? GROUP BY d", s),
            "pageviews": per_day(f"SELECT {day('ts')} d, COUNT(*) FROM events WHERE kind='view' AND ts>=? GROUP BY d", s),
            "signups": signups_daily,
            "users_total": cumulative,
            "active_users": per_day(f"SELECT {day('ts')} d, COUNT(DISTINCT user_id) FROM events "
                                    "WHERE user_id IS NOT NULL AND ts>=? GROUP BY d", s),
            "delivered": per_day(f"SELECT {day('emailed_at')} d, COUNT(*) FROM user_jobs WHERE emailed_at>=? "
                                 "GROUP BY d", s),
            "applied": per_day(f"SELECT {day('applied_at')} d, COUNT(*) FROM user_jobs WHERE applied_at>=? "
                               "GROUP BY d", s),
            "referral_copies": per_day(f"SELECT {day('ts')} d, COUNT(*) FROM events WHERE kind='copy_referral' "
                                       "AND ts>=? GROUP BY d", s),
        }

        # Funnel: each step is a subset of the one before. (Saving settings isn't a step: accounts start with
    # working defaults, so it's reported separately as "customised settings".)
        new_users = "SELECT id FROM users WHERE created_at>=?"
        funnel = [
            ("Visited the site", cur["visitors"]),
            ("Opened the sign-up page", one("SELECT COUNT(DISTINCT visitor || " + day("ts") + ") FROM events "
                                            "WHERE kind='view' AND path='/signup' AND ts>=?", s)),
            ("Created an account", cur["signups"]),
            ("Received a job email", one("SELECT COUNT(DISTINCT user_id) FROM user_jobs WHERE emailed_at IS NOT NULL "
                                         f"AND user_id IN ({new_users})", s)),
            ("Marked a job applied", one("SELECT COUNT(DISTINCT user_id) FROM user_jobs WHERE applied_at IS NOT NULL "
                                         f"AND user_id IN ({new_users})", s)),
        ]

        def active_since(delta: timedelta) -> int:
            return one("SELECT COUNT(DISTINCT user_id) FROM events WHERE user_id IS NOT NULL AND ts>=?",
                       _iso(now - delta))

        customised = one("SELECT COUNT(DISTINCT user_id) FROM events WHERE kind='settings_saved' "
                         f"AND user_id IN ({new_users})", s)
        dau, wau, mau = active_since(timedelta(days=1)), active_since(timedelta(days=7)), active_since(timedelta(days=30))
        cohort = one("SELECT COUNT(*) FROM users WHERE created_at<?", _iso(now - timedelta(days=7)))
        retained = one("SELECT COUNT(DISTINCT e.user_id) FROM events e JOIN users u ON u.id=e.user_id "
                       "WHERE u.created_at<? AND e.ts>=?", _iso(now - timedelta(days=7)), _iso(now - timedelta(days=7)))

        def ranked(sql, *args, limit=8):
            return [{"name": r[0], "value": r[1]} for r in con.execute(sql + f" LIMIT {limit}", args)]

        pages = ranked("SELECT path, COUNT(*) c FROM events WHERE kind='view' AND ts>=? GROUP BY path ORDER BY c DESC", s)
        sources = ranked("SELECT COALESCE(ref, 'Direct / unknown'), COUNT(DISTINCT visitor || " + day("ts") + ") c "
                         "FROM events WHERE kind='view' AND ts>=? GROUP BY 1 ORDER BY c DESC", s)
        devices = ranked("SELECT device, COUNT(DISTINCT visitor || " + day("ts") + ") c FROM events "
                         "WHERE kind='view' AND ts>=? GROUP BY device ORDER BY c DESC", s)
        statuses = ranked("SELECT COALESCE(app_status, 'Applied'), COUNT(*) c FROM user_jobs "
                          "WHERE applied_at IS NOT NULL GROUP BY 1 ORDER BY c DESC")
        top_companies = ranked("SELECT company, COUNT(*) c FROM user_jobs WHERE emailed_at>=? GROUP BY company "
                               "ORDER BY c DESC", s)
        feature_use = ranked("SELECT kind, COUNT(*) c FROM events WHERE ts>=? AND kind NOT IN ('view','req') "
                             "GROUP BY kind ORDER BY c DESC", s, limit=12)

        delivered_rows = con.execute("SELECT priority, relocation FROM user_jobs WHERE emailed_at>=?", (s,)).fetchall()
        runs = con.execute("SELECT status, started_at, finished_at, message FROM runs WHERE started_at>=?", (s,)).fetchall()
        durations = [int((datetime.fromisoformat(r["finished_at"]) - datetime.fromisoformat(r["started_at"]))
                         .total_seconds()) for r in runs if r["finished_at"] and r["started_at"]]
        last_run = con.execute("SELECT started_at, finished_at FROM runs WHERE finished_at IS NOT NULL "
                               "ORDER BY id DESC LIMIT 1").fetchone()

        latency_rows = con.execute("SELECT path, ms, status FROM events WHERE kind IN ('view','req') AND ts>=? "
                                   "AND ms IS NOT NULL", (s,)).fetchall()
        by_route: dict[str, list] = {}
        for r in latency_rows:
            by_route.setdefault(r["path"], []).append(r)
        routes = sorted(({"path": k, "count": len(v), "p50": _percentile([x["ms"] for x in v], 50),
                          "p95": _percentile([x["ms"] for x in v], 95),
                          "errors": sum(1 for x in v if (x["status"] or 0) >= 500)}
                         for k, v in by_route.items()), key=lambda r: -r["count"])[:10]

        companies = con.execute("SELECT status, enabled, origin, region, last_error, name FROM companies").fetchall()
        settings = [store.user_settings(dict(u)) for u in con.execute("SELECT settings FROM users")]
        users = [dict(r) for r in con.execute(
            "SELECT u.id, u.email, u.name, u.is_admin, u.created_at, u.settings, "
            "(SELECT MAX(ts) FROM events e WHERE e.user_id=u.id) last_seen, "
            "(SELECT COUNT(*) FROM user_jobs j WHERE j.user_id=u.id AND j.emailed_at IS NOT NULL) delivered, "
            "(SELECT COUNT(*) FROM user_jobs j WHERE j.user_id=u.id AND j.applied_at IS NOT NULL) applied "
            "FROM users u ORDER BY u.created_at DESC")]
        event_rows = one("SELECT COUNT(*) FROM events")
        users_total = one("SELECT COUNT(*) FROM users")

    for u in users:
        st = store.user_settings(u)
        u["roles"], u["years"], u["daily_email"] = ", ".join(st["roles"]), st["years_experience"], st["daily_email"]
        u.pop("settings", None)

    role_counts = Counter(r for st in settings for r in st["roles"])
    run_status = Counter(r["status"] for r in runs)
    disk = shutil.disk_usage(DATA_DIR) if DATA_DIR.exists() else None
    mem = _memory()
    max_run = max(durations) if durations else None
    all_ms = [r["ms"] for r in latency_rows]

    result = {
        "days": days,
        "kpis": cur,
        "previous": before,
        "series": series,
        "funnel": [{"name": k, "value": v} for k, v in funnel],
        "engagement": {"dau": dau, "wau": wau, "mau": mau, "stickiness": _pct(dau, mau),
                       "retention_7d": _pct(retained, cohort), "cohort": cohort,
                       "customised": customised, "customised_pct": _pct(customised, cur["signups"])},
        "pages": pages, "sources": sources, "devices": devices, "statuses": statuses,
        "feature_use": feature_use, "top_companies": top_companies,
        "delivery": {
            "jobs_per_email": round(cur["delivered"] / cur["emails"], 1) if cur["emails"] else None,
            "fresh_share": _pct(sum(1 for r in delivered_rows if (r["priority"] or "").startswith("P1")),
                                len(delivered_rows)),
            "abroad_share": _pct(sum(1 for r in delivered_rows if r["relocation"]), len(delivered_rows)),
            "email_problems": sum(1 for r in runs if (r["message"] or "").startswith("Email skipped")),
        },
        "audience": {
            "roles": [{"name": k, "value": v} for k, v in role_counts.most_common(8)],
            "daily_email_on": sum(1 for st in settings if st["daily_email"]),
            "abroad_on": sum(1 for st in settings if st.get("include_abroad", True)),
            "users": len(settings),
        },
        "companies": {
            "active": sum(1 for c in companies if c["status"] == "active" and c["enabled"]),
            "paused": sum(1 for c in companies if c["status"] == "active" and not c["enabled"]),
            "failing": [c["name"] for c in companies if c["status"] == "active" and c["enabled"] and c["last_error"]],
            "user_added": sum(1 for c in companies if c["origin"] == "user"),
            "international": sum(1 for c in companies if c["region"] == "international"),
            "pending": sum(1 for c in companies if c["status"] in ("checking", "needs_confirmation")),
        },
        "system": {
            "runs": dict(run_status), "runs_total": len(runs),
            "run_median_s": int(statistics.median(durations)) if durations else None,
            "run_max_s": max_run,
            "run_budget_pct": _pct(max_run, 3600) if max_run else None,  # a run must finish inside its hour
            "last_run_s": int((datetime.fromisoformat(last_run["finished_at"])
                               - datetime.fromisoformat(last_run["started_at"])).total_seconds()) if last_run else None,
            "p50_ms": _percentile(all_ms, 50), "p95_ms": _percentile(all_ms, 95),
            "requests": len(all_ms), "errors_5xx": sum(1 for r in latency_rows if (r["status"] or 0) >= 500),
            "routes": routes,
            "db_kb": store.db_size() // 1024, "events": event_rows, "users": users_total,
            "disk_free_gb": round(disk.free / 1e9, 1) if disk else None,
            "disk_used_pct": _pct(disk.used, disk.total) if disk else None,
            "mem_available_mb": mem[0] if mem else None, "mem_total_mb": mem[1] if mem else None,
            "version": APP_VERSION, "env": APP_ENV, "pid_uptime_h": round((time.time() - _STARTED) / 3600, 1),
            "workers": os.cpu_count(),
        },
        "users": users,
    }
    result["signals"] = signals(result)
    return result


_STARTED = time.time()


def signals(m: dict) -> list[tuple[str, str, str]]:
    """Plain-language flags for the dashboard: (level, title, detail). level: ok | warn | error | info."""
    out, k, sy = [], m["kpis"], m["system"]
    if sy["run_budget_pct"] is not None:
        if sy["run_budget_pct"] > 80:
            out.append(("error", "Searches are close to the 1-hour limit",
                        f"The longest search took {sy['run_budget_pct']}% of its hour. Move searches to a worker or a "
                        "bigger server before adding more companies."))
        elif sy["run_budget_pct"] > 50:
            out.append(("warn", "Searches use over half their hour",
                        f"Longest search: {sy['run_budget_pct']}% of the hour. Plan capacity before adding many companies."))
    if sy["mem_available_mb"] is not None and sy["mem_available_mb"] < 200:
        out.append(("warn", "Low free memory", f"{sy['mem_available_mb']} MB free. A larger VM (e.g. Ampere A1) helps."))
    if sy["disk_used_pct"] is not None and sy["disk_used_pct"] > 80:
        out.append(("error", "Disk is filling up", f"{sy['disk_used_pct']}% used."))
    if sy["p95_ms"] is not None and sy["p95_ms"] > 1500:
        out.append(("warn", "Some pages are slow", f"The slowest 5% of requests take {sy['p95_ms']} ms or more."))
    if sy["errors_5xx"]:
        out.append(("warn", "Server errors happened", f"{sy['errors_5xx']} requests failed. Check `make logs-prod`."))
    failing = m["companies"]["failing"]
    if len(failing) >= 5:
        out.append(("warn", f"{len(failing)} company sources are failing", ", ".join(failing[:6])))
    if m["delivery"]["email_problems"]:
        out.append(("error", "Some daily emails were not sent", f"{m['delivery']['email_problems']} in this period."))
    if k["visitors"] >= 50 and (k["conversion"] or 0) < 2:
        out.append(("info", "Few visitors sign up", f"{k['conversion'] or 0}% of visitors create an account. "
                    "Test the landing page headline and the sign-up call to action."))
    if m["engagement"]["cohort"] >= 5 and (m["engagement"]["retention_7d"] or 0) < 20:
        out.append(("info", "Users don't come back", f"7-day retention is {m['engagement']['retention_7d'] or 0}%."))
    if not out:
        out.append(("ok", "All healthy", "Searches, memory, disk, response times and email delivery look fine."))
    return out


def chart_json(m: dict) -> str:
    """Only what the charts need, as JSON for the page (escaped for a <script> block)."""
    data = {"series": m["series"]}
    return json.dumps(data).replace("</", "<\\/")
