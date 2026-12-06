# Bozor: demo marketplace for the Ayt-Sot pitch

A small Django marketplace the Ayt-Sot Telegram bot publishes to. It has a storefront, a seller cabinet and a seller API, plus sample shops, products, orders and reviews.
API for the bot: see **API.md** and **bot_client.py**.

## Run
```sh
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt   # once
./run.sh          # Bozor on http://localhost:8000
./run.sh two      # plus Savdo on http://localhost:8001 (second marketplace, own token)
```
Demo tokens: `demo-bozor-token`, `demo-savdo-token`.
Reset all data before the pitch: `.venv/bin/python manage.py seed` (add `MARKET_NAME=Savdo MARKET_SLUG=savdo` for the second one).
Admin: `.venv/bin/python manage.py createsuperuser`, then `/admin/`.

## Deploy on Vercel
1. Import the repo in Vercel (it detects Django on its own).
2. Project → **Storage** → **Create Database** → **Neon** (Postgres, free) → connect it to the project. This adds `DATABASE_URL`.
3. Project → Settings → Environment Variables: add `SECRET_KEY` (any long random text) and, optionally, `RESET_KEY`.
4. Redeploy. The first visit creates the tables and loads the sample data (takes a few seconds).

Photos are stored in the database (`/files/...`), because Vercel has no lasting disk. Vercel limits a request to 4.5 MB, which is plenty for Telegram photos.
Reset the demo data before the pitch: open `/demo/reset/?key=<RESET_KEY>`.

Env vars: `DATABASE_URL` (or `POSTGRES_URL`), `RESET_KEY`, `MARKET_NAME`, `MARKET_SLUG`, `MARKET_ACCENT`, `DEMO_TOKEN`, `TELEGRAM_BOT_TOKEN` (market sends order messages), `PUBLIC_URL`, `DEBUG`, `SECRET_KEY`.

## Pages
Every page comes in Uzbek, Russian and English: the switch is in the top bar, and each visitor's choice stays in their own session. Interface text lives in `market/i18n.py` (one entry per phrase: Uzbek key → Russian, English).
- `/` storefront: refreshes on its own when the bot adds a product, and highlights the new one
- `/p/<id>/` product page with a working **Sotib olish** (buy) button, which notifies the seller
- `/seller/` seller cabinet: API key to paste into the bot, weekly stats, products, orders

## Demo script
1. Big screen: `/` open. Phone: the bot.
2. Connect: paste `demo-bozor-token` into the bot.
3. Photo + voice → bot shows the listing → **Tasdiqlash** → the site reloads and the new dress lights up.
4. Bot: "Narxim qanday?" → price hint. "Savdom qanday?" → weekly report.
5. Someone presses **Sotib olish** on the site → the seller gets a Telegram message.
6. `/seller/` shows the same numbers on the web.
