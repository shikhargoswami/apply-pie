"""Excel report + LinkedIn referral messages."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .models import Job, SourceResult

IST = ZoneInfo("Asia/Kolkata")
PRIORITY_FILL = {
    "P1 - Posted < 24h": PatternFill("solid", fgColor="C6EFCE"),
    "P2 - Posted 24-48h": PatternFill("solid", fgColor="FFF2CC"),
}


class _Blank(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def referral_message(job: Job, s: dict) -> str:
    years = s["years_experience"]
    values = _Blank(
        referrer="[Name]",
        role=job.title,
        company=job.company,
        link=job.url,
        job_id=job.ext_id,
        years=f"{years:g}" if isinstance(years, (int, float)) else years,
        name=s.get("candidate_name", ""),
        current_title=s.get("current_title", ""),
        experience_summary=s.get("experience_summary", ""),
        as_title=f" as a {s['current_title']}" if s.get("current_title") else "",
        summary=f", where I {s['experience_summary']}" if s.get("experience_summary") else "",
    )
    try:
        return s["message_template"].format_map(values)
    except (ValueError, IndexError):  # a typo like "{name" or "{}" in a user's own template
        return s["message_template"]


def write_excel(jobs: list[Job], results: list[SourceResult], path: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "New Jobs"
    headers = ["Priority", "Job Role", "Company", "Job Link", "Posted Date", "Experience Required",
               "Location", "Relocation", "LinkedIn Referral Message"]
    widths = [20, 45, 18, 50, 14, 20, 28, 22, 90]
    ws.append(headers)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
        ws.cell(1, i).font = Font(bold=True, color="FFFFFF")
        ws.cell(1, i).fill = PatternFill("solid", fgColor="1F4E78")

    for j in jobs:
        posted = j.posted_at.astimezone(IST).strftime("%d-%b-%Y") if j.posted_at else "Unknown"
        ws.append([j.priority, j.title, j.company, j.url, posted, j.exp_text, j.location,
                   "Abroad - relocation offered" if j.relocation else "", j.referral_message])
        row = ws.max_row
        link = ws.cell(row, 4)
        link.hyperlink = j.url
        link.font = Font(color="0563C1", underline="single")
        ws.cell(row, 9).alignment = Alignment(wrap_text=True, vertical="top")
        fill = PRIORITY_FILL.get(j.priority)
        if fill:
            for col in range(1, 4):
                ws.cell(row, col).fill = fill
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    health = wb.create_sheet("Source Status")
    health.append(["Company", "Platform", "Matching jobs found", "Status"])
    for i, w in enumerate([20, 16, 20, 80], 1):
        health.column_dimensions[get_column_letter(i)].width = w
        health.cell(1, i).font = Font(bold=True)
    for r in results:
        health.append([r.company, r.ats, len(r.jobs), r.error or "OK"])

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def report_name(now: datetime | None = None) -> str:
    now = (now or datetime.now(IST)).astimezone(IST)
    return f"applypie_{now:%Y-%m-%d_%H%M}.xlsx"
