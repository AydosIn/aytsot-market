from django.conf import settings

from .i18n import LANGS, get_lang
from .models import Category
from .shop import cart_count, current_buyer


def market(request):
    return {
        "MARKET_NAME": settings.MARKET_NAME,
        "MARKET_ACCENT": settings.MARKET_ACCENT,
        "nav_categories": Category.objects.all(),
        "cart_count": cart_count(request),
        "fav_ids": request.session.get("favs", []),
        "buyer": current_buyer(request),
        "LANG": get_lang(),
        "LANGS": LANGS,
    }
