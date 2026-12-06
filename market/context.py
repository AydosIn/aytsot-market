from django.conf import settings

from .models import Category


def market(request):
    return {
        "MARKET_NAME": settings.MARKET_NAME,
        "MARKET_ACCENT": settings.MARKET_ACCENT,
        "nav_categories": Category.objects.all(),
    }
