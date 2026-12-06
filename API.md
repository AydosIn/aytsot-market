# Bozor demo marketplace: seller API for the Ayt-Sot bot

Base URL: `https://<market-url>/api/v1` (locally `http://127.0.0.1:8000/api/v1`)
Auth: header `Authorization: Bearer <api_token>`. Demo token: **`demo-bozor-token`**
All responses are JSON. Errors: `{"error": "..."}` with status 400 / 401 / 404.

Fastest way: copy **`bot_client.py`** into the bot (`pip install requests`). Every call below is one method there.

## The demo flow in code

```python
from bot_client import MarketClient, MarketError

m = MarketClient("https://<market-url>", token_from_user)
m.me()                                    # 1. "connect": raises MarketError(401) if token is wrong
m.set_telegram_chat(message.chat.id)      #    optional: market messages the seller on new orders

cats = m.categories()                     # 2. give these slugs + attributes to the AI prompt
p = m.create_product(photo_bytes,         # 3. after "Tasdiqlash"
        title_uz="Paxta ko'ylak", title_ru="Хлопковое платье", title_en="Cotton dress",
        description_uz="...", description_ru="...", description_en="...",
        category="ayollar-kiyimi", price=180000, stock=5,
        attributes={"material": "paxta", "size": "44–50", "color": "ko'k"})
send(p["url"])                            #    public link: open it on the big screen

m.update_product(p["id"], price=170000)   # 4. edit price / stock
m.remove_product(p["id"])                 #    remove from sale

send(m.analytics("week")["summary_uz"])   # 5. ready-to-send sales report text
send(m.similar(product_id=p["id"])["hint_uz"])  # 6. price hint text
```

## Languages

The storefront and the seller cabinet speak Uzbek, Russian and English: each visitor picks one in the
top bar (O'zbekcha · Русский · English) and the choice stays in their own session. A product shows
`title_ru` / `title_en` to Russian / English visitors and falls back to `title_uz` when one is empty, so
English is optional, but ask the AI for all three titles: the jury sees the product in any language.
Every ready-made text comes in three versions: `summary_uz/ru/en` and `hint_uz/ru/en`; send the one that
matches the seller's language in the bot.

## Endpoints

| Method | Path | What |
|---|---|---|
| GET | `/me` | Seller profile. Use to validate the token. |
| PATCH | `/me` | JSON `{"telegram_chat_id": "...", "webhook_url": "..."}` |
| GET | `/categories` | `[{slug, name_uz, name_ru, name_en, fee_percent, attributes: [...]}]` |
| GET | `/products?status=` | Seller's products (removed ones hidden unless `status=removed`) |
| POST | `/products` | Create. Multipart (`photo` file) or JSON (`photo_base64` or `photo_url`) |
| GET | `/products/{id}` | One product |
| PATCH | `/products/{id}` | JSON with any of: `price, stock, title_uz, title_ru, title_en, description_uz, description_ru, description_en, attributes, category, status` |
| POST | `/products/{id}` | Same as PATCH but multipart (to replace the photo) |
| DELETE | `/products/{id}` | Remove from sale (status → `removed`) |
| GET | `/orders?since_id=&status=&limit=` | Orders, newest first. Poll with `since_id` if you have no webhook. |
| GET | `/analytics?period=day\|week\|month` | Sales numbers + `summary_uz` / `summary_ru` / `summary_en` text |
| GET | `/market/similar?product_id=` or `?category=&q=&price=` | Other sellers' prices + `hint_uz` / `hint_ru` / `hint_en` text |

### POST /products fields
| Field | Required | Notes |
|---|---|---|
| `title_uz` | yes | |
| `category` | yes | slug from `/categories` (id or Uzbek name also work). Wrong value → 400 with `valid` list |
| `price` | yes | integer soums |
| `title_ru`, `title_en`, `description_uz`, `description_ru`, `description_en` | no | Russian / English visitors see Uzbek when empty |
| `attributes` | no | JSON object (in multipart: a JSON string) |
| `stock` | no | default 1 |
| `status` | no | `active` (default, visible on the site) or `draft` |
| `photo` / `photo_base64` / `photo_url` | no | one of them |

Response `201`: the product, including `id`, `url` (public page) and `photo_url`.

### GET /analytics response
```json
{"marketplace": "Bozor", "period": "week", "items_sold": 17, "orders_count": 15,
 "revenue": 2970000, "fees": 443100, "net_revenue": 2526900, "returns": 3,
 "average_rating": 4.8, "active_products": 6,
 "best_product": {"id": 63, "title": "Qizil paxta ko'ylak, kalta yengli", "sold": 8, "revenue": 1480000},
 "top_products": [...], "by_day": [{"date": "2026-12-06", "items": 2, "revenue": 350000}, ...],
 "summary_uz": "Bu hafta Bozorda 17 ta mahsulot sotdingiz, tushum 2 970 000 so'm ...",
 "summary_ru": "За неделю на Bozor продано 17 шт. ...",
 "summary_en": "This week you sold 17 items on Bozor for 2 970 000 soums ..."}
```

### GET /market/similar response
```json
{"count": 9, "min": 145000, "max": 215000, "median": 182500, "average": 180000,
 "your_price": 180000, "position": "middle",
 "hint_uz": "O'xshash mahsulotlar 145 000 – 215 000 so'm oralig'ida sotilmoqda ... bozor o'rtasida, yaxshi narx.",
 "hint_ru": "...", "hint_en": "...", "items": [{"id": 12, "title": "...", "price": 195000, "rating": 4.6, "sold_count": 31, "shop": "Zarina moda"}]}
```
`position` is `low`, `middle` or `high`.

## New-order notifications (live "you sold a dress!" moment)
When someone presses **Sotib olish** on the site:
- if the seller set `webhook_url`, the market POSTs `{"event": "order.created", "marketplace": ..., "order": {...}, "product": {...}}`;
- if the seller set `telegram_chat_id` **and** the market runs with `TELEGRAM_BOT_TOKEN=<the bot's token>`, the market itself sends the Telegram message. This is the easiest option: no server needed in the bot.
- or poll `GET /orders?since_id=<last seen id>` every few seconds.
