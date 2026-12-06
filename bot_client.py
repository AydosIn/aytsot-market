"""Drop-in client for the Ayt-Sot bot: copy this file into the bot project.

    pip install requests

    from bot_client import MarketClient
    m = MarketClient("https://<market-url>", "demo-bozor-token")
    p = m.create_product(photo_bytes, title_uz="Paxta ko'ylak", category="ayollar-kiyimi", price=180000)
    print(p["url"])          # public link to the listing
    print(m.analytics()["summary_uz"])
    print(m.similar(product_id=p["id"])["hint_uz"])
"""
import json

import requests


class MarketError(Exception):
    def __init__(self, status, body):
        self.status, self.body = status, body
        super().__init__(f"{status}: {body.get('error', body) if isinstance(body, dict) else body}")


class MarketClient:
    def __init__(self, base_url, token, timeout=20):
        self.base = base_url.rstrip("/") + "/api/v1"
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {token}"
        self.timeout = timeout

    def _call(self, method, path, **kw):
        r = self.s.request(method, self.base + path, timeout=self.timeout, **kw)
        try:
            body = r.json()
        except ValueError:
            body = r.text
        if r.status_code >= 400:
            raise MarketError(r.status_code, body)
        return body

    # Account ------------------------------------------------------------
    def me(self):
        """Check the token. Raises MarketError(401) if it is wrong."""
        return self._call("GET", "/me")

    def set_telegram_chat(self, chat_id):
        """Market will then message this chat on every new order (if it has the bot token)."""
        return self._call("PATCH", "/me", json={"telegram_chat_id": str(chat_id)})

    def set_webhook(self, url):
        """Market will POST {"event": "order.created", ...} to this URL on every new order."""
        return self._call("PATCH", "/me", json={"webhook_url": url})

    def categories(self):
        return self._call("GET", "/categories")["categories"]

    # Products -----------------------------------------------------------
    def create_product(self, photo_bytes=None, *, title_uz, category, price, title_ru="", title_en="",
                       description_uz="", description_ru="", description_en="", attributes=None, stock=1,
                       status="active"):
        """title_en / description_en are optional: English visitors see Uzbek when they are empty."""
        data = {"title_uz": title_uz, "title_ru": title_ru, "title_en": title_en, "category": category, "price": price,
                "description_uz": description_uz, "description_ru": description_ru, "description_en": description_en,
                "attributes": json.dumps(attributes or {}, ensure_ascii=False), "stock": stock, "status": status}
        files = {"photo": ("photo.jpg", photo_bytes, "image/jpeg")} if photo_bytes else None
        return self._call("POST", "/products", data=data, files=files)

    def products(self, status=None):
        return self._call("GET", "/products", params={"status": status} if status else None)["products"]

    def product(self, product_id):
        return self._call("GET", f"/products/{product_id}")

    def update_product(self, product_id, **fields):
        """e.g. update_product(5, price=170000, stock=3) or status='draft'/'active'."""
        return self._call("PATCH", f"/products/{product_id}", json=fields)

    def remove_product(self, product_id):
        return self._call("DELETE", f"/products/{product_id}")

    # Orders, analytics, market -----------------------------------------------
    def orders(self, since_id=None, status=None, limit=50):
        params = {"limit": limit}
        if since_id:
            params["since_id"] = since_id
        if status:
            params["status"] = status
        return self._call("GET", "/orders", params=params)["orders"]

    def analytics(self, period="week"):
        """period: day | week | month. Has ready text in summary_uz / summary_ru / summary_en."""
        return self._call("GET", "/analytics", params={"period": period})

    def similar(self, product_id=None, category=None, q=None, price=None):
        """Other sellers' prices. Has ready text in hint_uz / hint_ru / hint_en."""
        params = {k: v for k, v in {"product_id": product_id, "category": category, "q": q, "price": price}.items() if v}
        return self._call("GET", "/market/similar", params=params)
