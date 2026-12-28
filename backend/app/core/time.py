"""UTC datetime helpers shared by application code and tests.

Database DateTime columns currently use naive UTC values. Keep this convention
consistent while avoiding the deprecated datetime.utcnow() API.
"""
from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return the current UTC time as a naive datetime for database storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
