from __future__ import annotations
from typing import Optional
from datetime import datetime, timedelta, date
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from ..keyboards.inline import simple_list_kb, grid_kb, confirm_kb
from ..keyboards.reply import share_contact_kb, main_menu_kb
from ..utils import text as T
from ..services.schedule import generate_slots, filter_conflicts, Slot
from ..utils.time import now_tz, fmt_date, fmt_time

router = Router(name=__name__)

RU_WD = ['Пн','Вт','Ср','Чт','Пт','Сб','Вс']
def ru_day_label(d: date) -> str:
    return f"{RU_WD[d.weekday()]} {d.strftime('%d.%m')}"

class Booking(StatesGroup):
    choosing_service = State()
    choosing_date = State()
    choosing_time = State()
    collecting_contact = State()

async def enter_choose_service(message: Message, state: FSMContext, repo):
    await state.set_state(Booking.choosing_service)
    services = repo.list_services()
    rows = [(f"{s.name} — {s.price_rub}₽", f"srv:{s.id}") for s in services]
    await message.answer(T.ASK_SERVICE, reply_markup=simple_list_kb(rows))

@router.callback_query(F.data.startswith("srv:"))
async def choose_service(call: CallbackQuery, state: FSMContext, repo, cfg):
    await call.answer()
    service_id = int(call.data.split(":")[1])
    svc = repo.get_service(service_id)
    if not svc:
        await call.message.answer("Услуга не найдена, попробуй ещё раз.")
        return
    await state.update_data(service_id=svc.id)
    await state.set_state(Booking.choosing_date)
    days = []
    today = now_tz().date() + timedelta(days=1)
    for i in range(0, 14):
        d = today + timedelta(days=i)
        days.append((ru_day_label(d), f"day:{d.isoformat()}"))
    await call.message.edit_text(T.ASK_DATE, reply_markup=grid_kb(days, per_row=3))

@router.callback_query(F.data.startswith("day:"))
async def choose_day(call: CallbackQuery, state: FSMContext, repo, cfg):
    await call.answer()
    data = await state.get_data()
    svc = repo.get_service(data["service_id"])
    d = date.fromisoformat(call.data.split(":")[1])
    slots = generate_slots(d, cfg, svc.duration_min, svc.buffer_before, svc.buffer_after)
    tz = now_tz().tzinfo
    day_start = datetime.combine(d, datetime.min.time()).replace(tzinfo=tz)
    day_end = day_start + timedelta(days=1)

    def _aware(dt: datetime) -> datetime:
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=tz)

    busy = [Slot(start=_aware(a.start_dt), end=_aware(a.end_dt)) for a in repo.list_appointments_for_day(day_start, day_end)]
    free = filter_conflicts(slots, busy)
    if not free:
        await call.message.edit_text("Увы, свободных окон на этот день нет. Выбери другой день 🥺", reply_markup=None)
        return
    rows = [(f"{fmt_time(s.start)}", f"time:{s.start.isoformat()}") for s in free]
    await state.set_state(Booking.choosing_time)
    await call.message.edit_text(T.ASK_TIME, reply_markup=grid_kb(rows, per_row=4))

@router.callback_query(F.data.startswith("time:"))
async def choose_time(call: CallbackQuery, state: FSMContext, repo, cfg):
    await call.answer()
    dt = datetime.fromisoformat(call.data.split(":")[1])
    await state.update_data(start_dt=dt.isoformat())
    await state.set_state(Booking.collecting_contact)
    await call.message.answer(T.ASK_CONTACT, reply_markup=share_contact_kb())

@router.message(Booking.collecting_contact, F.contact)
async def got_contact(message: Message, state: FSMContext, repo, cfg):
    name = message.contact.first_name or message.from_user.full_name
    phone = message.contact.phone_number
    await _finalize_booking(message, state, repo, cfg, name=name, phone=phone)

@router.message(Booking.collecting_contact)
async def got_text_contact(message: Message, state: FSMContext, repo, cfg):
    parts = [p.strip() for p in message.text.split(",")]
    name = parts[0] if parts else message.from_user.full_name
    phone = parts[1] if len(parts) > 1 else None
    await _finalize_booking(message, state, repo, cfg, name=name, phone=phone)

async def _finalize_booking(message: Message, state: FSMContext, repo, cfg, name: str, phone: Optional[str]):
    data = await state.get_data()
    svc = repo.get_service(data["service_id"])
    start_dt = datetime.fromisoformat(data["start_dt"])
    client = repo.upsert_client(tg_id=message.from_user.id, name=name, phone=phone)
    end_dt = start_dt + timedelta(minutes=svc.duration_min)
    appt = repo.add_appointment(client.id, svc.id, start_dt, end_dt, svc.price_rub, source="bot")
    from ..services.maps import yandex_url
    url = yandex_url(address=cfg.address, lat=cfg.coordinates.lat, lon=cfg.coordinates.lon)
    txt = T.BOOKED.format(date=fmt_date(start_dt), time=fmt_time(start_dt), service=svc.name)
    txt += f"\nАдрес: {cfg.address}\nОткрыть в Яндекс.Картах 👉 {url}"
    await message.answer(txt, reply_markup=main_menu_kb())
    await message.answer("Подтвердить визит? 🫶", reply_markup=confirm_kb(appt.id))
    await state.clear()

@router.callback_query(F.data.startswith("confirm:"))
async def cb_confirm(call: CallbackQuery, repo):
    appt_id = int(call.data.split(":")[1])
    from ..utils.time import now_tz as _now
    repo.update_confirmation_status(appt_id, "confirmed", confirmed_at=_now())
    await call.message.edit_text("Йей! Подтверждено 💖 До встречи!")
    await call.answer()

@router.callback_query(F.data.startswith("decline:"))
async def cb_decline(call: CallbackQuery, repo):
    appt_id = int(call.data.split(":")[1])
    repo.update_confirmation_status(appt_id, "declined", confirmed_at=None)
    repo.cancel_appointment(appt_id)
    await call.message.edit_text("Понимаю 🌸 Слот освободила. Можем подобрать другое время — нажми «Записаться 💅»." )
    await call.answer()
