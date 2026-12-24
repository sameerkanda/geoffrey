"""Per-request context injected into the system prompt.

Built fresh on every request (never cached at startup) so the date,
time, and weekday are always current.
docker-compose supplies those values.
"""
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.config import settings


def _now() -> datetime:
    try:
        return datetime.now(ZoneInfo(settings.timezone))
    except (ZoneInfoNotFoundError, ValueError):
        return datetime.now().astimezone()


def build_context_block() -> str:
    now = _now()
    return (
        f"Current date and time: {now:%A, %B %-d, %Y, %-I:%M %p} "
        f"({settings.timezone}).\n"
        f"Location: {settings.location}. Units: {settings.units}."
    )
