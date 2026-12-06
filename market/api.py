"""Seller API: what the Ayt-Sot Telegram bot talks to.

Auth: header `Authorization: Bearer <api_token>` (or `X-Api-Key: <token>`).
Every response is JSON. Errors look like {"error": "...", ...} with a 4xx status.
"""
import base64
import binascii
import json
import urllib.request
import uuid
from functools import wraps

from django.conf import settings
from django.core.files.base import ContentFile
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import Category, Order, Product, Seller
from .services import analytics, order_json, product_json, similar


def J(data, status=200):
    return JsonResponse(data, status=status, json_dumps_params={"ensure_ascii": False})


def err(msg, status=400, **extra):
    return J({"error": msg, **extra}, status=status)


def api(methods):
    """Token auth + method check + JSON body parsing for API views."""
    def deco(view):
        @csrf_exempt
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                return err(f"Method {request.method} not allowed", 405, allowed=methods)
            auth = request.headers.get("Authorization", "")
            token = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("X-Api-Key", "")
            seller = Seller.objects.filter(api_token=token).first() if token else None
            if not seller:
                return err("Invalid or missing API token", 401)
            request.seller = seller
            request.data = {}
            if request.content_type == "application/json" and request.body:
                try:
                    request.data = json.loads(request.body)
                except json.JSONDecodeError:
                    return err("Body is not valid JSON")
            elif request.method == "POST":
                request.data = request.POST.dict()
            return view(request, *args, **kwargs)
        return wrapper
    return deco


def _load_attributes(value):
    if isinstance(value, str):
        try:
            value = json.loads(value) if value else {}
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


def _find_category(value):
    if value in (None, ""):
        return None
    value = str(value)
    if value.isdigit():
        return Category.objects.filter(id=int(value)).first()
    return Category.objects.filter(slug=value).first() or Category.objects.filter(name_uz__iexact=value).first()


def _photo_from(request, data):
    """Photo can come as multipart file `photo`, `photo_base64`, or `photo_url`."""
    if "photo" in request.FILES:
        return request.FILES["photo"]
    if data.get("photo_base64"):
        raw = data["photo_base64"].split(",", 1)[-1]  # allow data: URLs
        try:
            return ContentFile(base64.b64decode(raw), name=f"{uuid.uuid4().hex}.jpg")
        except (binascii.Error, ValueError):
            raise ValueError("photo_base64 is not valid base64")
    if data.get("photo_url"):
        try:
            body = urllib.request.urlopen(data["photo_url"], timeout=15).read()
        except Exception as e:
            raise ValueError(f"Could not download photo_url: {e}")
        return ContentFile(body, name=f"{uuid.uuid4().hex}.jpg")
    return None


def _to_int(data, key, required=False):
    if key not in data or data[key] in ("", None):
        if required:
            raise ValueError(f"'{key}' is required")
        return None
    try:
        n = int(float(str(data[key]).replace(" ", "")))
    except ValueError:
        raise ValueError(f"'{key}' must be a number")
    if n < 0:
        raise ValueError(f"'{key}' must be >= 0")
    return n


# --- Account -----------------------------------------------------------------

@api(["GET", "PATCH"])
def me(request):
    s = request.seller
    if request.method == "PATCH":
        for field in ("telegram_chat_id", "webhook_url", "shop_name", "name", "phone"):
            if field in request.data:
                setattr(s, field, str(request.data[field] or ""))
        s.save()
    return J({
        "id": s.id, "name": s.name, "shop_name": s.shop_name, "phone": s.phone,
        "marketplace": settings.MARKET_NAME,
        "telegram_chat_id": s.telegram_chat_id, "webhook_url": s.webhook_url,
        "products_count": s.products.exclude(status=Product.REMOVED).count(),
    })


@api(["GET"])
def categories(request):
    return J({"categories": [
        {"id": c.id, "slug": c.slug, "name_uz": c.name_uz, "name_ru": c.name_ru, "name_en": c.name_en,
         "fee_percent": c.fee_percent, "attributes": c.attributes}
        for c in Category.objects.all()
    ]})


# --- Products ------------------------------------------------------------------

