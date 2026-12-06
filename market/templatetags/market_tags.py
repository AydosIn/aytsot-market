from django import template
from django.utils import timezone

from market.i18n import get_lang, t as _t
from market.services import som as _som

register = template.Library()


@register.filter
def som(n):
    return _som(n or 0)


@register.filter
def stars(r):
    if not r:
        return ""
    return f"★ {r:.1f}"


@register.filter
def is_new(p):
    return (timezone.now() - p.created_at).total_seconds() < 3 * 3600


@register.filter
def pct(value, total):
    return int(100 * (value or 0) / total) if total else 0


@register.filter
def mul(value, n):
    return (value or 0) * (n or 0)


@register.filter
def monthly_of(total):
    import math
    return math.ceil((total or 0) / 12 / 100) * 100


@register.simple_tag
def t(key, **kw):
    """{% t "Savat" %} or {% t "{n} ta mahsulot" n=count %}"""
    return _t(key, **kw)


@register.filter
def price(n):
    """180000 -> '180 000 so'm' / '180 000 сум' / '180 000 soum'"""
    return f"{_som(n or 0)} {_t("so'm")}"


@register.filter
def loc(d, prefix):
    """{{ stats|loc:"summary" }} -> stats["summary_ru"] for a Russian visitor."""
    return d.get(f"{prefix}_{get_lang()}") or d.get(f"{prefix}_uz", "")
