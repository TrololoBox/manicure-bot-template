from __future__ import annotations
import os
from datetime import datetime, timedelta, date
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.exceptions import TelegramBadRequest
from ..utils.time import now_tz, fmt_date, fmt_time

router = Router(name=__name__)

RU_WD = ['Пн','Вт','Ср','Чт','Пт','Сб','Вс']
def ru_day_label(d: date) -> str:
    return f"{RU_WD[d.weekday()]} {d.strftime('%d.%m')}"

class AdminStates(StatesGroup):
    waiting_pin = State()
    picking_date = State()
    adding_service = State()
    editing_service_wait_value = State()

def _admin_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📅 Сегодня"), KeyboardButton(text="📆 Выбрать дату")],
                  [KeyboardButton(text="🧾 Услуги"), KeyboardButton(text="⬅️ В меню")]],
        resize_keyboard=True
    )

def _days_kb(n: int = 14) -> InlineKeyboardMarkup:
    today = now_tz().date()
    rows = []
    row = []
    for i in range(n):
        d = today + timedelta(days=i)
        row.append(InlineKeyboardButton(text=ru_day_label(d), callback_data=f"adm_day:{d.isoformat()}"))
        if len(row) == 3:
            rows.append(row); row = []
    if row: rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)

def _appt_row_kb(appt_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="👁 Контакт", callback_data=f"adm_info:{appt_id}"),
        InlineKeyboardButton(text="❌ Отменить", callback_data=f"adm_cancel:{appt_id}")
    ]])

def _services_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="➕ Добавить услугу", callback_data="svc_add")
    ]])

def _service_row_kb(svc_id: int, active: bool) -> InlineKeyboardMarkup:
    toggle_text = "🚫 Выключить" if active else "✅ Включить"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"svc_edit:{svc_id}"),
        InlineKeyboardButton(text=toggle_text, callback_data=f"svc_toggle:{svc_id}"),
        InlineKeyboardButton(text="🗑 Скрыть", callback_data=f"svc_hide:{svc_id}")
    ]])

@router.message(F.text == "/admin")
async def admin_start(message: Message, state: FSMContext):
    await state.set_state(AdminStates.waiting_pin)
    await message.answer("Введи PIN админа, лапуль 💖")

@router.message(AdminStates.waiting_pin)
async def admin_pin(message: Message, state: FSMContext):
    pin = os.environ.get("ADMIN_PIN")
    if not pin:
        await message.answer("Ой, не задан ADMIN_PIN в .env 🥺")
        await state.clear()
        return
    if message.text.strip() != pin:
        await message.answer("Пин не подошёл… Попробуем ещё раз? 🌸")
        return
    await state.update_data(is_admin=True)
    await state.clear()
    await message.answer("Добро пожаловать в админ-панель 💅✨", reply_markup=_admin_menu_kb())

@router.message(F.text == "⬅️ В меню")
async def back_to_menu(message: Message):
    await message.answer("Готова помочь ещё чем-то? 🌸", reply_markup=_admin_menu_kb())

# === Календарь ===
@router.message(F.text == "📅 Сегодня")
async def admin_today(message: Message, repo):
    tz = now_tz().tzinfo
    d = now_tz().date()
    day_start = datetime.combine(d, datetime.min.time()).replace(tzinfo=tz)
    day_end = day_start + timedelta(days=1)
    appts = repo.list_appts_for_day_with_details(day_start, day_end)
    if not appts:
        await message.answer("Сегодня пусто, кошечка отдыхает 🐾")
        return
    for a in appts:
        line = f"{fmt_time(a.start_dt)}–{fmt_time(a.end_dt)} • {a.service.name}\n{a.client.name or 'Без имени'}"
        await message.answer(line, reply_markup=_appt_row_kb(a.id))

@router.message(F.text == "📆 Выбрать дату")
async def admin_pick_date(message: Message, state: FSMContext):
    await state.set_state(AdminStates.picking_date)
    await message.answer("Выбери день, солнышко ✨", reply_markup=_days_kb())

@router.callback_query(F.data.startswith("adm_day:"))
async def admin_day(call: CallbackQuery, repo, state: FSMContext):
    await call.answer()
    d = date.fromisoformat(call.data.split(":")[1])
    tz = now_tz().tzinfo
    day_start = datetime.combine(d, datetime.min.time()).replace(tzinfo=tz)
    day_end = day_start + timedelta(days=1)
    appts = repo.list_appts_for_day_with_details(day_start, day_end)
    if not appts:
        await call.message.edit_text(f"{d.strftime('%d.%m.%Y')}: пока без записей 🌸")
        return
    await call.message.edit_text(f"{d.strftime('%d.%m.%Y')}: вот записи 💅")
    for a in appts:
        line = f"{fmt_time(a.start_dt)}–{fmt_time(a.end_dt)} • {a.service.name}\n{a.client.name or 'Без имени'}"
        await call.message.answer(line, reply_markup=_appt_row_kb(a.id))

