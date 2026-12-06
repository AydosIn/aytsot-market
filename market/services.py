"""Business logic shared by the API and the web pages."""
import json
import statistics
import threading
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from .models import Order, Product, Review


def som(n):
    """180000 -> '180 000'"""
    return f"{int(n):,}".replace(",", " ")


def abs_url(request, path):
    if settings.PUBLIC_URL:
        return settings.PUBLIC_URL + path
    return request.build_absolute_uri(path) if request else path


def product_json(p, request=None):
    return {
        "id": p.id,
        "title_uz": p.title_uz,
        "title_ru": p.title_ru,
        "title_en": p.title_en,
        "description_uz": p.description_uz,
        "description_ru": p.description_ru,
        "description_en": p.description_en,
        "category": {"slug": p.category.slug, "name_uz": p.category.name_uz, "name_ru": p.category.name_ru,
                     "name_en": p.category.name_en},
        "attributes": p.attributes,
        "price": p.price,
        "stock": p.stock,
        "status": p.status,
        "photo_url": abs_url(request, p.photo.url) if p.photo else None,
        "url": abs_url(request, f"/p/{p.id}/"),
        "sold_count": p.sold_count,
        "rating": p.rating,
        "created_at": p.created_at.isoformat(),
    }


def order_json(o):
    return {
        "id": o.id,
        "product_id": o.product_id,
        "product_title": o.product.title_uz,
        "quantity": o.quantity,
        "unit_price": o.unit_price,
        "total": o.total,
        "fee": o.fee,
        "net": o.total - o.fee,
        "status": o.status,
        "buyer_name": o.buyer_name,
        "created_at": o.created_at.isoformat(),
    }


PERIODS = {"day": 1, "week": 7, "month": 30}
PERIOD_UZ = {"day": "Bugun", "week": "Bu hafta", "month": "Bu oy"}
PERIOD_RU = {"day": "Сегодня", "week": "За неделю", "month": "За месяц"}
PERIOD_EN = {"day": "Today", "week": "This week", "month": "This month"}


def analytics(seller, period="week"):
    days = PERIODS.get(period, 7)
    now = timezone.now()
    start = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)

    orders = Order.objects.filter(seller=seller, created_at__gte=start)
    sold = orders.exclude(status=Order.RETURNED)
    agg = sold.aggregate(items=Sum("quantity"), revenue=Sum("total"), fees=Sum("fee"), n=Count("id"))
    items = agg["items"] or 0
    revenue = agg["revenue"] or 0
    fees = agg["fees"] or 0
    returns = orders.filter(status=Order.RETURNED).count()

    reviews = Review.objects.filter(product__seller=seller, created_at__gte=start)
    all_reviews = Review.objects.filter(product__seller=seller)
    rating = reviews.aggregate(a=Avg("rating"))["a"] or all_reviews.aggregate(a=Avg("rating"))["a"]

    top = (
        sold.values("product_id", "product__title_uz", "product__title_ru", "product__title_en")
        .annotate(sold=Sum("quantity"), revenue=Sum("total"))
        .order_by("-sold", "-revenue")[:5]
    )
    top_products = [
        {"id": t["product_id"], "title": t["product__title_uz"], "title_uz": t["product__title_uz"],
         "title_ru": t["product__title_ru"] or t["product__title_uz"], "title_en": t["product__title_en"] or t["product__title_uz"],
         "sold": t["sold"], "revenue": t["revenue"]}
        for t in top
    ]

    by_day = []
    for i in range(days):
        d0 = start + timedelta(days=i)
        d1 = d0 + timedelta(days=1)
        a = sold.filter(created_at__gte=d0, created_at__lt=d1).aggregate(i=Sum("quantity"), r=Sum("total"))
        by_day.append({"date": d0.date().isoformat(), "items": a["i"] or 0, "revenue": a["r"] or 0})

    best = top_products[0] if top_products else None
    rating_txt = f"{rating:.1f}" if rating else "—"
    summary_uz = (
        f"{PERIOD_UZ.get(period, 'Bu hafta')} {settings.MARKET_NAME}da {items} ta mahsulot sotdingiz, "
        f"tushum {som(revenue)} so'm (komissiyadan keyin {som(revenue - fees)} so'm)."
    )
    summary_ru = (
        f"{PERIOD_RU.get(period, 'За неделю')} на {settings.MARKET_NAME} продано {items} шт. "
        f"на {som(revenue)} сум (после комиссии {som(revenue - fees)} сум)."
    )
    summary_en = (
        f"{PERIOD_EN.get(period, 'This week')} you sold {items} item{'' if items == 1 else 's'} on {settings.MARKET_NAME} "
        f"for {som(revenue)} soums ({som(revenue - fees)} soums after fees)."
    )
    if best:
        summary_uz += f" Eng yaxshi mahsulot: {best['title']} ({best['sold']} ta)."
        summary_ru += f" Лучший товар: {best['title_ru']} ({best['sold']} шт.)."
        summary_en += f" Best seller: {best['title_en']} ({best['sold']} sold)."
    summary_uz += f" Qaytarilgan: {returns} ta. O'rtacha baho: {rating_txt}."
    summary_ru += f" Возвратов: {returns}. Средняя оценка: {rating_txt}."
    summary_en += f" Returns: {returns}. Average rating: {rating_txt}."

    return {
        "marketplace": settings.MARKET_NAME,
        "period": period,
        "from": start.date().isoformat(),
        "to": timezone.localtime(now).date().isoformat(),
        "items_sold": items,
        "orders_count": agg["n"] or 0,
        "revenue": revenue,
        "fees": fees,
        "net_revenue": revenue - fees,
        "returns": returns,
        "average_rating": round(rating, 1) if rating else None,
        "reviews_count": reviews.count(),
        "active_products": seller.products.filter(status=Product.ACTIVE).count(),
        "best_product": best,
        "top_products": top_products,
        "by_day": by_day,
        "summary_uz": summary_uz,
        "summary_ru": summary_ru,
        "summary_en": summary_en,
    }


