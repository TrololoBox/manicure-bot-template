# Manicure Bot Template

Production-style Telegram booking bot template for manicure studios and solo мастеров. The project includes public booking flows, admin actions, reminder scheduling, and SQLite-backed storage in a repo-local structure.

## What It Is

This template is a starting point for a Telegram booking bot built with `aiogram`, `SQLAlchemy`, and `APScheduler`. It is meant for adaptation, not for direct production launch with the sample config.

## Features

- Telegram bot flow for public booking and admin actions
- SQLite storage for clients, services, appointments, and settings
- Reminder scheduling via `APScheduler`
- Export helpers for office-style reporting
- Repo-local config and storage layout suitable for self-hosting

## Setup

1. Create and activate a virtual environment.
2. Install dependencies from `requirements.txt`.
3. Copy `.env.example` to `.env`.
4. Replace placeholder values with your real bot token and local settings.
5. Review `config/config.json` and adapt brand, services, schedule, and payment details.

## .env.example Usage

The repository ships with placeholders only. No real tokens or runtime secrets are included.

```env
BOT_TOKEN=replace_me
ADMIN_IDS=123456789
DB_PATH=bot/storage/bot.db
```

If you keep the current PIN-based admin flow, add your own `ADMIN_PIN` to the local `.env` file before running the bot.

## How To Run

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m bot.main
```

## Safety Note

- No real bot token is included.
- No runtime database is included.
- The sample config in this repo is sanitized for public publication.
- Review all local business text and schedule values before real deployment.
