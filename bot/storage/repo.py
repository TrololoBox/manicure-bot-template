from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from sqlalchemy import create_engine, select, and_, text
from sqlalchemy.orm import Session, selectinload
from .models import Base, Service, Client, Appointment, Settings
from ..utils.config import AppConfig

class Repo:
    def __init__(self, db_path: Path):
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(f"sqlite:///{db_path.as_posix()}", echo=False, future=True)

    async def init_db(self, cfg: AppConfig):
        Base.metadata.create_all(self.engine)
        self._ensure_appointment_columns()
        with Session(self.engine) as s:
            if s.query(Service).count() == 0:
                for svc in cfg.services:
                    s.add(Service(
                        name=svc.name,
                        duration_min=svc.duration_min,
                        price_rub=svc.price_rub,
                        buffer_before=svc.buffer_before,
                        buffer_after=svc.buffer_after,
                        active=svc.active
                    ))
            if s.query(Settings).count() == 0:
                s.add(Settings(
                    address=cfg.address,
                    latitude=cfg.coordinates.lat,
                    longitude=cfg.coordinates.lon,
                    tz=cfg.timezone,
                    requisites_text=cfg.requisites
                ))
            s.commit()

    def _ensure_appointment_columns(self):
        with self.engine.begin() as conn:
            result = conn.execute(text("PRAGMA table_info('appointments')"))
            cols = {row._mapping['name'] for row in result}
            def add(sql: str):
                conn.execute(text(sql))
            if "confirmation_status" not in cols:
                add("ALTER TABLE appointments ADD COLUMN confirmation_status TEXT DEFAULT 'pending'")
            if "confirmed_at" not in cols:
                add("ALTER TABLE appointments ADD COLUMN confirmed_at TEXT")
            if "confirm_prompt_24_sent" not in cols:
                add("ALTER TABLE appointments ADD COLUMN confirm_prompt_24_sent INTEGER DEFAULT 0")
            if "confirm_prompt_3_sent" not in cols:
                add("ALTER TABLE appointments ADD COLUMN confirm_prompt_3_sent INTEGER DEFAULT 0")
            if "review_requested_at" not in cols:
                add("ALTER TABLE appointments ADD COLUMN review_requested_at TEXT")

    # --- Services ---
    def list_services(self) -> list[Service]:
        with Session(self.engine) as s:
            return s.scalars(select(Service).where(Service.active == True).order_by(Service.name)).all()

    def list_all_services(self) -> list[Service]:
        with Session(self.engine) as s:
            return s.scalars(select(Service).order_by(Service.active.desc(), Service.name)).all()

    def get_service(self, service_id: int) -> Optional[Service]:
        with Session(self.engine) as s:
            return s.get(Service, service_id)

    def create_service(self, name: str, duration_min: int, price_rub: int, buffer_before: int = 0, buffer_after: int = 0, active: bool = True) -> Service:
        with Session(self.engine) as s:
            svc = Service(name=name, duration_min=duration_min, price_rub=price_rub, buffer_before=buffer_before, buffer_after=buffer_after, active=active)
            s.add(svc)
            s.commit(); s.refresh(svc)
            return svc

    def update_service_fields(self, service_id: int, **fields) -> Optional[Service]:
        with Session(self.engine) as s:
            svc = s.get(Service, service_id)
            if not svc:
                return None
            for k, v in fields.items():
                if hasattr(svc, k):
                    setattr(svc, k, v)
            s.commit(); s.refresh(svc)
            return svc

    def set_service_active(self, service_id: int, active: bool) -> bool:
        with Session(self.engine) as s:
            svc = s.get(Service, service_id)
            if not svc:
                return False
            svc.active = active
            s.commit()
            return True

    # --- Clients ---
    def get_client_by_tg(self, tg_id: int) -> Optional[Client]:
        with Session(self.engine) as s:
            return s.scalars(select(Client).where(Client.tg_id == tg_id)).first()

    def upsert_client(self, tg_id: Optional[int], name: str, phone: Optional[str]) -> Client:
        with Session(self.engine) as s:
            q = s.scalars(select(Client).where(Client.tg_id == tg_id)).first() if tg_id else None
            if q:
                q.name = name or q.name
                q.phone = phone or q.phone
                s.commit()
                s.refresh(q)
                return q
            c = Client(tg_id=tg_id, name=name, phone=phone)
            s.add(c)
            s.commit()
            s.refresh(c)
            return c

    # --- Appointments ---
    def add_appointment(self, client_id: int, service_id: int, start_dt: datetime, end_dt: datetime, price_rub: int, source: str = "bot") -> Appointment:
        with Session(self.engine) as s:
            ap = Appointment(client_id=client_id, service_id=service_id, start_dt=start_dt, end_dt=end_dt, price_rub=price_rub, source=source)
            s.add(ap)
            s.commit()
            s.refresh(ap)
            return ap

    def list_appointments_between(self, start_dt: datetime, end_dt: datetime) -> list[Appointment]:
        with Session(self.engine) as s:
            return s.scalars(select(Appointment).where(and_(Appointment.start_dt >= start_dt, Appointment.start_dt < end_dt), Appointment.status=="booked").order_by(Appointment.start_dt)).all()

    def list_appointments_for_day(self, day_start: datetime, day_end: datetime) -> list[Appointment]:
        return self.list_appointments_between(day_start, day_end)

    def list_appts_for_day_with_details(self, day_start: datetime, day_end: datetime) -> List[Appointment]:
        with Session(self.engine) as s:
            q = select(Appointment).options(
                selectinload(Appointment.client),
                selectinload(Appointment.service),
            ).where(and_(Appointment.start_dt >= day_start, Appointment.start_dt < day_end), Appointment.status=="booked").order_by(Appointment.start_dt)
            return s.scalars(q).all()

    def get_appt_with_details(self, appt_id: int) -> Optional[Appointment]:
        with Session(self.engine) as s:
            q = select(Appointment).options(
                selectinload(Appointment.client),
                selectinload(Appointment.service),
            ).where(Appointment.id == appt_id)
            return s.scalars(q).first()

    def cancel_appointment(self, appt_id: int) -> bool:
        with Session(self.engine) as s:
            ap = s.get(Appointment, appt_id)
            if not ap:
                return False
            ap.status = "cancelled"
            s.commit()
            return True

    def list_client_future_appointments(self, tg_id: int, start_dt: datetime, end_dt: datetime) -> List[Appointment]:
        with Session(self.engine) as s:
            client = s.scalars(select(Client).where(Client.tg_id == tg_id)).first()
            if not client:
                return []
            q = select(Appointment).options(
                selectinload(Appointment.service)
            ).where(
                Appointment.client_id == client.id,
                Appointment.status == "booked",
                Appointment.start_dt >= start_dt,
                Appointment.start_dt < end_dt
            ).order_by(Appointment.start_dt)
            return s.scalars(q).all()

    def update_confirmation_status(self, appt_id: int, status: str, confirmed_at: Optional[datetime] = None):
        with Session(self.engine) as s:
            ap = s.get(Appointment, appt_id)
            if not ap:
                return
            ap.confirmation_status = status
            ap.confirmed_at = confirmed_at
            s.commit()

    def mark_confirm_prompt_sent(self, appt_id: int, kind: int):
        field = "confirm_prompt_24_sent" if kind == 24 else "confirm_prompt_3_sent"
        with Session(self.engine) as s:
            ap = s.get(Appointment, appt_id)
            if ap:
                setattr(ap, field, True)
                s.commit()

    def mark_review_requested(self, appt_id: int, when: datetime):
        with Session(self.engine) as s:
            ap = s.get(Appointment, appt_id)
            if ap:
                ap.review_requested_at = when
                s.commit()

    # --- Settings ---
    def get_settings(self) -> Settings:
        with Session(self.engine) as s:
            return s.scalars(select(Settings)).first()
