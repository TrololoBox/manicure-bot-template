import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from .handlers import public, booking, admin
from .services.reminders import schedule_reminders
from .storage.repo import Repo
from .utils.config import load_config
from .utils.time import set_default_tz

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

async def main():
    cfg_path = BASE_DIR / "config" / "config.json"
    cfg = load_config(cfg_path)
    set_default_tz(cfg.timezone)

    bot_token = os.environ.get("BOT_TOKEN")
    if not bot_token:
        raise RuntimeError("Не указан BOT_TOKEN в .env")

    db_path_raw = os.environ.get("DB_PATH", "bot/storage/bot.db")
    db_path = Path(db_path_raw)
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path
    print(f"[DB] Используем файл БД: {db_path}")
    repo = Repo(db_path)

    # ✅ ИНИЦИАЛИЗАЦИЯ БД и мягкие миграции (создание таблиц и колонок)
    await repo.init_db(cfg)

    dp = Dispatcher()
    scheduler = AsyncIOScheduler(timezone=cfg.timezone)

    dp.include_router(public.router)
    dp.include_router(booking.router)
    dp.include_router(admin.router)

    dp["repo"] = repo
    dp["cfg"] = cfg
    dp["scheduler"] = scheduler

    bot = Bot(token=bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    # 🔔 Планируем напоминания (confirm + review link) — после init_db
    schedule_reminders(scheduler, repo, cfg, bot)

    scheduler.start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
