"""Scheduled emails go out exactly on the hour: the search runs ahead of time and is delivered at :00."""
from datetime import datetime, timedelta

import pytest

from jobagent import analytics, pipeline
from jobagent.config import PREFETCH_MINUTES
from jobagent.auth import hash_password
from jobagent.models import SourceResult
from jobagent.report import IST

AT_1900 = datetime(2026, 12, 1, 19, 0, tzinfo=IST)
AHEAD = AT_1900 - timedelta(minutes=PREFETCH_MINUTES)  # when the search for 19:00 starts


@pytest.fixture
def calls(db, monkeypatch):
    """Record searches and deliveries instead of hitting careers sites or sending email."""
    pipeline._prefetched.clear()
    pipeline._prefetch_ready.clear()
    monkeypatch.setattr(pipeline, "_last", None)
    seen = {"fetch": [], "deliver": []}

    def fake_fetch(companies, ctx):
        result = [SourceResult("Acme", "greenhouse", [])]
        seen["fetch"].append((ctx.roles, result))
        seen.setdefault("deadline", []).append(ctx.http.deadline)
        return result

    monkeypatch.setattr(pipeline, "fetch_all", fake_fetch)
    monkeypatch.setattr(pipeline, "deliver", lambda u, results, send_email, mark_seen:
                        seen["deliver"].append((u["id"], results)))
    return seen


def _user(db, email, hour, roles=("Product Manager",)):
    uid = db.create_user(email, hash_password("secret123"), "")
    db.save_user_settings(uid, {"roles": list(roles), "run_hour": hour, "onboarded": True})
    return uid


def test_search_runs_ahead_and_is_delivered_on_the_hour(db, calls):
    a, b = _user(db, "a@example.com", 19), _user(db, "b@example.com", 19, ["Data Analyst"])
    _user(db, "c@example.com", 20)                                  # a later hour: not searched yet
    pipeline.prefetch_ahead(AHEAD)
    assert len(calls["fetch"]) == 1 and not calls["deliver"]        # searched once for both, nothing sent
    assert sorted(calls["fetch"][0][0]) == ["Data Analyst", "Product Manager"]
    assert calls["deadline"] == [AT_1900.timestamp() - pipeline.CUTOFF_MARGIN]  # stops in time for 19:00
    pipeline.deliver_scheduled(AT_1900)
    assert len(calls["fetch"]) == 1                                 # no second search at 19:00
    prefetched = calls["fetch"][0][1]
    assert sorted(uid for uid, _ in calls["deliver"]) == [a, b]
    assert all(results is prefetched for _, results in calls["deliver"])
    assert not pipeline._prefetched                                 # used once, then dropped


def test_delivery_searches_itself_when_nothing_was_prefetched(db, calls):
    a = _user(db, "a@example.com", 19)                              # e.g. the server restarted at 18:30
    pipeline.deliver_scheduled(AT_1900)
    assert len(calls["fetch"]) == 1 and [uid for uid, _ in calls["deliver"]] == [a]


def test_changes_after_the_search_still_get_a_correct_email(db, calls):
    a = _user(db, "a@example.com", 19)
    pipeline.prefetch_ahead(AHEAD)
    db.save_user_settings(a, {"roles": ["Sales"]})                  # a role the early search didn't cover
    late = _user(db, "late@example.com", 19)                        # moved to 19:00 after the search
    pipeline.deliver_scheduled(AT_1900)
    assert len(calls["fetch"]) == 2 and calls["fetch"][1][0] == ["Sales"]  # fresh search only for the new role
    delivered = dict(calls["deliver"])
    assert delivered[late] is calls["fetch"][0][1]                  # already covered by the early search
    assert delivered[a] is calls["fetch"][1][1]


def test_nobody_due_means_no_search(db, calls):
    _user(db, "a@example.com", 8)
    db.save_user_settings(_user(db, "off@example.com", 19), {"daily_email": False})
    pipeline.prefetch_ahead(AHEAD)
    pipeline.deliver_scheduled(AT_1900)
    assert not calls["fetch"] and not calls["deliver"]


def test_search_time_is_measured_for_the_admin_dashboard(db, calls):
    _user(db, "a@example.com", 19)
    pipeline.prefetch_ahead(AHEAD)
    analytics.flush()
    m = analytics.metrics(7)
    assert m["system"]["run_median_s"] == 0 and m["system"]["prefetch_min"] == PREFETCH_MINUTES
    assert not {f["name"] for f in m["feature_use"]} & {"fetch"}


def test_a_slow_search_is_waited_for_not_repeated(db, calls, monkeypatch):
    import threading
    a = _user(db, "a@example.com", 19)
    release, started = threading.Event(), threading.Event()
    fake = pipeline.fetch_all

    def slow_fetch(companies, ctx):                                 # still searching when 19:00 arrives
        started.set()
        release.wait(5)
        return fake(companies, ctx)

    monkeypatch.setattr(pipeline, "fetch_all", slow_fetch)
    early = threading.Thread(target=pipeline.prefetch_ahead, args=(AHEAD,))
    early.start()
    started.wait(5)
    on_time = threading.Thread(target=pipeline.deliver_scheduled, args=(AT_1900,))
    on_time.start()
    on_time.join(0.3)
    assert on_time.is_alive() and not calls["deliver"]              # waiting for the search, not starting another
    release.set()
    early.join(5)
    on_time.join(5)
    assert len(calls["fetch"]) == 1 and [uid for uid, _ in calls["deliver"]] == [a]