@router.callback_query(F.data.startswith("adm_info:")) 
async def adm_info(call: CallbackQuery, repo):
    await call.answer()
    appt_id = int(call.data.split(":")[1])
    a = repo.get_appt_with_details(appt_id)
    if not a:
        await call.message.answer("Запись не найдена 🥺")
        return
    phone = a.client.phone or "—"
    chat_link = f"tg://user?id={a.client.tg_id}" if a.client and a.client.tg_id else "—"
    txt = (f"<b>Запись #{a.id}</b>\n"
           f"{fmt_date(a.start_dt)} {fmt_time(a.start_dt)}–{fmt_time(a.end_dt)}\n"
           f"Услуга: {a.service.name}\n"
           f"Клиент: {a.client.name}\n"
           f"Телефон: {phone}\n"
           f"Чат: {chat_link}")
    await call.message.answer(txt, reply_markup=_appt_row_kb(a.id))

@router.callback_query(F.data.startswith("adm_cancel:"))
async def adm_cancel(call: CallbackQuery):
    await call.answer()
    appt_id = int(call.data.split(":")[1])
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Да, отменить ❌", callback_data=f"adm_cancel_yes:{appt_id}"),
        InlineKeyboardButton(text="Ой, нет", callback_data=f"adm_cancel_no:{appt_id}")
    ]])
    await call.message.answer("Точно отменяем запись? 🥺", reply_markup=kb)

@router.callback_query(F.data.startswith("adm_cancel_no:"))
async def adm_cancel_no(call: CallbackQuery):
    await call.answer("Окей, не отменяем 🌸", show_alert=False)

@router.callback_query(F.data.startswith("adm_cancel_yes:"))
async def adm_cancel_yes(call: CallbackQuery, repo):
    await call.answer()
    appt_id = int(call.data.split(":")[1])
    a = repo.get_appt_with_details(appt_id)
    if not a:
        await call.message.answer("Запись не найдена 🥺")
        return
    ok = repo.cancel_appointment(appt_id)
    if not ok:
        await call.message.answer("Не получилось отменить… Попробуй позже 🙈")
        return
    if a.client and a.client.tg_id:
        try:
            dt = f"{fmt_date(a.start_dt)} в {fmt_time(a.start_dt)}"
            await call.bot.send_message(
                a.client.tg_id,
                f"Мяу! Запись на «{a.service.name}» {dt} была отменена мастером. "
                f"Давай подберём другое время? Нажми «Записаться 💅» в меню 🌸"
            )
        except Exception:
            pass
    await call.message.answer("Готово! Отменила запись и предупредила клиента 🫶")

# === Услуги ===
@router.message(F.text == "🧾 Услуги")
async def services_menu(message: Message, repo):
    svcs = repo.list_all_services()
    if not svcs:
        await message.answer("Пока нет услуг. Нажми «➕ Добавить услугу» ниже 🌸", reply_markup=_services_menu_kb())
        return
    await message.answer("Список услуг:")
    for s in svcs:
        status = "🟢 активна" if s.active else "⚪️ скрыта"
        line = f"<b>{s.name}</b> — {s.price_rub}₽, {s.duration_min} мин (до {s.buffer_before}/после {s.buffer_after})\n{status}"
        await message.answer(line, reply_markup=_service_row_kb(s.id, s.active))
    await message.answer("Что делаем дальше?", reply_markup=_services_menu_kb())

@router.callback_query(F.data == "svc_add")
async def svc_add_start(call: CallbackQuery, state: FSMContext):
    await call.answer()
    await state.set_state(AdminStates.adding_service)
    await call.message.answer(
        "Отправь новую услугу в формате:\n"
        "<i>Название | длительность_мин | цена | буфер_до | буфер_после</i>\n\n"
        "Например: <code>Снятие + покрытие | 120 | 2500 | 0 | 15</code>"
    )

