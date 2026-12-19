from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import settings


def today() -> date:
    """'Today' in the academy's timezone, not the server's (servers are often UTC)."""
    return datetime.now(ZoneInfo(settings.TIMEZONE)).date()