APOSTROPHES = str.maketrans({"ʻ": "'", "‘": "'", "’": "'", "`": "'", "ʼ": "'"})


def _stems(text):
    words = text.lower().translate(APOSTROPHES).replace(",", " ").replace(".", " ").split()
    return {w[:5] for w in words if len(w) >= 3 and not any(ch.isdigit() for ch in w)}


def _best_matches(products, q):
    """Keep the products whose titles share the most words with q (at least 3 results)."""
    stems = _stems(q)
    if not stems:
        return products
    scored = []
    for p in products:
        text = f"{p.title_uz} {p.title_ru}".lower().translate(APOSTROPHES)
        scored.append((sum(1 for s in stems if s in text), p))
    for need in range(len(stems), 0, -1):
        hits = [p for score, p in scored if score >= need]
        if len(hits) >= 3:
            return hits
    return products


def similar(category=None, q="", price=None, exclude_seller=None, limit=10):
    qs = Product.objects.filter(status=Product.ACTIVE).select_related("seller", "category")
    if exclude_seller:
        qs = qs.exclude(seller=exclude_seller)
    if category:
        qs = qs.filter(category=category)
    matched = _best_matches(list(qs), q) if q else list(qs)
    items = matched
    prices = sorted(p.price for p in items)

    result = {"count": len(items), "min": None, "max": None, "median": None, "average": None,
              "your_price": price, "position": None, "hint_uz": None, "hint_ru": None, "hint_en": None, "items": []}
    if not prices:
        result["hint_uz"] = "O'xshash mahsulotlar topilmadi."
        result["hint_ru"] = "Похожих товаров не найдено."
        result["hint_en"] = "No similar products found."
        return result

    lo, hi = prices[0], prices[-1]
    med = int(statistics.median(prices))
    result.update(min=lo, max=hi, median=med, average=int(statistics.mean(prices)))
    hint_uz = f"O'xshash mahsulotlar {som(lo)} – {som(hi)} so'm oralig'ida sotilmoqda (o'rtacha {som(med)} so'm)."
    hint_ru = f"Похожие товары продаются за {som(lo)} – {som(hi)} сум (медиана {som(med)} сум)."
    hint_en = f"Similar products sell for {som(lo)} – {som(hi)} soums (median {som(med)} soums)."
    if price:
        q1, q3 = (statistics.quantiles(prices, n=4)[0], statistics.quantiles(prices, n=4)[2]) if len(prices) >= 4 else (lo, hi)
        if price < q1:
            pos, uz, ru, en = "low", "arzonroq", "дешевле рынка", "below the market"
        elif price > q3:
            pos, uz, ru, en = "high", "qimmatroq", "дороже рынка", "above the market"
        else:
            pos, uz, ru, en = "middle", "bozor o'rtasida, yaxshi narx", "в середине рынка, хорошая цена", "mid-market, a good price"
        result["position"] = pos
        hint_uz += f" Sizning narxingiz {som(price)} so'm — {uz}."
        hint_ru += f" Ваша цена {som(price)} сум — {ru}."
        hint_en += f" Your price of {som(price)} soums is {en}."
    result["hint_uz"], result["hint_ru"], result["hint_en"] = hint_uz, hint_ru, hint_en

    ranked = sorted(items, key=lambda p: -p.sold_count)[:limit]
    result["items"] = [
        {"id": p.id, "title": p.title_uz, "price": p.price, "rating": p.rating,
         "sold_count": p.sold_count, "shop": p.seller.shop_name}
        for p in ranked
    ]
    return result


# --- Notifications -----------------------------------------------------------

def _post(url, payload):
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=4).read()
    except Exception as e:  # a demo must never crash because a webhook is down
        print(f"[notify] {url[:60]} failed: {e}")


def notify_order(order, request=None):
    """Tell the seller about a new order: webhook and/or a Telegram message."""
    seller = order.seller
    payload = {"event": "order.created", "marketplace": settings.MARKET_NAME,
               "order": order_json(order), "product": product_json(order.product, request)}
    jobs = []
    if seller.webhook_url:
        jobs.append((seller.webhook_url, payload))
    if settings.TELEGRAM_BOT_TOKEN and seller.telegram_chat_id:
        text = (f"🛍 Yangi buyurtma! ({settings.MARKET_NAME})\n"
                f"{order.product.title_uz} — {order.quantity} ta\n"
                f"Summa: {som(order.total)} so'm\n"
                f"Qolgan: {order.product.stock} ta")
        jobs.append((f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                     {"chat_id": seller.telegram_chat_id, "text": text}))
    for url, data in jobs:
        if settings.ON_VERCEL:  # serverless: background threads die when the response is sent
            _post(url, data)
        else:
            threading.Thread(target=_post, args=(url, data), daemon=True).start()
