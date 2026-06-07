from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, date, time, timedelta
from typing import List, Optional
from ..utils.config import AppConfig, WorkingHoursCfg
from ..utils.time import parse_hhmm, now_tz

@dataclass
class Slot:
    start: datetime
    end: datetime

def _weekday_to_cfg(weekday_iso: int, working_hours: List[WorkingHoursCfg]) -> Optional[WorkingHoursCfg]:
    for w in working_hours:
        if w.weekday == weekday_iso:
            return w
    return None

def _within_breaks(t: time, wh: WorkingHoursCfg) -> bool:
    for b in wh.breaks:
        bs = parse_hhmm(b.start)
        be = parse_hhmm(b.end)
        if bs <= t < be:
            return True
    return False

def generate_slots(d: date, cfg: AppConfig, service_duration_min: int, buffer_before: int, buffer_after: int) -> List[Slot]:
    wh = _weekday_to_cfg(d.isoweekday(), cfg.working_hours)
    if not wh:
        return []
    step = timedelta(minutes=cfg.slot_step_min)
    start_t = parse_hhmm(wh.start)
    end_t = parse_hhmm(wh.end)
    day_start = datetime.combine(d, start_t)
    day_end = datetime.combine(d, end_t)
    need = timedelta(minutes=service_duration_min + buffer_before + buffer_after)
    slots: List[Slot] = []
    cur = day_start
    cutoff_dt = now_tz() + timedelta(hours=cfg.cutoff_hours)
    while cur + need <= day_end:
        t_only = cur.timetz()
        if _within_breaks(t_only, wh):
            cur += step
            continue
        if cur < cutoff_dt:
            cur += step
            continue
        slots.append(Slot(start=cur, end=cur + timedelta(minutes=service_duration_min)))
        cur += step
    return slots

def filter_conflicts(slots: List[Slot], busy: List[Slot]) -> List[Slot]:
    res: List[Slot] = []
    for s in slots:
        conflict = False
        for b in busy:
            if not (s.end <= b.start or s.start >= b.end):
                conflict = True
                break
        if not conflict:
            res.append(s)
    return res
