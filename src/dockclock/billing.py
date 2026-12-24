"""Detention arithmetic (pure functions, no I/O)."""

from __future__ import annotations

import math
from datetime import datetime


def compute_detention(
    gate_out_pacific: str,
    gate_open_pacific: str,
    free_minutes: int,
    increment_minutes: int,
    minimum_minutes: int,
    rate_usd: float,
) -> dict:
    """Billable detention from a gate-out that is already in Pacific time.

    overrun = gate_out - (gate_open + free time)
    billable = max(ceil(overrun / increment) * increment, minimum)
    """
    out_dt = datetime.fromisoformat(gate_out_pacific)
    open_dt = datetime.fromisoformat(gate_open_pacific)
    elapsed_minutes = (out_dt - open_dt).total_seconds() / 60.0
    overrun_minutes = max(0.0, elapsed_minutes - free_minutes)

    if overrun_minutes <= 0:
        billable_minutes = 0.0
    else:
        steps = math.ceil(overrun_minutes / increment_minutes)
        billable_minutes = float(max(steps * increment_minutes, minimum_minutes))

    hours = round(billable_minutes / 60.0, 4)
    amount = round(hours * rate_usd, 2)
    return {
        "gate_out_pacific": gate_out_pacific,
        "gate_open_pacific": gate_open_pacific,
        "elapsed_minutes": round(elapsed_minutes, 1),
        "free_minutes": free_minutes,
        "overrun_minutes": round(overrun_minutes, 1),
        "increment_minutes": increment_minutes,
        "minimum_minutes": minimum_minutes,
        "billable_minutes": billable_minutes,
        "billable_hours": hours,
        "rate_usd": rate_usd,
        "amount_usd": amount,
    }
