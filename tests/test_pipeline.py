from datetime import datetime, timedelta, timezone

from jobagent.config import DEFAULTS
from jobagent.models import Job, SourceResult
from jobagent.pipeline import select_jobs
from jobagent.report import write_excel

BASE = {**DEFAULTS, "roles": ["Product Manager", "Business Analyst"]}


def _results():
    now = datetime.now(timezone.utc)
    jobs = [
        Job("Acme", "Product Manager", "https://a/1", "Bengaluru", now - timedelta(hours=60),
            "3-5 years of experience", ext_id="1"),
        Job("Acme", "Senior Product Manager", "https://a/2", "Pune", now - timedelta(hours=3),
            "Requires 2-4 years of experience", ext_id="2"),
        Job("Acme", "Product Manager", "https://a/3", "Delhi", now, "8+ years of experience", ext_id="3"),
        Job("Acme", "Data Engineer", "https://a/4", "Delhi", now, "3 years of experience", ext_id="4"),
    ]
    return [SourceResult("Acme", "greenhouse", jobs)]


def test_select_filters_and_sorts_fresh_first():
    picked = select_jobs(_results(), {**BASE, "years_experience": 3}, seen=set())
    assert [j.ext_id for j in picked] == ["2", "1"]   # 8+ yrs and the non-PM role are dropped
    assert picked[0].priority.startswith("P1")
    assert "Acme" in picked[0].referral_message


def test_select_skips_already_sent():
    seen = {"acme|2"}
    picked = select_jobs(_results(), {**BASE, "years_experience": 3}, seen=seen)
    assert [j.ext_id for j in picked] == ["1"]


def test_excel_report(tmp_path):
    picked = select_jobs(_results(), {**BASE, "years_experience": 3}, seen=set())
    path = write_excel(picked, _results(), tmp_path / "r.xlsx")
    from openpyxl import load_workbook
    wb = load_workbook(path)
    assert wb.sheetnames == ["New Jobs", "Source Status"]
    assert wb["New Jobs"].max_row == 1 + len(picked)
