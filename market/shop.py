"""Buyer side: cart, favourites, phone login, checkout and "Buyurtmalarim".

The cart and favourites live in the session, so a guest can use them without
an account. Login is asked for only at checkout, like on Uzum.
"""
import random
import secrets

from django.contrib import messages
from django.db import transaction
from django.db.models import Avg, Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .i18n import t
from .models import Buyer, Category, Order, Product
from .services import notify_order

PICKUP_POINTS = [
    "Toshkent, Chilonzor 9-kvartal, 14-uy",
    "Toshkent, Yunusobod 4-mavze, 7-uy",
    "Toshkent, Mirzo Ulug'bek, Buyuk Ipak Yo'li 120",
    "Samarqand, Registon ko'chasi 5",
    "Nukus, Do'stlik guzari 3",
]


# --- session helpers -----------------------------------------------------------

def get_cart(request):
    """{product_id (str): quantity}"""
    return request.session.setdefault("cart", {})


def cart_count(request):
    return sum(request.session.get("cart", {}).values())


def current_buyer(request):
    bid = request.session.get("buyer_id")
    return Buyer.objects.filter(id=bid).first() if bid else None


def _next(request, default="/"):
    url = request.POST.get("next") or request.GET.get("next") or request.headers.get("Referer") or default
    return url if url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}) else default


def _wants_json(request):
    return request.headers.get("X-Requested-With") == "fetch"


def cart_items(request):
    cart = get_cart(request)
    products = Product.objects.filter(id__in=[int(i) for i in cart], status=Product.ACTIVE).select_related("seller", "category")
    items = []
    for p in products:
        qty = min(cart[str(p.id)], max(p.stock, 1))
        items.append({"p": p, "qty": qty, "sum": p.price * qty})
    items.sort(key=lambda i: list(cart).index(str(i["p"].id)))
    # drop products that were removed from sale
    for pid in list(cart):
        if not any(str(i["p"].id) == pid for i in items):
            del cart[pid]
    request.session.modified = True
    return items


def _totals(items):
    total = sum(i["sum"] for i in items)
    old = sum((i["p"].old_price or i["p"].price) * i["qty"] for i in items)
    return {"count": sum(i["qty"] for i in items), "total": total, "old_total": old, "saving": old - total}


# --- cart ------------------------------------------------------------------------

@require_POST
def cart_add(request, pk):
    p = get_object_or_404(Product, pk=pk, status=Product.ACTIVE)
    cart = get_cart(request)
    try:
        qty = max(1, int(request.POST.get("qty", 1)))
    except ValueError:
        qty = 1
    cart[str(p.id)] = min(cart.get(str(p.id), 0) + qty, max(p.stock, 1))
    request.session.modified = True
    if _wants_json(request):
        return JsonResponse({"ok": True, "cart_count": cart_count(request)})
    if request.POST.get("then") == "checkout":
        return redirect("checkout")
    messages.success(request, t("Mahsulot savatga qo'shildi."))
    return redirect(_next(request))


@require_POST
def cart_update(request, pk):
    cart = get_cart(request)
    key = str(pk)
    action = request.POST.get("action")
    if key in cart:
        if action == "inc":
            stock = Product.objects.filter(pk=pk).values_list("stock", flat=True).first() or 1
            cart[key] = min(cart[key] + 1, stock)
        elif action == "dec":
            cart[key] = max(cart[key] - 1, 1)
        elif action == "remove":
            del cart[key]
    request.session.modified = True
    return redirect("cart")


def cart_page(request):
    items = cart_items(request)
    return render(request, "market/cart.html", {"items": items, "t": _totals(items), "nocats": True})


# --- favourites --------------------------------------------------------------------

@require_POST
def fav_toggle(request, pk):
    favs = request.session.setdefault("favs", [])
    if pk in favs:
        favs.remove(pk)
        on = False
    else:
        favs.append(pk)
        on = True
    request.session.modified = True
    if _wants_json(request):
        return JsonResponse({"ok": True, "on": on, "count": len(favs)})
    return redirect(_next(request))


def favorites(request):
    ids = request.session.get("favs", [])
    products = Product.objects.filter(id__in=ids, status=Product.ACTIVE).select_related("category", "seller").annotate(
        avg_rating=Avg("reviews__rating"), reviews_n=Count("reviews"))
    return render(request, "market/list.html", {"products": products, "page_title": t("Saralangan"),
                                                "empty": t("Yoqqan mahsulotlarni yurakcha bilan belgilang, ular shu yerda turadi.")})