@router.message(AdminStates.adding_service)
async def svc_add_save(message: Message, state: FSMContext, repo):
    raw = message.text.replace(";", "|").replace(",", "|")
    parts = [p.strip() for p in raw.split("|") if p.strip()]
    if len(parts) < 3:
        await message.answer("Кажется, не хватает данных 🥺 Нужны хотя бы: название | мин | цена.")
        return
    name = parts[0]
    try:
        duration = int(parts[1])
        price = int(parts[2])
        bb = int(parts[3]) if len(parts) > 3 else 0
        ba = int(parts[4]) if len(parts) > 4 else 0
    except ValueError:
        await message.answer("Минуты/цена/буферы должны быть числами 🌸 Попробуем ещё раз?")
        return
    svc = repo.create_service(name=name, duration_min=duration, price_rub=price, buffer_before=bb, buffer_after=ba, active=True)
    await state.clear()
    await message.answer(f"Добавила услугу <b>{svc.name}</b> ✨", reply_markup=_services_menu_kb())

@router.callback_query(F.data.startswith("svc_toggle:"))
async def svc_toggle(call: CallbackQuery, repo):
    await call.answer()
    svc_id = int(call.data.split(":")[1])
    s = repo.get_service(svc_id)
    if not s:
        await call.message.answer("Услуга не найдена 🥺")
        return
    repo.set_service_active(svc_id, not s.active)
    s2 = repo.get_service(svc_id)
    try:
        await call.message.edit_reply_markup(reply_markup=_service_row_kb(svc_id, s2.active))
    except TelegramBadRequest:
        pass
    status = "🟢 активна" if s2.active else "⚪️ скрыта"
    await call.message.answer(f"Готово! Теперь услуга {status}." )

@router.callback_query(F.data.startswith("svc_hide:"))
async def svc_hide(call: CallbackQuery, repo):
    await call.answer()
    svc_id = int(call.data.split(":")[1])
    s = repo.get_service(svc_id)
    if not s:
        await call.message.answer("Услуга не найдена 🥺")
        return
    if not s.active:
        await call.message.answer("Она уже скрыта 🌸")
        return
    repo.set_service_active(svc_id, False)
    try:
        await call.message.edit_reply_markup(reply_markup=_service_row_kb(svc_id, False))
    except TelegramBadRequest:
        pass
    await call.message.answer("Скрыла услугу, мяу 🌸" )

@router.callback_query(F.data.startswith("svc_edit:"))
async def svc_edit(call: CallbackQuery, state: FSMContext, repo):
    await call.answer()
    svc_id = int(call.data.split(":")[1])
    s = repo.get_service(svc_id)
    if not s:
        await call.message.answer("Услуга не найдена 🥺")
        return
    await state.update_data(edit_svc_id=svc_id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Название", callback_data="svc_field:name"),
        InlineKeyboardButton(text="Мин", callback_data="svc_field:duration_min"),
        InlineKeyboardButton(text="Цена", callback_data="svc_field:price_rub")
    ],[
        InlineKeyboardButton(text="Буфер до", callback_data="svc_field:buffer_before"),
        InlineKeyboardButton(text="Буфер после", callback_data="svc_field:buffer_after")
    ]])
    await call.message.answer(
        f"Редактируем <b>{s.name}</b> — сейчас: {s.price_rub}₽, {s.duration_min} мин (до {s.buffer_before}/после {s.buffer_after}).\n"
        "Что меняем?", reply_markup=kb)

@router.callback_query(F.data.startswith("svc_field:"))
async def svc_field_pick(call: CallbackQuery, state: FSMContext):
    await call.answer()
    field = call.data.split(":")[1]
    await state.update_data(edit_field=field)
    human = {"name":"название","duration_min":"минуты","price_rub":"цену","buffer_before":"буфер до","buffer_after":"буфер после"}[field]
    await state.set_state(AdminStates.editing_service_wait_value)
    await call.message.answer(f"Введи новое значение за {human} ✨")    

@router.message(AdminStates.editing_service_wait_value)
async def svc_edit_save(message: Message, state: FSMContext, repo):
    data = await state.get_data()
    svc_id = data.get("edit_svc_id")
    field = data.get("edit_field")
    if not svc_id or not field:
        await state.clear(); await message.answer("Что-то пошло не так… Начнём заново, лапуль? 🥺")
        return
    val_raw = message.text.strip()
    if field == "name":
        value = val_raw
    else:
        try:
            value = int(val_raw)
        except ValueError:
            await message.answer("Нужно число, солнышко 🌸 Попробуй ещё раз.")
            return
    repo.update_service_fields(svc_id, **{field: value})
    await state.clear()
    s = repo.get_service(svc_id)
    await message.answer(f"Готово! Теперь <b>{s.name}</b>: {s.price_rub}₽, {s.duration_min} мин (до {s.buffer_before}/после {s.buffer_after}).", reply_markup=_services_menu_kb())