@api(["GET", "POST"])
def products(request):
    if request.method == "GET":
        qs = request.seller.products.select_related("category")
        status = request.GET.get("status")
        qs = qs.filter(status=status) if status else qs.exclude(status=Product.REMOVED)
        return J({"products": [product_json(p, request) for p in qs]})

    d = request.data
    cat = _find_category(d.get("category"))
    if not cat:
        return err("Unknown or missing 'category'", valid=list(Category.objects.values_list("slug", flat=True)))
    if not d.get("title_uz"):
        return err("'title_uz' is required")
    attrs = _load_attributes(d.get("attributes", {}))
    if attrs is None:
        return err("'attributes' must be a JSON object")
    status = d.get("status", Product.ACTIVE)
    if status not in (Product.ACTIVE, Product.DRAFT):
        return err("'status' must be 'active' or 'draft'")
    try:
        price = _to_int(d, "price", required=True)
        stock = _to_int(d, "stock")
        photo = _photo_from(request, d)
    except ValueError as e:
        return err(str(e))

    p = Product(
        seller=request.seller, category=cat,
        title_uz=d["title_uz"][:200], title_ru=(d.get("title_ru") or "")[:200], title_en=(d.get("title_en") or "")[:200],
        description_uz=d.get("description_uz", ""), description_ru=d.get("description_ru", ""),
        description_en=d.get("description_en", ""),
        attributes=attrs, price=price, stock=stock if stock is not None else 1,
        status=status, source="api",
    )
    if photo:
        p.photo.save(getattr(photo, "name", None) or f"{uuid.uuid4().hex}.jpg", photo, save=False)
    p.save()
    return J(product_json(p, request), status=201)


@api(["GET", "PATCH", "POST", "DELETE"])
def product_detail(request, pk):
    p = request.seller.products.filter(pk=pk).select_related("category").first()
    if not p:
        return err("Product not found (or it belongs to another seller)", 404)
    if request.method == "GET":
        return J(product_json(p, request))
    if request.method == "DELETE":
        p.status = Product.REMOVED
        p.save()
        return J({"ok": True, "id": p.id, "status": p.status})

    # PATCH (JSON) or POST (multipart, e.g. to replace the photo)
    d = request.data
    try:
        for key in ("price", "stock"):
            n = _to_int(d, key)
            if n is not None:
                setattr(p, key, n)
        photo = _photo_from(request, d)
    except ValueError as e:
        return err(str(e))
    for key in ("title_uz", "title_ru", "title_en", "description_uz", "description_ru", "description_en"):
        if key in d:
            setattr(p, key, d[key] or "")
    if "attributes" in d:
        attrs = _load_attributes(d["attributes"])
        if attrs is None:
            return err("'attributes' must be a JSON object")
        p.attributes = attrs
    if "category" in d:
        cat = _find_category(d["category"])
        if not cat:
            return err("Unknown 'category'")
        p.category = cat
    if "status" in d:
        if d["status"] not in dict(Product.STATUSES):
            return err("'status' must be active, draft or removed")
        p.status = d["status"]
    if photo:
        p.photo.save(getattr(photo, "name", None) or f"{uuid.uuid4().hex}.jpg", photo, save=False)
    p.save()
    return J(product_json(p, request))


# --- Orders & analytics -------------------------------------------------------------

@api(["GET"])
def orders(request):
    qs = request.seller.orders.select_related("product")
    since_id = request.GET.get("since_id")
    if since_id and since_id.isdigit():
        qs = qs.filter(id__gt=int(since_id))
    if request.GET.get("status"):
        qs = qs.filter(status=request.GET["status"])
    limit = min(int(request.GET.get("limit", 50) or 50), 200)
    return J({"orders": [order_json(o) for o in qs[:limit]]})


@api(["GET"])
def analytics_view(request):
    period = request.GET.get("period", "week")
    if period not in ("day", "week", "month"):
        return err("'period' must be day, week or month")
    return J(analytics(request.seller, period))


@api(["GET"])
def market_similar(request):
    """Other sellers' prices for similar products, plus a price hint."""
    product = None
    if request.GET.get("product_id", "").isdigit():
        product = Product.objects.filter(id=int(request.GET["product_id"]), seller=request.seller).first()
    cat = _find_category(request.GET.get("category")) or (product.category if product else None)
    q = request.GET.get("q") or (product.title_uz if product else "")
    price = request.GET.get("price")
    price = int(price) if price and price.isdigit() else (product.price if product else None)
    return J(similar(category=cat, q=q, price=price, exclude_seller=request.seller))
