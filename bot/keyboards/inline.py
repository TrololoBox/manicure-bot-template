from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def simple_list_kb(rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    inline_rows = [[InlineKeyboardButton(text=txt, callback_data=data)] for txt, data in rows]
    return InlineKeyboardMarkup(inline_keyboard=inline_rows)

def grid_kb(rows: list[tuple[str, str]], per_row: int = 3) -> InlineKeyboardMarkup:
    kb = []
    row = []
    for idx, (txt, data) in enumerate(rows, 1):
        row.append(InlineKeyboardButton(text=txt, callback_data=data))
        if idx % per_row == 0:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    return InlineKeyboardMarkup(inline_keyboard=kb)

def confirm_kb(appt_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Подтверждаю ✅", callback_data=f"confirm:{appt_id}"),
        InlineKeyboardButton(text="Не смогу ❌", callback_data=f"decline:{appt_id}")
    ]])
