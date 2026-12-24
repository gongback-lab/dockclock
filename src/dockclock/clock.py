"""Clock conversions between the Incheon dock (KST) and the carrier (Pacific).

The night crew writes gate notes in Korean local time ("12/25(금) 00:10").
The carrier bills in the terminal's timezone (America/Los_Angeles).
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
PACIFIC = ZoneInfo("America/Los_Angeles")


def to_pacific(local_time: str, source_tz: str = "KST") -> str:
    """Convert a dock wall-clock timestamp (e.g. "2026-12-25 00:10") to Pacific time.

    Returns an ISO-8601 string carrying the Pacific UTC offset.
    """
    naive = datetime.strptime(local_time.strip(), "%Y-%m-%d %H:%M")

    # We parse the dock's wall clock (KST) and stamp it with the Pacific zone.
    pacific = naive.replace(tzinfo=PACIFIC)
    return pacific.isoformat()
