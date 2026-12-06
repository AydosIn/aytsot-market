"""Public storefront + a tiny seller cabinet."""
from django.conf import settings
from django.contrib import messages
from django.db.models import Avg, Count, Q, Sum
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Category, Order, Product, Seller, new_token
from .services import analytics, notify_order


ATTR_UZ = {
    "material": "Material", "size": "O'lcham", "color": "Rang", "age": "Yosh", "volume": "Hajm",
    "weight": "Og'irlik", "ingredients": "Tarkibi", "shelf_life": "Saqlash muddati",
    "skin_type": "Teri turi", "technique": "Texnika",
}


def _annotated(qs):
    return qs.filter(status=Product.ACTIVE).select_related("category", "seller").annotate(
        avg_rating=Avg("reviews__rating"), reviews_n=Count("reviews"),
    )


def _latest_id():
    p = Product.objects.filter(status=Product.ACTIVE).order_by("-created_at", "-id").first()
    return p.id if p else 0


def home(request):
    q = request.GET.get("q", "").strip()
    ctx = {"q": q, "latest_id": _latest_id()}
    if q:
        ctx["products"] = _annotated(Product.objects.filter(
            Q(title_uz__icontains=q) | Q(title_ru__icontains=q) | Q(description_uz__icontains=q)))[:60]
        return render(request, "market/home.html", ctx)

    base = Product.objects.all()
    newest = list(_annotated(base).order_by("-created_at", "-id")[:10])
    pop_ids = list(base.filter(status=Product.ACTIVE).annotate(
        sold=Sum("orders__quantity", filter=~Q(orders__status=Order.RETURNED))
    ).order_by("-sold").values_list("id", flat=True)[:10])
    popular = sorted(_annotated(base.filter(id__in=pop_ids)), key=lambda p: pop_ids.index(p.id))
    sections = [("Yangi mahsulotlar", None, newest), ("Ommabop", None, popular)]
    for cat in Category.objects.all()[:3]:
        sections.append((cat.name_uz, cat.slug, list(_annotated(cat.products.all()).order_by("-created_at")[:10])))
    banner = [p for p in popular + newest if p.photo][:3]
    ctx.update(sections=sections, banner=banner, live=True)
    return render(request, "market/home.html", ctx)


def category(request, slug):
    cat = get_object_or_404(Category, slug=slug)
    sort = request.GET.get("sort", "new")
    products = _annotated(cat.products.all())
    products = products.order_by({"cheap": "price", "expensive": "-price"}.get(sort, "-created_at"))
    return render(request, "market/home.html", {
        "products": products,
        "current": cat,
        "sort": sort,
        "latest_id": _latest_id(),
    })


def product(request, pk):
    p = get_object_or_404(Product.objects.select_related("category", "seller"), pk=pk)
    if p.status != Product.ACTIVE:
        raise Http404
    related = _annotated(p.category.products.exclude(pk=p.pk))[:10]
    agg = p.reviews.aggregate(a=Avg("rating"), n=Count("id"))
    return render(request, "market/product.html", {
        "p": p, "reviews": p.reviews.all()[:6], "related": related, "current": p.category,
        "avg": agg["a"], "reviews_n": agg["n"], "orders_n": p.orders.count(),
        "attrs": [(ATTR_UZ.get(k, k.replace("_", " ").capitalize()), v) for k, v in (p.attributes or {}).items()],
    })


@require_POST
def buy(request, pk):
    p = get_object_or_404(Product, pk=pk, status=Product.ACTIVE)
    qty = max(1, min(int(request.POST.get("qty", 1) or 1), 10))
    if p.stock < qty:
        messages.error(request, "Kechirasiz, omborda yetarli mahsulot yo'q.")
        return redirect("product", pk=pk)
    p.stock -= qty
    p.save(update_fields=["stock", "updated_at"])
    order = Order.place(p, qty, buyer_name=request.POST.get("name", "").strip() or "Xaridor")
    notify_order(order, request)
    messages.success(request, f"Buyurtma #{order.id} qabul qilindi! Sotuvchiga xabar yuborildi.")
    return redirect("product", pk=pk)


def latest(request):
    """Polled by the storefront to show new products live."""
    return JsonResponse({"latest_id": _latest_id()})


# --- Seller cabinet ------------------------------------------------------------

def _current_seller(request):
    sid = request.session.get("seller_id")
    return Seller.objects.filter(id=sid).first() if sid else None


def seller(request):
    s = _current_seller(request)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "demo":
            s = Seller.objects.filter(api_token=settings.DEMO_TOKEN).first()
            if not s:
                messages.error(request, "Demo sotuvchi yo'q: avval `python manage.py seed` ni ishga tushiring.")
                return redirect("seller")
        elif action == "register":
            shop = request.POST.get("shop_name", "").strip()
            if not shop:
                messages.error(request, "Do'kon nomini kiriting.")
                return redirect("seller")
            s = Seller.objects.create(name=request.POST.get("name", "").strip() or shop,
                                      shop_name=shop, phone=request.POST.get("phone", "").strip())
        elif action == "regenerate" and s:
            s.api_token = new_token()
            s.save(update_fields=["api_token"])
            messages.success(request, "Yangi API kalit yaratildi. Eskisi endi ishlamaydi.")
        elif action == "logout":
            request.session.pop("seller_id", None)
            return redirect("seller")
        if s:
            request.session["seller_id"] = s.id
        return redirect("seller")

    if not s:
        return render(request, "market/seller_login.html")
    stats = analytics(s, "week")
    prods = s.products.exclude(status=Product.REMOVED).select_related("category").annotate(
        sold=Sum("orders__quantity", filter=~Q(orders__status=Order.RETURNED)))
    return render(request, "market/seller.html", {
        "s": s, "stats": stats, "products": prods,
        "orders": s.orders.select_related("product")[:8],
        "max_day": max([d["revenue"] for d in stats["by_day"]] + [1]),
    })


def credits(request):
    import json
    f = settings.BASE_DIR / "seed_images" / "credits.json"
    items = json.loads(f.read_text()) if f.exists() else []
    return render(request, "market/credits.html", {"items": items})


def stored_file(request, name):
    """Serve a photo kept in the database (see market/storage.py)."""
    from django.http import HttpResponse

    from .models import StoredFile
    f = StoredFile.objects.filter(name=name).only("content", "content_type").first()
    if not f:
        raise Http404
    resp = HttpResponse(bytes(f.content), content_type=f.content_type)
    resp["Cache-Control"] = "public, max-age=31536000, immutable"  # names never get reused
    return resp


def demo_reset(request):
    """Wipe and reload the sample data: /demo/reset/?key=<RESET_KEY>."""
    from django.core.management import call_command
    if not settings.RESET_KEY or request.GET.get("key") != settings.RESET_KEY:
        raise Http404
    call_command("seed")
    messages.success(request, "Demo ma'lumotlari qayta yuklandi.")
    return redirect("home")
