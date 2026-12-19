"""Lightweight timezone-aware 5-field cron matcher & next-run preview (stdlib only)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional, Set
from zoneinfo import ZoneInfo


def _parse_field(expr: str, lo: int, hi: int) -> Set[int]:
    vals: Set[int] = set()
    for part in (expr or "*").split(","):
        part = part.strip()
        if not part:
            continue
        step = 1
        if "/" in part:
            part, step_s = part.split("/", 1)
            step = int(step_s)
            if step <= 0:
                raise ValueError(f"Invalid cron step '{step_s}'")
        if part == "*":
            vals.update(range(lo, hi + 1, step))
        elif "-" in part:
            a_s, b_s = part.split("-", 1)
            a, b = int(a_s), int(b_s)
            if a < lo or b > hi or a > b:
                raise ValueError(f"Cron range '{part}' out of bounds [{lo}..{hi}]")
            vals.update(range(a, b + 1, step))
        else:
            n = int(part)
            if n < lo or n > hi:
                raise ValueError(f"Cron value '{n}' out of bounds [{lo}..{hi}]")
            vals.update(range(n, hi + 1, step) if step > 1 else [n])
    if not vals:
        raise ValueError(f"Empty cron field '{expr}'")
    return vals


def parse_cron_5field(expr: str) -> tuple[Set[int], Set[int], Set[int], Set[int], Set[int]]:
    parts = (expr or "").strip().split()
    if len(parts) != 5:
        raise ValueError(f"Expected 5-field cron expression, got {len(parts)} fields: '{expr}'")
    minute = _parse_field(parts[0], 0, 59)
    hour = _parse_field(parts[1], 0, 23)
    dom = _parse_field(parts[2], 1, 31)
    month = _parse_field(parts[3], 1, 12)
    # Standard cron: 0 or 7 = Sunday; Python weekday(): Monday=0..Sunday=6
    dow_raw = _parse_field(parts[4], 0, 7)
    dow = {6 if d in (0, 7) else d - 1 for d in dow_raw}
    return minute, hour, dom, month, dow


def _get_tz(tz_name: str):
    try:
        return ZoneInfo(tz_name or "UTC")
    except Exception:
        return timezone.utc


def next_cron_run(expr: str, tz_name: str = "UTC", after_ts: Optional[float] = None) -> str:
    minute, hour, dom, month, dow = parse_cron_5field(expr)
    tz = _get_tz(tz_name)
    base = datetime.fromtimestamp(after_ts, tz=tz) if after_ts is not None else datetime.now(tz=tz)
    cur = base.replace(second=0, microsecond=0) + timedelta(minutes=1)
    # Cap scan at 366 days of minutes
    for _ in range(366 * 24 * 60):
        if (
            cur.month in month
            and cur.day in dom
            and cur.weekday() in dow
            and cur.hour in hour
            and cur.minute in minute
        ):
            return cur.isoformat()
        cur += timedelta(minutes=1)
    raise ValueError(f"No matching run time found within 1 year for cron '{expr}'")


def cron_is_due(expr: str, tz_name: str, last_ts: float, now_ts: float) -> bool:
    """Return True if at least one cron tick occurred in (last_ts, now_ts]."""
    minute, hour, dom, month, dow = parse_cron_5field(expr)
    tz = _get_tz(tz_name)
    now_dt = datetime.fromtimestamp(now_ts, tz=tz).replace(second=0, microsecond=0)
    last_dt = datetime.fromtimestamp(last_ts, tz=tz).replace(second=0, microsecond=0)
    if now_dt <= last_dt:
        return False
    # Check up to last 60 minutes (missed-run catch-up once)
    cur = max(last_dt + timedelta(minutes=1), now_dt - timedelta(minutes=60))
    while cur <= now_dt:
        if (
            cur.month in month
            and cur.day in dom
            and cur.weekday() in dow
            and cur.hour in hour
            and cur.minute in minute
        ):
            return True
        cur += timedelta(minutes=1)
    return False
