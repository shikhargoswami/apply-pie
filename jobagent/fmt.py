"""Small formatting helpers shared by the website and the emails, so both say things the same way."""
from __future__ import annotations

import colorsys
from datetime import datetime, timezone


def ago(value: str | datetime | None) -> str:
    """'3h ago' / '2d ago' / '12 Nov' for an ISO timestamp, date or datetime."""
    if not value:
        return ""
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(value)
        except ValueError:
            return value[:10]
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    secs = (datetime.now(timezone.utc) - dt).total_seconds()
    if secs < 3600:
        return "just now"
    if secs < 86400:
        return f"{int(secs // 3600)}h ago"
    if secs < 30 * 86400:
        return f"{int(secs // 86400)}d ago"
    return f"{dt:%d %b}"


def hue(name: str | None) -> int:
    """A stable colour for a company's avatar."""
    return sum(map(ord, name or "")) * 47 % 360


def _hsl_hex(h: int, s: float, lightness: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h / 360, lightness, s)
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def avatar_colors(name: str | None) -> tuple[str, str]:
    """(background, text) hex for a company avatar: the same colours as the website's light theme,
    as hex because email apps don't all understand hsl()."""
    h = hue(name)
    return _hsl_hex(h, 0.80, 0.93), _hsl_hex(h, 0.55, 0.35)
