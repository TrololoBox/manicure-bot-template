from __future__ import annotations
from datetime import timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from ..storage.repo import Repo
from ..storage.models import Appointment
from ..utils.time import now_tz
from ..services.maps import yandex_url
from ..keyboards.inline import confirm_kb

CONFIRM_WINDOW_MIN = 6  # окно вокруг 24ч/3ч

def schedule_reminders(scheduler: AsyncIOScheduler, repo: Repo, cfg, bot):
    async def job():
        now = now_tz()
        tz = now.tzinfo

        def aware(dt):
            if dt is None:
                return None
            return dt if getattr(dt, "tzinfo", None) else dt.replace(tzinfo=tz)

        with Session(repo.engine) as s:
            q = select(Appointment).options(
                selectinload(Appointment.client),
                selectinload(Appointment.service),
            ).where(Appointment.status=="booked")
            appts = s.scalars(q).all()

        # 1) T-24ч подтверждение
        w_start = now + timedelta(hours=24) - timedelta(minutes=CONFIRM_WINDOW_MIN)
        w_end   = now + timedelta(hours=24) + timedelta(minutes=CONFIRM_WINDOW_MIN)
        for a in appts:
            a_start = aware(a.start_dt)
            if a.client and a.client.tg_id and a.confirmation_status == "pending" and not a.confirm_prompt_24_sent:
                if a_start and a_start >= w_start and a_start < w_end:
                    try:
                        await bot.send_message(a.client.tg_id,
                            f"Пушистое напоминание 🌸 Завтра в {a_start.strftime('%H:%M')} — запись на «{a.service.name}». Подтверди, пожалуйста 🫶",
                            reply_markup=confirm_kb(a.id))
                        repo.mark_confirm_prompt_sent(a.id, 24)
                    except Exception:
                        pass

        # 2) T-3ч подтверждение
        w_start = now + timedelta(hours=3) - timedelta(minutes=CONFIRM_WINDOW_MIN)
        w_end   = now + timedelta(hours=3) + timedelta(minutes=CONFIRM_WINDOW_MIN)
        for a in appts:
            a_start = aware(a.start_dt)
            if a.client and a.client.tg_id and a.confirmation_status == "pending" and not a.confirm_prompt_3_sent:
                if a_start and a_start >= w_start and a_start < w_end:
                    try:
                        await bot.send_message(a.client.tg_id,
                            f"Мяу! Сегодня в {a_start.strftime('%H:%M')} встречаемся на «{a.service.name}» ✨ Подтвердишь? 🫶",
                            reply_markup=confirm_kb(a.id))
                        repo.mark_confirm_prompt_sent(a.id, 3)
                    except Exception:
                        pass

        # 3) Отзыв через +2ч после визита (ссылка на Яндекс.Карты)
        for a in appts:
            a_end = aware(a.end_dt)
            if a.client and a.client.tg_id and a.review_requested_at is None and a_end is not None:
                if now >= (a_end + timedelta(hours=2)):
                    try:
                        url = yandex_url(address=cfg.address, lat=cfg.coordinates.lat, lon=cfg.coordinates.lon)
                        await bot.send_message(a.client.tg_id,
                            f"Спасибо за визит сегодня 💖 Если будет минутка, оставь, пожалуйста, отзыв на Яндекс.Картах — это очень помогает!\n{url}")
                        repo.mark_review_requested(a.id, now)
                    except Exception:
                        pass

    scheduler.add_job(job, "interval", minutes=5, id="reminders-check", replace_existing=True)