def catalog(request):
    cats = Category.objects.annotate(n=Count("products")).order_by("position")
    covers = {}
    for c in cats:
        covers[c.id] = Product.objects.filter(category=c, status=Product.ACTIVE).exclude(photo="").first()
    return render(request, "market/catalog.html", {"cats": [(c, covers[c.id]) for c in cats]})


# --- login by phone (demo code shown on screen) -----------------------------------------

def _clean_phone(raw):
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) == 9:
        digits = "998" + digits
    return "+" + digits if len(digits) == 12 and digits.startswith("998") else None


def login(request):
    nxt = _next(request, default=reverse("my_orders"))
    if request.method == "POST":
        step = request.POST.get("step")
        if step == "phone":
            phone = _clean_phone(request.POST.get("phone", ""))
            if not phone:
                messages.error(request, t("Telefon raqamni to'liq kiriting: +998 90 123 45 67"))
                return redirect(f"{reverse('login')}?next={nxt}")
            code = f"{random.randint(0, 9999):04d}"
            request.session["login"] = {"phone": phone, "code": code}
            return redirect(f"{reverse('login')}?next={nxt}")
        if step == "code":
            pending = request.session.get("login") or {}
            if not pending or request.POST.get("code", "").strip() != pending.get("code"):
                messages.error(request, t("Kod noto'g'ri. Qaytadan urinib ko'ring."))
                return redirect(f"{reverse('login')}?next={nxt}")
            buyer, _ = Buyer.objects.get_or_create(phone=pending["phone"])
            name = request.POST.get("name", "").strip()
            if name and not buyer.name:
                buyer.name = name
                buyer.save(update_fields=["name"])
            request.session.pop("login", None)
            request.session["buyer_id"] = buyer.id
            return redirect(nxt)
        if step == "change":
            request.session.pop("login", None)
            return redirect(f"{reverse('login')}?next={nxt}")
    return render(request, "market/login.html", {"pending": request.session.get("login"), "next": nxt, "nocats": True})


@require_POST
def logout(request):
    request.session.pop("buyer_id", None)
    return redirect("home")


# --- checkout and orders ---------------------------------------------------------------

def checkout(request):
    items = cart_items(request)
    if not items:
        messages.error(request, t("Savat bo'sh."))
        return redirect("cart")
    buyer = current_buyer(request)
    if not buyer:
        return redirect(f"{reverse('login')}?next={reverse('checkout')}")

    if request.method == "POST":
        point = request.POST.get("point", "")
        if point not in PICKUP_POINTS:
            messages.error(request, t("Topshirish punktini tanlang."))
            return redirect("checkout")
        name = request.POST.get("name", "").strip()
        if name and name != buyer.name:
            buyer.name = name
            buyer.save(update_fields=["name"])
        code = secrets.token_hex(3).upper()
        placed = []
        with transaction.atomic():
            for i in items:
                p = Product.objects.select_for_update().select_related("category", "seller").get(pk=i["p"].pk)
                if p.stock < i["qty"]:
                    transaction.set_rollback(True)
                    messages.error(request, t("«{title}» dan faqat {n} dona qoldi. Savatni yangilang.", title=p.title, n=p.stock))
                    return redirect("cart")
                p.stock -= i["qty"]
                p.save(update_fields=["stock", "updated_at"])
                placed.append(Order.place(p, i["qty"], buyer_name=buyer.name or buyer.phone, buyer=buyer,
                                          checkout=code, pickup_point=point))
        for o in placed:
            notify_order(o, request)
        request.session["cart"] = {}
        request.session.modified = True
        return redirect("order_done", code=code)

    return render(request, "market/checkout.html", {
        "items": items, "t": _totals(items), "buyer": buyer, "points": PICKUP_POINTS, "nocats": True,
    })


def order_done(request, code):
    buyer = current_buyer(request)
    orders = Order.objects.filter(checkout=code, buyer=buyer).select_related("product") if buyer else []
    if not orders:
        return redirect("my_orders")
    return render(request, "market/order_done.html", {
        "code": code, "orders": orders, "total": sum(o.total for o in orders),
        "point": orders[0].pickup_point, "nocats": True,
    })


def my_orders(request):
    buyer = current_buyer(request)
    if not buyer:
        return redirect(f"{reverse('login')}?next={reverse('my_orders')}")
    groups = {}
    for o in buyer.orders.select_related("product").order_by("-created_at"):
        groups.setdefault(o.checkout or str(o.id), []).append(o)
    return render(request, "market/my_orders.html", {
        "buyer": buyer, "nocats": True,
        "groups": [{"code": k, "orders": v, "total": sum(o.total for o in v), "date": v[0].created_at,
                    "point": v[0].pickup_point} for k, v in groups.items()],
    })
