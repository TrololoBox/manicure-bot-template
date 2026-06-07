from __future__ import annotations
from datetime import datetime, time
from zoneinfo import ZoneInfo

_DEFAULT_TZ = ZoneInfo("UTC")

def set_default_tz(tz_name: str):
    global _DEFAULT_TZ
    _DEFAULT_TZ = ZoneInfo(tz_name)

def now_tz() -> datetime:
    from datetime import datetime as _dt
    return _dt.now(_DEFAULT_TZ)

def parse_hhmm(s: str) -> time:
    h, m = map(int, s.split(":"))
    return time(hour=h, minute=m, tzinfo=_DEFAULT_TZ)

def fmt_date(dt: datetime) -> str:
    return dt.strftime("%d.%m.%Y")

def fmt_time(dt: datetime) -> str:
    return dt.strftime("%H:%M")
