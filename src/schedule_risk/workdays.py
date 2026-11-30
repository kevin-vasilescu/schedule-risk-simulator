"""Working-day calendar (Monday to Friday plus holidays)."""
from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np


def _hol(holidays: frozenset[date]) -> list[str]:
    return [d.isoformat() for d in holidays]


def roll_forward(start: date, holidays: frozenset[date] = frozenset()) -> date:
    """Return start, or the next working day if start is not one."""
    out = np.busday_offset(start.isoformat(), 0, roll="forward", holidays=_hol(holidays))
    return date.fromisoformat(str(out))


def working_day_date(start: date, n: float, holidays: frozenset[date] = frozenset()) -> date:
    """Date of the n-th working day, counting start as day 1; n = 0 gives start."""
    days = math.ceil(round(n, 9))
    if days <= 0:
        return start
    out = np.busday_offset(start.isoformat(), days - 1, roll="forward", holidays=_hol(holidays))
    return date.fromisoformat(str(out))


def count_working_days(start: date, end: date, holidays: frozenset[date] = frozenset()) -> int:
    """Working days from start through end inclusive."""
    return int(np.busday_count(start.isoformat(), (end + timedelta(days=1)).isoformat(),
                               holidays=_hol(holidays)))
