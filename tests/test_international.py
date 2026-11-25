from datetime import datetime, timezone

from openpyxl import load_workbook

from conftest import signup
from jobagent.config import DEFAULTS
from jobagent.models import Job, SourceResult
from jobagent.pipeline import select_jobs
from jobagent.report import write_excel
from jobagent.sources import apply_region, ctx_for, Ctx

BASE = {**DEFAULTS, "roles": ["Product Manager", "Business Analyst"]}

RELOC = "3-5 years of experience. Relocation support will be provided to Bangkok."
NO_RELOC = "3-5 years of experience. Must be willing to relocate to Bangkok."
INTL = {"name": "Agoda", "ats": "greenhouse", "slug": "agoda", "region": "international"}


def _jobs():
    now = datetime.now(timezone.utc)
    return [Job("Agoda", "Product Manager", "https://a/1", "Bangkok", now, RELOC, ext_id="1"),
            Job("Agoda", "Product Manager", "https://a/2", "Bangkok", now, NO_RELOC, ext_id="2"),
            Job("Agoda", "Product Manager", "https://a/3", "Bengaluru, India", now, "3-5 years of experience", ext_id="3")]


def test_international_keeps_india_and_relocation_jobs_only():
    kept = apply_region(INTL, _jobs())
    assert [j.ext_id for j in kept] == ["1", "3"]
    assert [j.relocation for j in kept] == [True, False]


def test_india_companies_unchanged():
    jobs = _jobs()
    assert apply_region({"name": "X", "ats": "greenhouse"}, jobs) == jobs


def test_international_ctx_searches_worldwide():
    ctx = Ctx(roles=["PM"], title_ok=lambda t: True, http=None, max_age_days=30)
    assert not ctx.region_ok("Bangkok")
    abroad = ctx_for(INTL, ctx)
    assert abroad.region_ok("Bangkok") and not abroad.india_filter
    assert abroad.too_old(datetime(2000, 1, 1, tzinfo=timezone.utc))  # age limit still applies


def test_user_can_turn_off_abroad_jobs():
    results = [SourceResult("Agoda", "greenhouse", apply_region(INTL, _jobs()))]
    on = select_jobs(results, {**BASE, "years_experience": 4}, seen=set())
    off = select_jobs(results, {**BASE, "years_experience": 4, "include_abroad": False}, seen=set())
    assert {j.ext_id for j in on} == {"1", "3"}
    assert [j.ext_id for j in off] == ["3"]


def test_excel_marks_relocation(tmp_path):
    jobs = select_jobs([SourceResult("Agoda", "greenhouse", apply_region(INTL, _jobs()))],
                       {**BASE, "years_experience": 4}, seen=set())
    ws = load_workbook(write_excel(jobs, [], tmp_path / "r.xlsx"))["New Jobs"]
    header = [c.value for c in ws[1]]
    col = header.index("Relocation")
    values = {ws.cell(r, 4).value: ws.cell(r, col + 1).value for r in range(2, ws.max_row + 1)}
    assert values == {"https://a/1": "Abroad - relocation offered", "https://a/3": None}


def test_builtin_list_has_50_plus_international():
    from jobagent.config import load_seed_companies
    seeds = load_seed_companies()
    assert sum(c.get("region") == "international" for c in seeds) >= 50
    names = [c["name"].lower() for c in seeds]
    assert len(names) == len(set(names))


def test_new_builtins_reach_existing_databases_but_removed_ones_stay_removed(db, monkeypatch):
    import jobagent.store as store
    first = store.list_companies()
    removed = first[0]
    store.delete_company(removed["id"])
    store.init_db()  # restart
    names = {c["name"] for c in store.list_companies()}
    assert removed["name"] not in names
    extra = {"name": "Newco", "ats": "greenhouse", "slug": "newco", "region": "international"}
    original = store.load_seed_companies
    monkeypatch.setattr(store, "load_seed_companies", lambda: [*original(), extra])  # a later release adds one
    store.init_db()
    assert removed["name"] not in {c["name"] for c in store.list_companies()}
    newco = store.find_company_by_name("Newco")
    assert newco and newco["region"] == "international" and newco["status"] == "active"
    assert {**newco["config"], "region": "international"} in store.pipeline_companies()


def test_jobs_page_shows_relocation_tag(client, db):
    signup(client)
    a = db.get_user_by_email("a@example.com")
    job = apply_region(INTL, _jobs())[0]
    db.mark_sent(a["id"], [job], emailed=True)
    page = client.get("/jobs").text
    assert "Relocation</span>" in page and 'data-tags="abroad"' in page


def test_add_international_company_stores_region(client, db, monkeypatch):
    import jobagent.web as web
    monkeypatch.setattr(web.threading, "Thread", lambda *a, **k: type("T", (), {"start": lambda self: None})())
    signup(client)
    client.post("/companies/add", data={"name": "Mycompany", "url": "https://x.example", "international": "true"})
    assert db.find_company_by_name("Mycompany")["region"] == "international"