def test_a_recent_search_is_reused_instead_of_crawling_again(db, calls):
    a, b = _user(db, "a@example.com", 19), _user(db, "b@example.com", 20)
    pipeline.prefetch_ahead(AHEAD)                            # crawls for a
    pipeline.prefetch_ahead(AHEAD + timedelta(hours=1))  # b wants the same role: reused
    pipeline.run(user_ids=[a], wait=True)                           # "Search now": reused too
    assert len(calls["fetch"]) == 1
    pipeline._last["at"] -= pipeline.REUSE_MINUTES * 60             # two hours later it's too old
    pipeline.run(user_ids=[b], wait=True)
    assert len(calls["fetch"]) == 2


def test_search_runs_in_its_own_lower_priority_process(monkeypatch):
    import pickle
    from jobagent.models import Job
    monkeypatch.setattr(pipeline, "SEARCH_IN_CHILD", True)
    assert pipeline._fetch([], ["Product Manager"], 30) == []         # a real spawned child process
    found = [SourceResult("Acme", "greenhouse", [Job("Acme", "PM", "https://x", posted_at=AT_1900)])]
    assert pickle.loads(pickle.dumps(found)) == found                   # results survive the trip back


def test_scheduled_search_shows_as_running_for_its_users(calls, db, monkeypatch):
    uid = _user(db, "p@example.com", 19)
    during = []
    real = pipeline.fetch_all
    monkeypatch.setattr(pipeline, "fetch_all", lambda companies, ctx: during.append(pipeline.is_running_for(uid))
                        or real(companies, ctx))
    pipeline.prefetch_ahead(AHEAD)
    assert during == [True] and not pipeline.is_running_for(uid)


def test_scheduler_lets_later_hours_queue_behind_a_slow_one(db, monkeypatch):
    """With the default of one copy per job, a delivery still waiting at the next hour made the scheduler skip
    that hour entirely (users got no email on 2–3 Dec 2026)."""
    from fastapi.testclient import TestClient
    from jobagent import web
    monkeypatch.setenv("RUN_SCHEDULER", "1")
    with TestClient(web.app):
        jobs = {j.id: j for j in web.scheduler.get_jobs()}
        assert jobs["prefetch"].max_instances >= 3 and jobs["hourly"].max_instances >= 3


def test_overlapping_hours_still_email_everyone(calls, db, monkeypatch):
    """17:00's search runs past 18:00: the 17:00 delivery waits for it, the 18:00 one queues behind it,
    and both groups get their email from the one search."""
    import threading
    u17, u18 = _user(db, "a@example.com", 17), _user(db, "b@example.com", 18)
    slow, real = threading.Event(), pipeline.fetch_all
    monkeypatch.setattr(pipeline, "fetch_all", lambda companies, ctx: slow.wait(5) and real(companies, ctx))
    t_pre = threading.Thread(target=pipeline.prefetch_ahead, args=(AHEAD - timedelta(hours=2),))
    t_pre.start()
    while "2026-12-01 17" not in pipeline._prefetch_ready:
        pass
    t17 = threading.Thread(target=pipeline.deliver_scheduled, args=(AT_1900.replace(hour=17),))
    t18 = threading.Thread(target=pipeline.deliver_scheduled, args=(AT_1900.replace(hour=18),))
    t17.start()
    t18.start()
    slow.set()
    for t in (t_pre, t17, t18):
        t.join(10)
    assert sorted(uid for uid, _ in calls["deliver"]) == [u17, u18] and len(calls["fetch"]) == 1


def _quick_search(companies, roles, max_age, deadline=None):  # module level, so the spawned child can import it
    return [SourceResult("Acme", "greenhouse", [])]


def _stuck_search(companies, roles, max_age, deadline=None):
    import time
    time.sleep(120)


def test_search_child_returns_results_and_is_killed_when_stuck(monkeypatch):
    """The search runs in a child process; a stuck one is killed at the time limit instead of blocking
    every later email until a restart."""
    import multiprocessing
    import time
    monkeypatch.setattr(pipeline, "SEARCH_IN_CHILD", True)
    monkeypatch.setattr(pipeline, "_fetch_here", _quick_search)
    assert [r.company for r in pipeline._fetch([], ["PM"], 30)] == ["Acme"]
    monkeypatch.setattr(pipeline, "_fetch_here", _stuck_search)
    monkeypatch.setattr(pipeline, "SEARCH_TIMEOUT", 3)
    started = time.monotonic()
    with pytest.raises(multiprocessing.TimeoutError):
        pipeline._fetch([], ["PM"], 30)
    assert time.monotonic() - started < 30


def test_unconfirmed_accounts_are_not_searched_for(calls, db):
    confirmed, unconfirmed = _user(db, "a@example.com", 19), _user(db, "b@example.com", 19)
    db.save_user_settings(unconfirmed, {"email_verified": False})
    assert pipeline._due(19) == [confirmed]
