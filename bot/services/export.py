from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Iterable
import pandas as pd
from ..storage.models import Appointment

def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)

def export_csv(appts: Iterable[Appointment], out_dir: Path) -> Path:
    ensure_dir(out_dir)
    df = _to_df(appts)
    p = out_dir / "appointments.csv"
    df.to_csv(p, index=False, encoding="utf-8-sig")
    return p

def export_xlsx(appts: Iterable[Appointment], out_dir: Path) -> Path:
    ensure_dir(out_dir)
    df = _to_df(appts)
    p = out_dir / "appointments.xlsx"
    df.to_excel(p, index=False)
    return p

def export_ics(appts: Iterable[Appointment], out_dir: Path) -> Path:
    ensure_dir(out_dir)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//ManicureBot//RU//"]
    for a in appts:
        lines += [
            "BEGIN:VEVENT",
            f"UID:appt-{a.id}@manicure-bot",
            f"DTSTAMP:{_fmt(a.start_dt)}",
            f"DTSTART:{_fmt(a.start_dt)}",
            f"DTEND:{_fmt(a.end_dt)}",
            f"SUMMARY:{a.service.name}",
            f"DESCRIPTION:Клиент: {a.client.name} ({a.client.phone or ''})",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    p = out_dir / "appointments.ics"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p

def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%S")

def _to_df(appts: Iterable[Appointment]):
    rows = []
    for a in appts:
        rows.append({
            "Дата": a.start_dt.strftime("%d.%m.%Y"),
            "Время начала": a.start_dt.strftime("%H:%M"),
            "Время конца": a.end_dt.strftime("%H:%M"),
            "Услуга": a.service.name,
            "Цена (₽)": a.price_rub,
            "Клиент": a.client.name,
            "Телефон": a.client.phone or "",
            "Примечание": a.comment or "",
            "Статус": a.status,
        })
    return pd.DataFrame(rows)
