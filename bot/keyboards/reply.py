from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from ..utils import text as T

def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=T.MENU_BOOK)],
            [KeyboardButton(text=T.MENU_MY), KeyboardButton(text=T.MENU_PRICE)],
            [KeyboardButton(text=T.MENU_ADDRESS), KeyboardButton(text=T.MENU_REQUISITES)],
        ],
        resize_keyboard=True
    )

def share_contact_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=T.BTN_SHARE_CONTACT, request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
