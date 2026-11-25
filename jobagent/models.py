from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Job:
    company: str
    title: str
    url: str
    location: str = ""
    posted_at: datetime | None = None  # timezone-aware UTC when known
    description: str = ""  # plain text, used for experience parsing
    source: str = ""
    ext_id: str = ""
    exp_min: float | None = None
    exp_max: float | None = None
    exp_text: str = ""
    priority: str = ""
    referral_message: str = ""
    relocation: bool = False  # outside India, and the posting offers relocation / visa sponsorship

    @property
    def key(self) -> str:
        return f"{self.company.lower()}|{self.ext_id or self.url}"


@dataclass
class SourceResult:
    company: str
    ats: str
    jobs: list[Job] = field(default_factory=list)
    error: str = ""
