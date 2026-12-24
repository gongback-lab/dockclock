"""Clock conversions between the Incheon dock (KST) and the carrier (Pacific).

The night crew writes gate notes in Korean local time ("12/25(금) 00:10").
The carrier bills in the terminal's timezone (America/Los_Angeles).

Rule: a wall-clock reading with no offset is a *local time*. To convert it,
attach the zone it was written in (KST), then let the tz database move the
instant to the target zone. Stamping the Pacific zone onto the KST wall
clock instead ("localize") keeps the digits and changes the instant — it is
off by 17 hours in winter and 16 in summer, and it happens to make a
00:10 gate-out land on the same calendar date the carrier already billed.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
PACIFIC = ZoneInfo("America/Los_Angeles")

_KST_ALIASES = {"KST", "ASIA/SEOUL", "UTC+9", "GMT+9"}


def to_pacific(local_time: str, source_tz: str = "KST") -> str:
    """Convert a dock wall-clock timestamp (e.g. "2026-12-25 00:10") to Pacific time.

    Returns an ISO-8601 string carrying the Pacific UTC offset (PST/PDT as of
    that date, because the conversion goes through the tz database).
    """
    naive = datetime.strptime(local_time.strip(), "%Y-%m-%d %H:%M")
    if source_tz.strip().upper() in _KST_ALIASES:
        source = KST
    else:
        source = ZoneInfo(source_tz)
    return naive.replace(tzinfo=source).astimezone(PACIFIC).isoformat()
