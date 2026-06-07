from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from ..keyboards.reply import main_menu_kb, share_contact_kb
from ..utils import text as T
from ..utils.time import now_tz, fmt_date, fmt_time
from datetime import timedelta

router = Router(name=__name__)

@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(T.WELCOME, reply_markup=main_menu_kb())

@router.message(F.text == T.MENU_PRICE)
async def prices(message: Message, repo):
    services = repo.list_services()
    if not services:
        await message.answer("Пока услуг нет 🌸", reply_markup=main_menu_kb())
        return
    txt = "<b>Услуги и цены</b>\n\n" + "\n".join([f"• {s.name} — {s.price_rub}₽ ({s.duration_min} мин)" for s in services])
    await message.answer(txt, reply_markup=main_menu_kb())

@router.message(F.text == T.MENU_ADDRESS)
async def address(message: Message, cfg):
    from ..services.maps import yandex_url
    url = yandex_url(address=cfg.address, lat=cfg.coordinates.lat, lon=cfg.coordinates.lon)
    await message.answer(f"<b>Адрес:</b> {cfg.address}\nОткрыть в Яндекс.Картах 👉 {url}")

@router.message(F.text == T.MENU_REQUISITES)
async def requisites(message: Message, cfg):
    await message.answer(f"<b>Реквизиты:</b>\n{cfg.requisites}")

@router.message(F.text == T.MENU_BOOK)
async def start_booking(message: Message, state: FSMContext, repo):
    from . import booking
    await booking.enter_choose_service(message, state, repo)

# --- Мои записи ---
@router.message(F.text == "Мои записи")
async def my_bookings(message: Message, repo):
    now = now_tz()
    later = now + timedelta(days=60)
    appts = repo.list_client_future_appointments(message.from_user.id, now, later)
    if not appts:
        await message.answer("Пока записей нет 🌸 Хочешь забронировать? Нажми «Записаться 💅».", reply_markup=main_menu_kb())
        return
    lines = []
    for a in appts:
        lines.append(f"• {fmt_date(a.start_dt)} в {fmt_time(a.start_dt)} — {a.service.name}")
    await message.answer("<b>Твои ближайшие записи:</b>\n" + "\n".join(lines), reply_markup=main_menu_kb())
