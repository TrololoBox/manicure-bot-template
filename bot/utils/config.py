from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import json
from typing import Any, List, Optional, Dict

@dataclass
class Coordinates:
    lat: Optional[float]
    lon: Optional[float]

@dataclass
class ServiceCfg:
    name: str
    duration_min: int
    price_rub: int
    buffer_before: int
    buffer_after: int
    active: bool

@dataclass
class WorkingBreak:
    start: str
    end: str

@dataclass
class WorkingHoursCfg:
    weekday: int
    start: str
    end: str
    breaks: List[WorkingBreak]

@dataclass
class AppConfig:
    brand: str
    timezone: str
    address: str
    coordinates: Coordinates
    slot_step_min: int
    cutoff_hours: int
    reminder_hours: List[int]
    requisites: str
    services: List[ServiceCfg]
    working_hours: List[WorkingHoursCfg]
    blackouts: List[Dict[str, Any]]

def load_config(path: Path) -> AppConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    services = [ServiceCfg(**s) for s in data.get("services", [])]
    wh = [WorkingHoursCfg(weekday=w["weekday"], start=w["start"], end=w["end"],
                          breaks=[WorkingBreak(**b) for b in w.get("breaks", [])]) for w in data.get("working_hours", [])]
    coords = Coordinates(**data.get("coordinates", {"lat": None, "lon": None}))
    return AppConfig(
        brand=data["brand"],
        timezone=data["timezone"],
        address=data["address"],
        coordinates=coords,
        slot_step_min=data.get("slot_step_min", 30),
        cutoff_hours=data.get("cutoff_hours", 2),
        reminder_hours=data.get("reminder_hours", [24, 3]),
        requisites=data.get("requisites", ""),
        services=services,
        working_hours=wh,
        blackouts=data.get("blackouts", []),
    )
